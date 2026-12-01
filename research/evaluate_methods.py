r"""Compare NewsViewer's three matching methods using saved news and prices.

Run from the NewsViewer project folder:
    .\.venv\Scripts\python.exe research\evaluate_methods.py
"""

import csv
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


# Load the Django project
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django 

django.setup()

from viewer.models import DailyPrice, NewsArticle  
from viewer.news_analysis import headline_similarities  
from viewer.views import (  
    EASTERN,
    MATCH_METHODS,
    find_matches,
    price_reactions,
)


TICKERS = ("TSLA", "NVDA", "AAPL", "AMZN", "MSFT", "RKLB", "SPCX")
SAMPLE_POSITIONS = (0.0, 0.2, 0.4, 0.6, 0.8)
OUTPUT = ROOT / "research"


def date_in_eastern(article):
    return article.first_seen_at.astimezone(EASTERN).date()


def median_or_none(values):
    return statistics.median(values) if values else None


def display(value, decimals=2):
    return f"{value:.{decimals}f}" if value is not None else "N/A"


def write_csv(path, rows, columns):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def evaluate():
    OUTPUT.mkdir(exist_ok=True)
    results = []
    review = []
    ticker_counts = {}

    for ticker in TICKERS:
        articles = list(
            NewsArticle.objects.filter(ticker=ticker)
            .order_by("-first_seen_at", "pk")
        )
        prices = list(
            DailyPrice.objects.filter(ticker=ticker).order_by("date")
        )
        ticker_counts[ticker] = (len(articles), len(prices))
        if not articles:
            continue

        # Use five fixed positions across company's saved history.
        chosen_indexes = sorted({int(position * (len(articles) - 1)) for position in SAMPLE_POSITIONS})
        for position_index in chosen_indexes:
            selected = articles[position_index]
            selected_date = date_in_eastern(selected)
            candidates = [
                article for article in articles
                if article.pk != selected.pk
                and article.first_seen_at < selected.first_seen_at
                and date_in_eastern(article) < selected_date
            ]

            # Calculate the shared information once.
            start = time.perf_counter()
            scores = headline_similarities(selected, candidates, ticker)
            reactions = {
                article.pk: price_reactions(article, prices)
                for article in candidates
            }
            shared_time_ms = (time.perf_counter() - start) * 1000

            for method, name in MATCH_METHODS:
                # Time ranking separately from the shared comparison data.
                elapsed = []
                for _ in range(5):
                    start = time.perf_counter()
                    matches = find_matches(selected, candidates, scores, reactions, method)
                    elapsed.append((time.perf_counter() - start) * 1000)

                returns = [
                    row["returns"][1] for row in matches
                    if row["returns"][1] is not None
                ]
                positive = sum(value > 0 for value in returns)
                negative = sum(value < 0 for value in returns)
                volume = [
                    row["volume_ratio"] for row in matches
                    if row["returns"][1] is not None
                    and row["volume_ratio"] is not None
                ]

                results.append({
                    "ticker": ticker,
                    "sample_index": position_index,
                    "article_id": selected.pk,
                    "selected_headline": selected.headline,
                    "selected_date": selected_date.isoformat(),
                    "method": method,
                    "historical_candidates": len(candidates),
                    "matches": len(matches),
                    "with_1day_returns": len(returns),
                    "median_1day_return_pct": display(median_or_none(returns), 4),
                    "median_abs_1day_pct": display(median_or_none([abs(x) for x in returns]), 4),
                    "positive_rate_pct": display(100 * positive / len(returns) if returns else None),
                    "same_direction_rate_pct": display(
                        100 * max(positive, negative) / len(returns) if returns else None
                    ),
                    "above_normal_volume_pct": display(
                        100 * sum(v > 1 for v in volume) / len(volume) if volume else None
                    ),
                    "ranking_time_ms": display(statistics.median(elapsed), 4),
                    "shared_preparation_ms": display(shared_time_ms, 4),
                })

                # manual review helps test meaning
                if position_index == 0 and method in ("headline", "combined"):
                    for row in matches[:2]:
                        review.append({
                            "ticker": ticker,
                            "method": name,
                            "selected_headline": selected.headline,
                            "historical_match": row["article"].headline,
                            "match_score_pct": display(100 * row["score"]),
                            "relevance_0_to_2": "",
                            "reviewer_notes": "",
                        })

    if not results:
        raise RuntimeError("No matching news records were found. Load demo_data.json first.")

    columns = list(results[0])
    write_csv(OUTPUT / "evaluation_results.csv", results, columns)
    write_csv(
        OUTPUT / "matching_relevance_review.csv", review,
        ["ticker", "method", "selected_headline", "historical_match",
         "match_score_pct", "relevance_0_to_2", "reviewer_notes"],
    )

    count_news = NewsArticle.objects.filter(ticker__in=TICKERS).count()
    count_prices = DailyPrice.objects.filter(ticker__in=TICKERS).count()
    report = [
        "# NewsViewer — Research Evaluation",
        "",
        f"Generated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}",
        "",
        "## Purpose",
        "Compare the three implemented headline-matching methods on saved financial news.",
        "These are descriptive tests, not stock-price predictions.",
        "",
        "## Dataset and procedure",
        f"- {count_news} news articles and {count_prices} daily price records across {len(TICKERS)} tickers.",
        "- Five articles selected per ticker at fixed positions (0%, 20%, 40%, 60%, 80%)",
        "  in reverse chronological order. Date ties are ordered by article ID.",
        "- Each article is compared only with older news about the same ticker from earlier Eastern dates.",
        "- Each method displays at most ten matches, with repeated same-day headlines removed.",
        "- Headline methods use a 0.08 TF-IDF/cosine similarity cutoff.",
        "- Results come directly from NewsViewer's existing matching and price-calculation functions.",
        "",
        "## Comparison results",
        "",
        "| Method | Queries with matches | Total matches | Avg. matches/query | One-day returns | Avg. median absolute one-day move | Avg. same-direction rate | Median ranking time |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]

    summaries = []
    for method, name in MATCH_METHODS:
        rows = [row for row in results if row["method"] == method]
        count = len(rows)
        covered = sum(row["matches"] > 0 for row in rows)
        total_matches = sum(row["matches"] for row in rows)
        with_returns = sum(row["with_1day_returns"] for row in rows)
        abs_values = [float(row["median_abs_1day_pct"]) for row in rows if row["median_abs_1day_pct"] != "N/A"]
        consistency = [float(row["same_direction_rate_pct"]) for row in rows if row["same_direction_rate_pct"] != "N/A"]
        times = [float(row["ranking_time_ms"]) for row in rows]
        summaries.append((name, covered, count, total_matches, with_returns))
        report.append(
            f"| {name} | {covered}/{count} | {total_matches} | {total_matches/count:.2f} "
            f"| {with_returns} | {display(statistics.mean(abs_values) if abs_values else None)}% "
            f"| {display(statistics.mean(consistency) if consistency else None)}% "
            f"| {display(statistics.median(times), 3)} ms |"
        )

    report += [
        "",
        "The average same-direction rate is calculated separately for each query with",
        "available returns. Methods returning few matches may appear more consistent",
        "simply because of their small samples. It is not a predictive accuracy measure.",
        "The timing measures only matching/ranking with shared TF-IDF and price",
        "preparation already computed. Timing is machine-dependent.",
        "",
        "## Qualitative relevance review",
        "",
        f"A separate CSV lists {len(review)} of the highest-ranked headline-based matches",
        "for the most recent selected article in each ticker.",
        "Review each pair using this simple scale:",
        "- 0 = unrelated or only a shared company/person name.",
        "- 1 = broadly similar subject but not clearly the same type of financial event.",
        "- 2 = clearly similar financial topic or event type.",
        "Do not describe relevance as measured until this CSV has been reviewed.",
        "",
        "## Interpretation",
        "",
        "The sentiment-only method emphasizes coverage, not topic matching.",
        "Headline Similarity is more selective because it requires shared wording.",
        "Headline + Sentiment is the most selective because it applies both conditions.",
        "This comparison cannot show which method predicts future prices better.",
        "The manual relevance review is needed to evaluate topical usefulness.",
        "",
        "## Limitations",
        "",
        "- The dataset is saved historical news, not a random sample of all market news.",
        "- Different query dates have different numbers of earlier eligible articles.",
        "- Repeated historical events may appear across multiple selected-query results.",
        "- Selected events and later stock returns are not independent causal observations.",
        "- Headline similarity can miss synonyms or return broad but unrelated stories.",
        "- Daily prices and RSS timestamps do not capture intraday reactions reliably.",
        "- Small match groups can inflate apparent directional consistency.",
        "",
        "## Reproduce",
        "",
        "From the NewsViewer project folder with its database loaded, run:",
        "",
        "```powershell",
        ".\\.venv\\Scripts\\python.exe research\\evaluate_methods.py",
        "```",
        "",
        "The script writes this report, evaluation_results.csv, and",
        "matching_relevance_review.csv into the research folder.",
        "",
    ]
    (OUTPUT / "RESEARCH_EVALUATION.md").write_text("\n".join(report), encoding="utf-8")

    print(f"Dataset: {count_news} news articles, {count_prices} price records")
    for name, covered, count, matched, valid in summaries:
        print(f"{name}: {covered}/{count} queries covered, {matched} matches, {valid} one-day returns")
    print("Saved: research/RESEARCH_EVALUATION.md")
    print("Saved: research/evaluation_results.csv")
    print("Saved: research/matching_relevance_review.csv")


if __name__ == "__main__":
    evaluate()
