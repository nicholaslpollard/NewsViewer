# NewsViewer — Final Research Evaluation (With Headline Relevance Review)

Generated: 2026-12-01 22:15 UTC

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
| Sentiment | 35/35 | 333 | 9.51 | 322 | 2.98% | 62.60% | 0.269 ms |
| Headline Similarity | 34/35 | 199 | 5.69 | 193 | 2.88% | 67.61% | 0.147 ms |
| Headline + Sentiment | 31/35 | 110 | 3.14 | 108 | 2.70% | 78.78% | 0.083 ms |

The average same-direction rate is calculated separately for each query with
available returns. Methods returning few matches may appear more consistent
simply because of their small samples. It is not a predictive accuracy measure.
The timing measures only matching/ranking with shared TF-IDF and price
preparation already computed. Timing is machine-dependent.

## Qualitative relevance review (completed)

A reviewer assigned relevance scores to the **22 displayed headline pairs** using
only the headline text. The pairs comprise **14 distinct selected/historical pairs**:
8 were repeated because both Headline Similarity and Headline + Sentiment returned
exactly the same pair. Scores were applied consistently to those repeated pairs.

Scoring rubric: **0** = unrelated or merely shared company/person name;
**1** = broadly related topic without clear event-type alignment;
**2** = clearly similar financial topic or event type. A 2 does not imply the
same real-world occurrence or that both articles are about the same company.

| Method | Displayed pairs | Score 0 | Score 1 | Score 2 | Score 2 share | Mean score (0–2) |
|---|---:|---:|---:|---:|---:|---:|
| Headline Similarity | 12 | 4 | 3 | 5 | 41.7% | 1.08 |
| Headline + Sentiment | 10 | 2 | 3 | 5 | 50.0% | 1.30 |

Across **14 distinct pairs**, the score breakdown was **6 at 0, 3 at 1,
and 5 at 2**. The scored examples and reasoning appear in
`matching_relevance_scored.csv`. This is a **small, deliberately selected sample
of top-ranked results from the most recent article per ticker**, not a blind,
representative evaluation of all 35 queries. The same pair can appear under
both methods, so their scores are **not independent samples**.

**What the examples reveal:** Microsoft price outlooks and SpaceX investment
projections show clear topical similarity. The Tesla and Zoox stories both
concern robotaxi services, but the older article describes a competitor.
Nvidia CEO-scandal headlines matched Nvidia earnings and valuation stories
that are not the same topic. The selected Amazon headline is too vague to
verify a shared subject beyond the CEO or company name. Some higher scoring
matches are not direct instances of the same company event.

**Interpretation:** In this illustrative sample, combined matching had a
slightly higher fraction of score-2 results (50.0% versus 41.7%).
That is **not proof** that combined matching generally improves relevance,
only that it returned fewer and somewhat different results in these examples.
Additional, blinded relevance assessments would be needed for a reliable
accuracy comparison. The textual similarity score is **not a probability**.

## Interpretation

The sentiment-only method emphasizes coverage, not topic matching.
Headline Similarity is more selective because it requires shared wording.
Headline + Sentiment is the most selective because it applies both conditions.
This comparison cannot show which method predicts future prices better.
The completed illustrative relevance review provides a preliminary, subjective check of topical usefulness, not a validated model-accuracy estimate.

## Limitations

- The dataset is saved historical news, not a random sample of all market news.
- Different query dates have different numbers of earlier eligible articles.
- Repeated historical events may appear across multiple selected-query results.
- Selected events and later stock returns are not independent causal observations.
- Headline similarity can miss synonyms or return broad but unrelated stories.
- Daily prices and RSS timestamps do not capture intraday reactions reliably.
- Small match groups can inflate apparent directional consistency.
- The qualitative review uses only headlines and subjective labels, not full article text.
- Duplicate pairs across methods limit independent comparison; only the newest article per ticker was hand-reviewed.
- Ranking-time values exclude shared preparation and should not be interpreted as end-to-end speed.

## Reproduce

From the NewsViewer project folder with its database loaded, run:

```powershell
.\.venv\Scripts\python.exe research\evaluate_methods.py
```

The script writes the generated RESEARCH_EVALUATION.md, evaluation_results.csv, and
matching_relevance_review.csv into the research folder. **This reviewed report is a
separate final artifact**: rerunning the evaluation script does not regenerate the
manual relevance scores. Preserve `FINAL_RESEARCH_REPORT.md` and
`matching_relevance_scored.csv` when regenerating the automated reports.
