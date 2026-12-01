
import re
from statistics import mean, median, pstdev
from zoneinfo import ZoneInfo

from django.shortcuts import render

from .models import DailyPrice, NewsArticle
from .news_analysis import headline_similarities


PERIODS = (1, 3, 5, 10)
MATCH_METHODS = (
    ("sentiment", "Sentiment"),
    ("headline", "Headline Similarity"),
    ("combined", "Headline + Sentiment"),
)
MIN_SIMILARITY = 0.08
EASTERN = ZoneInfo("America/New_York")


def format_return(value):
    return f"{value:+.2f}%" if value is not None else "N/A"


def format_percent(value):
    return f"{value:.0f}%" if value is not None else "N/A"


def match_score(selected, other, keyword_score, method):
    same_sentiment = selected.sentiment == other.sentiment

    # The sentiment method compares tone, even when headlines discuss different topics.
    if method == "sentiment":
        return (1.0, keyword_score) if same_sentiment else None

    # Topic-based methods require a meaningful headline match first.
    if keyword_score < MIN_SIMILARITY:
        return None
    if method == "headline":
        return keyword_score, float(same_sentiment)
    if method == "combined" and same_sentiment:
        return keyword_score, 0.0
    return None


def price_reactions(article, prices):
    published = article.first_seen_at.astimezone(EASTERN)
    baseline_index = None

    # Use the last closing price available before the news was published.
    for index, price in enumerate(prices):
        if price.date < published.date() or (
            price.date == published.date() and published.hour >= 16
        ):
            baseline_index = index
        else:
            break

    results = {day: None for day in PERIODS}
    if baseline_index is None or prices[baseline_index].close <= 0:
        return None, results, None

    baseline = prices[baseline_index].close
    for day in PERIODS:
        target = baseline_index + day
        if target < len(prices):
            results[day] = (prices[target].close / baseline - 1) * 100

    # Compare the next trading day's volume with up to 20 earlier sessions.
    volume_ratio = None
    prior_prices = prices[max(0, baseline_index - 19):baseline_index + 1]
    next_index = baseline_index + 1
    if next_index < len(prices) and len(prior_prices) >= 5:
        volumes = [price.volume for price in prior_prices if price.volume > 0]
        if len(volumes) >= 5 and prices[next_index].volume >= 0:
            average_volume = mean(volumes)
            if average_volume > 0:
                volume_ratio = prices[next_index].volume / average_volume

    return baseline, results, volume_ratio


def find_matches(selected, candidates, keyword_scores, reactions, method):
    matches = []

    for article in candidates:
        score = match_score(
            selected, article, keyword_scores.get(article.pk, 0.0), method
        )
        if score is None:
            continue

        primary, secondary = score
        baseline, returns, volume_ratio = reactions[article.pk]
        if method == "sentiment":
            label = "Same sentiment"
        else:
            label = f"{primary * 100:.0f}%"

        matches.append({
            "article": article,
            "score": primary,
            "secondary_score": secondary,
            "match_label": label,
            "baseline": baseline,
            "returns": returns,
            "volume_ratio": volume_ratio,
            "volume_label": f"{volume_ratio:.2f}x" if volume_ratio is not None else "N/A",
            "d1": format_return(returns[1]),
            "d3": format_return(returns[3]),
            "d5": format_return(returns[5]),
            "d10": format_return(returns[10]),
        })

    matches.sort(
        key=lambda row: (
            row["score"], row["secondary_score"], row["article"].first_seen_at
        ),
        reverse=True,
    )

    # Hide duplicate headlines, but allow different news from the same day.
    distinct = []
    seen = set()
    for row in matches:
        article = row["article"]
        key = (
            article.first_seen_at.astimezone(EASTERN).date(),
            re.sub(r"[^a-z0-9]", "", article.headline.lower()),
        )
        if key in seen:
            continue
        seen.add(key)
        distinct.append(row)
        if len(distinct) == 10:
            break

    return distinct


def period_summary(matches, day):
    values = [row["returns"][day] for row in matches if row["returns"][day] is not None]
    if not values:
        return {
            "count": 0, "median": "N/A", "median_value": None,
            "positive": "N/A", "median_absolute": "N/A", "variation": "N/A",
            "consistency": "N/A", "consistency_value": None, "variation_value": None,
        }

    positive = sum(value > 0 for value in values)
    negative = sum(value < 0 for value in values)
    middle = median(values)
    return {
        "count": len(values),
        "median": format_return(middle),
        "median_value": middle,
        "positive": format_percent(100 * positive / len(values)),
        "median_absolute": f"{median(abs(value) for value in values):.2f}%",
        "variation": f"{pstdev(values):.2f}%" if len(values) > 1 else "N/A",
        "consistency": format_percent(100 * max(positive, negative) / len(values)),
        "consistency_value": max(positive, negative) / len(values),
        "variation_value": pstdev(values) if len(values) > 1 else None,
    }


def method_summary(matches):
    one_day = period_summary(matches, 1)
    volume_values = [
        row["volume_ratio"] for row in matches
        if row["returns"][1] is not None and row["volume_ratio"] is not None
    ]
    above_normal = (
        format_percent(100 * sum(value > 1 for value in volume_values) / len(volume_values))
        if volume_values else "N/A"
    )
    return {
        "count": one_day["count"],
        "median": one_day["median"],
        "positive": one_day["positive"],
        "median_absolute": one_day["median_absolute"],
        "variation": one_day["variation"],
        "consistency": one_day["consistency"],
        "above_normal": above_normal,
        "volume_count": len(volume_values),
        "consistency_value": one_day["consistency_value"],
        "variation_value": one_day["variation_value"],
    }


def home(request):
    ticker = request.GET.get("ticker", "TSLA").strip().upper()
    if not re.fullmatch(r"[A-Z0-9.\-]{1,12}", ticker):
        ticker = "TSLA"

    period = request.GET.get("period", "all")
    if period not in ("all", "1", "3", "5", "10"):
        period = "all"

    method_names = dict(MATCH_METHODS)
    match_method = request.GET.get("match", "sentiment")
    if match_method not in method_names:
        match_method = "sentiment"

    articles = list(NewsArticle.objects.filter(ticker=ticker).order_by("-first_seen_at")[:10])
    prices = list(DailyPrice.objects.filter(ticker=ticker).order_by("date"))

    selected = None
    selected_id = request.GET.get("article", "")
    if selected_id.isdigit():
        selected = NewsArticle.objects.filter(ticker=ticker, pk=int(selected_id)).first()

    matches = []
    summary = {}
    comparisons = []
    most_consistent = None
    chart_points = []

    if selected:
        chosen_date = selected.first_seen_at.astimezone(EASTERN).date()
        candidates = [
            article for article in NewsArticle.objects.filter(
                ticker=ticker, first_seen_at__lt=selected.first_seen_at
            ).exclude(pk=selected.pk)
            if article.first_seen_at.astimezone(EASTERN).date() < chosen_date
        ]

        keyword_scores = headline_similarities(selected, candidates, ticker)
        reactions = {article.pk: price_reactions(article, prices) for article in candidates}
        matches_by_method = {
            method: find_matches(selected, candidates, keyword_scores, reactions, method)
            for method, _ in MATCH_METHODS
        }

        matches = matches_by_method[match_method]
        summary = {str(day): period_summary(matches, day) for day in PERIODS}
        chart_points = [{"day": 0, "value": 0.0}]
        chart_points.extend(
            {"day": day, "value": summary[str(day)]["median_value"]}
            for day in PERIODS if summary[str(day)]["median_value"] is not None
        )
        comparisons = [
            {
                "name": name,
                "selected": method == match_method,
                **method_summary(matches_by_method[method]),
            }
            for method, name in MATCH_METHODS
        ]
        # Compare only methods with at least three usable 1-day events.
        eligible = [row for row in comparisons if row["count"] >= 3]
        if eligible:
            most_consistent = max(
                eligible,
                key=lambda row: (
                    row["consistency_value"],
                    -row["variation_value"],
                    row["count"],
                ),
            )

    return render(request, "viewer/home.html", {
        "ticker": ticker,
        "articles": articles,
        "price_count": len(prices),
        "selected": selected,
        "match_method": match_method,
        "match_methods": MATCH_METHODS,
        "period": period,
        "matches": matches,
        "summary": summary,
        "comparisons": comparisons,
        "most_consistent": most_consistent,
        "chart_points": chart_points,
    })
