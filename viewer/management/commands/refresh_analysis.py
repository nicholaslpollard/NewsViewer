
from django.core.management.base import BaseCommand

from viewer.models import NewsArticle
from viewer.news_analysis import analyze_headline


class Command(BaseCommand):
    help = "Update saved headlines with the current sentiment and event rules"

    def handle(self, *args, **options):
        updated = 0
        for article in NewsArticle.objects.all().iterator():
            category, sentiment, score = analyze_headline(article.headline)
            if (article.event_category, article.sentiment, article.sentiment_score) != (
                category, sentiment, score
            ):
                article.event_category = category
                article.sentiment = sentiment
                article.sentiment_score = score
                article.save(update_fields=["event_category", "sentiment", "sentiment_score"])
                updated += 1

        self.stdout.write(self.style.SUCCESS(f"Updated {updated} saved headlines."))
