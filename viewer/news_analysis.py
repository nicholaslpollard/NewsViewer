
import math
import re
from collections import Counter

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


analyzer = SentimentIntensityAnalyzer()

# Use clear financial terms; other headlines can stay in the Other group.
EVENT_KEYWORDS = {
    "Earnings": ["earnings", "quarterly", "revenue", "profits", "guidance"],
    "Acquisition": ["acquisition", "merger", "acquire", "acquires", "takeover"],
    "Legal": ["lawsuit", "sued", "litigation", "settlement"],
    "Dividend": ["dividend", "dividends"],
    "Regulatory": ["antitrust", "regulator", "regulatory", "fda"],
    "Financing": ["financing", "debt offering", "stock offering"],
}

COMMON_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "after", "before",
    "about", "into", "more", "than", "amid", "says", "said", "will", "its",
    "stock", "stocks", "shares", "company", "companies", "today", "new",
    "are", "was", "has", "have", "had", "but", "not", "over", "under",
    "could", "would", "should", "their", "they", "year", "years",
    "why", "how", "what", "does", "can", "just", "now", "day", "week",
}


def analyze_headline(headline):
    text = headline.lower()
    category = "Other"

    for event, keywords in EVENT_KEYWORDS.items():
        if any(re.search(r"\b" + re.escape(word) + r"\b", text) for word in keywords):
            category = event
            break

    score = analyzer.polarity_scores(headline)["compound"]
    if score >= 0.05:
        sentiment = "positive"
    elif score <= -0.05:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    return category, sentiment, round(score, 4)


def headline_words(headline, ticker):
    text = headline.lower()

    # Join hyphenated words and simplify common word endings for any stock.
    text = re.sub(r"(?<=[a-z0-9])[-\u2010-\u2015](?=[a-z0-9])", "", text)
    ticker_parts = set(re.findall(r"[a-z0-9]+", ticker.lower()))
    words = []
    for word in re.findall(r"[a-z0-9]+", text):
        if len(word) < 3 or word in COMMON_WORDS or word in ticker_parts:
            continue
        if word.endswith("ies") and len(word) >= 6:
            word = word[:-3] + "y"
        elif word.endswith("ing") and len(word) >= 7:
            word = word[:-3]
        elif word.endswith("ed") and len(word) >= 6:
            word = word[:-2]
        elif word.endswith("es") and len(word) >= 7:
            word = word[:-2]
        elif word.endswith("s") and len(word) >= 5 and not word.endswith("ss"):
            word = word[:-1]
        words.append(word)
    return words


def _features(words, characters=False):
    features = Counter()
    for word in words:
        if not characters:
            features[word] += 1
        else:
            # Character groups help with small spelling and word-form differences.
            for length in (4, 5):
                for start in range(len(word) - length + 1):
                    features[word[start:start + length]] += 1
    return features


def _tfidf_vectors(documents):
    total = len(documents)
    counts = Counter()
    for words in documents:
        counts.update(words.keys())

    vectors = []
    for words in documents:
        vector = {}
        for word, count in words.items():
            # Ignore words shared by most headlines for this ticker.
            if total >= 8 and counts[word] >= total * 0.65:
                continue
            vector[word] = (1 + math.log(count)) * (
                1 + math.log((total + 1) / (counts[word] + 1))
            )
        size = math.sqrt(sum(weight * weight for weight in vector.values()))
        vectors.append({key: value / size for key, value in vector.items()} if size else {})
    return vectors


def _cosine(first, second):
    return sum(weight * second.get(word, 0.0) for word, weight in first.items())


def headline_similarities(selected, candidates, ticker):
    """Compare headlines without stock-specific words or category rules."""
    articles = [selected] + list(candidates)
    words = [headline_words(article.headline, ticker) for article in articles]
    word_vectors = _tfidf_vectors([_features(item) for item in words])
    char_vectors = _tfidf_vectors([_features(item, characters=True) for item in words])

    return {
        article.pk: (
            0.70 * _cosine(word_vectors[0], word_vectors[index])
            + 0.30 * _cosine(char_vectors[0], char_vectors[index])
        )
        for index, article in enumerate(articles[1:], start=1)
    }
