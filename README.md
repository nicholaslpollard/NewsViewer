
# NewsViewer

**Historical Analysis of Market Reactions to Financial News**

CSCI 601 Advanced Programming — Final Semester Project

## About the Project

NewsViewer is a Python/Django web application for people who want to research how stocks reacted after similar financial news in the past. Users can choose a saved news article, compare it with earlier articles about the same stock, and examine price changes and trading volume after those historical events.

NewsViewer is an educational research tool. It does **not** predict stock prices or recommend trades.

## Main Features

- Search financial news already saved for a stock symbol.
- Review article headlines, sources, dates, event categories, and sentiment.
- Analyze headline sentiment with VADER and classify financial events using keywords.
- Compare older articles using three matching methods that work the same way for any ticker.
- See price changes after 1, 3, 5, and 10 trading sessions.
- View each event's next-day trading volume compared with its earlier average.
- View median returns, positive outcomes, median absolute moves, and variation.
- Compare all three matching methods in one table and identify the group with the most consistent historical direction (at least three valid events).
- View a chart of median historical returns for the selected method.

## How the Matching Works

1. **Sentiment:** Uses VADER to find earlier headlines with the same positive, negative, or neutral label. It measures tone, not the subject of the story.
2. **Headline Similarity:** Uses word-level and character-group TF-IDF with cosine similarity. Hyphens, common endings, and frequent words are handled automatically. A minimum similarity score of 0.08 is required.
3. **Headline + Sentiment:** Requires both the headline similarity threshold and the same VADER sentiment label.

These rules do not depend on a hard-coded list of companies, products, or sector-specific synonyms. Words found in most headlines about a ticker are given no weight. Event categories are shown as extra information but **do not control matching**. The categories use a small list of recognizable financial terms; other headlines can remain in the `Other` category.

Only articles from earlier calendar dates are used. Up to ten results are shown, with duplicate headlines from the same date removed. **If no sufficiently similar headlines exist, the application reports no match rather than using unrelated articles.** Because these are text-based methods, they may still miss stories that describe the same event using completely different words.

## Financial Calculations

**Day 0** is the latest daily closing price available before the selected historical article. The calculation accounts for whether an article was published before or after the US stock-market close (4:00 p.m. Eastern time). Later periods count trading sessions, not calendar days.

**Return (%)** = `(future closing price / Day 0 closing price - 1) * 100`

For the matching historical events, the application calculates:

- **Median Return:** The middle percentage return.
- **Positive Outcomes:** Percentage of valid historical returns greater than zero.
- **Median Absolute Move:** The median size of the price change, ignoring direction.
- **Return Variation:** Standard deviation of the returns. Smaller values mean less variation in the sample.
- **Same-Direction Rate:** The larger of the positive and negative outcome percentages; flat returns still count toward the total.
- **Next-Day Volume Ratio:** Volume for the first following trading session divided by the average volume of up to 20 earlier sessions (at least five required).
- **Above-Normal Volume:** Percentage of matched events where the next-day volume ratio is greater than 1.0.

The app identifies the method with the highest same-direction rate among methods with at least three valid 1-day events. Ties use lower return variation, then more matching events. This is a description of the saved historical sample, **not** evidence of predictive accuracy. The methods can return different samples.

## Technologies and Project Structure

- **Python and Django:** Web application and server-side logic.
- **SQLite:** Local database for news and daily OHLCV stock prices.
- **Google News RSS:** Source of article headlines, dates, links, and publishers.
- **yfinance:** Downloads historical daily stock-price data.
- **VADER:** Calculates positive, neutral, and negative headline sentiment.
- **HTML, CSS, and JavaScript:** Website, tables, and chart (no chart library required).

Important files:

- `viewer/models.py` — Database tables.
- `viewer/news_analysis.py` — Sentiment, event classification, and headline similarity.
- `viewer/views.py` — Historical matching, returns, volume statistics, and summaries.
- `viewer/templates/viewer/home.html` — Website and chart.
- `viewer/management/commands/import_demo_data.py` — Imports news and price data.
- `viewer/management/commands/refresh_analysis.py` — Recalculates saved headline classifications.
- `viewer/tests.py` — Automated tests.
- `viewer/fixtures/demo_data.json` — Saved sample data for offline demonstrations.

## Installation (Windows PowerShell)

Python 3.12 or newer is recommended.

1. Download or clone this repository and open a terminal in the NewsViewer folder.
2. Create a Python environment and install the required libraries:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Create a `.env` file in the project folder with a Django secret key. You can generate one using this PowerShell block:

   ```powershell
   @'
   from pathlib import Path
   from django.core.management.utils import get_random_secret_key
   Path('.env').write_text('DJANGO_SECRET_KEY=' + get_random_secret_key() + '\n', encoding='utf-8')
   '@ | .\.venv\Scripts\python.exe
   ```

4. Set up SQLite and load the included example records:

   ```powershell
   .\.venv\Scripts\python.exe manage.py migrate
   .\.venv\Scripts\python.exe -X utf8 manage.py loaddata viewer/fixtures/demo_data.json
   ```

5. Start the application:

   ```powershell
   .\.venv\Scripts\python.exe manage.py runserver
   ```

6. Open `http://127.0.0.1:8000/` in a browser.

The sample data is included so the application can be demonstrated without contacting news or financial websites.

If you have data saved from an earlier version, update its headline classifications with:

```powershell
.\.venv\Scripts\python.exe manage.py refresh_analysis
```

To save the updated example data for another computer, export it after refreshing:

```powershell
.\.venv\Scripts\python.exe -X utf8 manage.py dumpdata viewer.NewsArticle viewer.DailyPrice --indent 2 -o viewer/fixtures/demo_data.json
```

## Using NewsViewer

1. Enter a saved stock ticker, such as `TSLA` or `NVDA`, and click **Search News**.
2. Choose an article and click **Analyze**.
3. Select a matching method and a price comparison period, then click **Apply**.
4. Explore the earlier articles, price returns, trading-volume ratios, summary table, chart, and matching-method comparison.

The search does not automatically fetch new companies. New symbols must be imported first.

## Importing More Data

With an internet connection, the included command can import data for another stock:

```powershell
.\.venv\Scripts\python.exe manage.py import_demo_data --ticker AAPL --company "Apple Inc" --lookback 180
```

The command downloads daily prices and Google News RSS items, calculates headline sentiment/categories, and saves them to SQLite. News services may limit requests or return incomplete data.

## Testing

Run the automated tests:

```powershell
.\.venv\Scripts\python.exe -X utf8 manage.py test viewer
```

The tests cover saved data, main pages, comparison methods, sentiment classification, headline similarity, price calculations, missing values, and summary statistics.

## Important Limitations

- Sentiment is calculated from **headlines only**, using a general-purpose sentiment analyzer (VADER), not a finance-specific model.
- Event categories use a deliberately limited set of financial keywords. Some events will appear as `Other`.
- RSS timestamps may not be the exact original publication time, affecting the closing-price baseline.
- Daily price and volume data cannot capture minute-by-minute market reactions.
- Similar wording does not guarantee two articles describe the same event. Completely different words for the same topic may not match.
- The chart and statistics summarize historical samples and do not establish that news caused a particular price movement.
- Missing historical price or volume data is shown as `N/A` rather than estimated.
