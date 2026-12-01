
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest import TestCase as PythonTestCase

from django.test import TestCase

from .models import DailyPrice, NewsArticle
from .news_analysis import analyze_headline, headline_similarities
from .views import MATCH_METHODS, match_score, period_summary, price_reactions


class NewsAnalysisTests(PythonTestCase):
    def test_positive_sentiment_and_earnings_category(self):
        category, sentiment, score = analyze_headline(
            "Company reports excellent quarterly profits and strong growth"
        )
        self.assertEqual(category, "Earnings")
        self.assertEqual(sentiment, "positive")
        self.assertGreater(score, 0)

    def test_legal_category(self):
        category, _, _ = analyze_headline("Company faces lawsuit over disputed contract")
        self.assertEqual(category, "Legal")

    def test_category_keywords_match_whole_words(self):
        category, _, _ = analyze_headline("New nonprofit organization expands operations")
        self.assertNotEqual(category, "Earnings")

    def test_tfidf_prefers_similar_headlines(self):
        selected = SimpleNamespace(pk=1, headline="Company reports earnings and revenue growth")
        similar = SimpleNamespace(pk=2, headline="Company earnings and revenue rise again")
        different = SimpleNamespace(pk=3, headline="Space mission sends rocket into orbit")
        scores = headline_similarities(selected, [similar, different], "TSLA")
        self.assertGreater(scores[2], scores[3])
        self.assertGreater(scores[2], 0)

    def test_combined_requires_both_wording_and_sentiment(self):
        selected = SimpleNamespace(event_category="Other", sentiment="positive")
        same = SimpleNamespace(event_category="Other", sentiment="positive")
        different = SimpleNamespace(event_category="Earnings", sentiment="negative")
        self.assertIsNotNone(match_score(selected, same, 0.3, "combined"))
        self.assertIsNone(match_score(selected, same, 0.01, "combined"))
        self.assertIsNone(match_score(selected, different, 0.3, "combined"))

    def test_categories_do_not_control_headline_matches(self):
        selected = SimpleNamespace(event_category="Other", sentiment="positive")
        other = SimpleNamespace(event_category="Earnings", sentiment="negative")
        self.assertIsNotNone(match_score(selected, other, 0.3, "headline"))

    def test_hyphenated_words_and_plurals(self):
        selected = SimpleNamespace(pk=1, headline="Tesla Robo-Taxi service expands")
        related = SimpleNamespace(pk=2, headline="Robotaxis expand to another city")
        unrelated = SimpleNamespace(pk=3, headline="Quarterly earnings reported today")
        scores = headline_similarities(selected, [related, unrelated], "TSLA")
        self.assertGreater(scores[2], scores[3])
        self.assertGreaterEqual(scores[2], 0.08)

    def test_no_match_for_unrelated_headlines(self):
        selected = SimpleNamespace(pk=1, headline="Company files bankruptcy petition")
        different = SimpleNamespace(pk=2, headline="Satellite launches into orbit")
        score = headline_similarities(selected, [different], "XYZ")[2]
        self.assertLess(score, 0.08)

    def test_trading_day_returns_and_volume(self):
        days = [
            date(2026, 10, 26), date(2026, 10, 27), date(2026, 10, 28),
            date(2026, 10, 29), date(2026, 10, 30), date(2026, 11, 2),
            date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5),
            date(2026, 11, 6),
        ]
        closing_prices = [100, 100, 100, 100, 100, 105, 110, 115, 120, 125]
        prices = [
            SimpleNamespace(date=day, close=close, volume=150 if i == 5 else 100)
            for i, (day, close) in enumerate(zip(days, closing_prices))
        ]

        # A morning headline starts from the previous day's closing price.
        article = SimpleNamespace(first_seen_at=datetime(2026, 11, 2, 13, tzinfo=timezone.utc))
        baseline, returns, volume_ratio = price_reactions(article, prices)
        self.assertEqual(baseline, 100)
        self.assertAlmostEqual(returns[1], 5)
        self.assertAlmostEqual(returns[3], 15)
        self.assertIsNone(returns[10])
        self.assertAlmostEqual(volume_ratio, 1.5)

        # After the market has closed, that day's closing price is available.
        after_close = SimpleNamespace(first_seen_at=datetime(2026, 11, 2, 22, tzinfo=timezone.utc))
        baseline, returns, _ = price_reactions(after_close, prices)
        self.assertEqual(baseline, 105)
        self.assertAlmostEqual(returns[1], (110 / 105 - 1) * 100)

    def test_missing_earlier_price_data(self):
        article = SimpleNamespace(first_seen_at=datetime(2026, 10, 1, tzinfo=timezone.utc))
        prices = [SimpleNamespace(date=date(2026, 10, 26), close=100, volume=100)]
        baseline, returns, volume_ratio = price_reactions(article, prices)
        self.assertIsNone(baseline)
        self.assertIsNone(returns[1])
        self.assertIsNone(volume_ratio)

    def test_summary_statistics(self):
        matches = [
            {"returns": {1: 5.0}, "volume_ratio": 1.2},
            {"returns": {1: -3.0}, "volume_ratio": 0.8},
        ]
        result = period_summary(matches, 1)
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["median"], "+1.00%")
        self.assertEqual(result["positive"], "50%")
        self.assertEqual(result["median_absolute"], "4.00%")
        self.assertEqual(result["variation"], "4.00%")


class DemoDataTests(TestCase):
    fixtures = ["demo_data.json"]

    def test_demo_data_loads(self):
        self.assertTrue(NewsArticle.objects.filter(ticker="TSLA").exists())
        self.assertTrue(DailyPrice.objects.filter(ticker="TSLA").exists())

    def test_homepage(self):
        response = self.client.get("/", {"ticker": "TSLA"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Available News Articles")

    def test_all_comparison_methods_load(self):
        article = NewsArticle.objects.filter(ticker="TSLA").order_by("-first_seen_at").first()
        for method, _ in MATCH_METHODS:
            with self.subTest(method=method):
                response = self.client.get("/", {
                    "ticker": "TSLA", "article": article.pk,
                    "match": method, "period": "all",
                })
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Compare the Matching Methods")
                self.assertEqual(len(response.context["comparisons"]), len(MATCH_METHODS))

    def test_sentiment_matches_have_the_same_sentiment(self):
        article = NewsArticle.objects.filter(ticker="TSLA").order_by("-first_seen_at").first()
        response = self.client.get("/", {
            "ticker": "TSLA", "article": article.pk,
            "match": "sentiment", "period": "all",
        })
        self.assertEqual(response.status_code, 200)
        for match in response.context["matches"]:
            self.assertEqual(match["article"].sentiment, article.sentiment)

    def test_missing_ticker_has_helpful_message(self):
        response = self.client.get("/", {"ticker": "NOTREAL"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "There is no saved news")
