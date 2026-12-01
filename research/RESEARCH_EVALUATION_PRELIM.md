# NewsViewer — Research Evaluation

Generated: 2026-12-01 22:14 UTC

## Purpose
Compare the three implemented headline-matching methods on saved financial news.
These are descriptive tests, not stock-price predictions.

## Dataset and procedure
- 949 news articles and 1610 daily price records across 7 tickers.
- Five articles selected per ticker at fixed positions (0%, 20%, 40%, 60%, 80%)
  in reverse chronological order. Date ties are ordered by article ID.
- Each article is compared only with older news about the same ticker from earlier Eastern dates.
- Each method displays at most ten matches, with repeated same-day headlines removed.
- Headline methods use a 0.08 TF-IDF/cosine similarity cutoff.
- Results come directly from NewsViewer's existing matching and price-calculation functions.

## Comparison results

| Method | Queries with matches | Total matches | Avg. matches/query | One-day returns | Avg. median absolute one-day move | Avg. same-direction rate | Median ranking time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sentiment | 35/35 | 333 | 9.51 | 322 | 2.98% | 62.60% | 0.329 ms |
| Headline Similarity | 34/35 | 199 | 5.69 | 193 | 2.88% | 67.61% | 0.133 ms |
| Headline + Sentiment | 31/35 | 110 | 3.14 | 108 | 2.70% | 78.78% | 0.089 ms |

The average same-direction rate is calculated separately for each query with
available returns. Methods returning few matches may appear more consistent
simply because of their small samples. It is not a predictive accuracy measure.
The timing measures only matching/ranking with shared TF-IDF and price
preparation already computed. Timing is machine-dependent.

## Qualitative relevance review

A separate CSV lists 22 of the highest-ranked headline-based matches
for the most recent selected article in each ticker.
Review each pair using this simple scale:
- 0 = unrelated or only a shared company/person name.
- 1 = broadly similar subject but not clearly the same type of financial event.
- 2 = clearly similar financial topic or event type.
Do not describe relevance as measured until this CSV has been reviewed.

## Interpretation

The sentiment-only method emphasizes coverage, not topic matching.
Headline Similarity is more selective because it requires shared wording.
Headline + Sentiment is the most selective because it applies both conditions.
This comparison cannot show which method predicts future prices better.
The manual relevance review is needed to evaluate topical usefulness.

## Limitations

- The dataset is saved historical news, not a random sample of all market news.
- Different query dates have different numbers of earlier eligible articles.
- Repeated historical events may appear across multiple selected-query results.
- Selected events and later stock returns are not independent causal observations.
- Headline similarity can miss synonyms or return broad but unrelated stories.
- Daily prices and RSS timestamps do not capture intraday reactions reliably.
- Small match groups can inflate apparent directional consistency.

## Reproduce

From the NewsViewer project folder with its database loaded, run:

```powershell
.\.venv\Scripts\python.exe research\evaluate_methods.py
```

The script writes this report, evaluation_results.csv, and
matching_relevance_review.csv into the research folder.
