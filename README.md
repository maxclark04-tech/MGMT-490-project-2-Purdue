# Stock Sentiment Analyzer

A web-based sentiment analysis app built with Streamlit, Plotly, and VADER.

## Project Description

This project is an interactive stock sentiment dashboard that collects news text (from live APIs or mock data), scores each item using VADER sentiment analysis, and visualizes how sentiment changes over configurable time windows. The application is designed for classroom use and demonstrates how unstructured financial text can be transformed into interpretable analytics for decision support.

## Project Goals

- Build a stable, browser-based sentiment analysis tool for stock tickers.
- Compare sentiment behavior across short-, medium-, and longer-term windows (7/30/90 days).
- Show transparent scoring logic (article-level score, label, aggregate, and trend).
- Enable source-aware analysis using NewsAPI and Marketaux, with clear fallback behavior.
- Support analyst communication with auto-generated textual summaries of recent news.

This project analyzes stock-related news text, assigns sentiment scores, and shows:
- aggregate sentiment
- a basic buy/sell/hold signal
- sentiment trend across time windows
- a source-level table with individual article scores
- an auto-generated text summary of recent news

## Tech Stack

- Python
- Streamlit (UI)
- Plotly (visualizations)
- Pandas / NumPy (data processing)
- VADER (`vaderSentiment`) for NLP sentiment scoring
- News APIs: NewsAPI and/or Marketaux (with mock fallback)

## Project Structure

- `app.py` - Main Streamlit application
- `requirements.txt` - Python dependencies
- `.streamlit/secrets.toml` - Local API keys (not committed)

## Features

- Ticker input (single or multiple, e.g. `AAPL, TSLA`)
- Adjustable lookback period (`7`, `30`, `90` days)
- Live data controls:
  - Auto
  - NewsAPI only
  - Marketaux only
  - Blend both
- Source filtering for loaded providers
- Per-article sentiment label (`positive`, `neutral`, `negative`)
- Daily sentiment trend chart (line or bar)
- Read-only summary text box for recent news narrative
- API diagnostics panel to verify key detection/health
- Robust fallback to mock data for app stability

## Instructions for Running the Application

### 1) Create and activate environment (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

### 3) Add API keys (optional but recommended)

Create:

`/Users/maxclark/Desktop/MGMT 490AIFA/Project 2/.streamlit/secrets.toml`

Add:

```toml
NEWS_API_KEY = "your_newsapi_key_here"
MARKETAUX_API_KEY = "your_marketaux_key_here"
```

If keys are missing or fail, the app uses mock news data so it still runs.

### 4) Run the app

```bash
python3 -m streamlit run app.py
```

Open the URL shown in terminal (usually `http://localhost:8501`).

## How the Sentiment Algorithm Works

1. Retrieve news rows (live APIs or mock generator)
2. For each row, compute VADER compound score in `[-1, 1]`
3. Convert score to labels:
   - positive: `compound >= 0.05`
   - negative: `compound <= -0.05`
   - neutral: otherwise
4. Aggregate:
   - Overall sentiment = mean compound across filtered rows
   - Trend = daily mean compound over selected lookback
5. Signal mapping:
   - `> 0.08` => Buy / Bullish tilt
   - `< -0.08` => Sell / Bearish tilt
   - otherwise => Hold / Neutral

## Using the App

1. Enter ticker(s) in sidebar.
2. Choose lookback window.
3. Toggle live API usage and source mode.
4. Use source filter to include/exclude providers.
5. Review:
   - aggregate metric + signal
   - summary text box
   - trend chart
   - row-level source table

## Troubleshooting

- `command not found` for pip/streamlit:
  - use `python3 -m pip install -r requirements.txt`
  - use `python3 -m streamlit run app.py`
- API key shows missing:
  - verify exact key names in `.streamlit/secrets.toml`
  - restart Streamlit after editing secrets
- Only one source appears:
  - ensure both keys are present and valid
  - use lookback `90` and liquid tickers like `AAPL`
  - check sidebar API diagnostics
- No rows after filtering:
  - select at least one provider with non-zero row count

## Notes

- This is an educational prototype, not investment advice.
- Sentiment should be used with other signals (fundamentals, valuation, macro context).
- API quotas and source coverage can affect results.

## AI Usage Disclosure and Reflection

### Disclosure

AI assistance was used during this project for:
- generating and refactoring portions of application code
- improving error handling and fallback logic
- drafting documentation and explanatory text
- iterating UI wording and feature structure

All code was reviewed, tested, and adapted by the project author before use.

### Reflection

AI tools accelerated development speed and helped identify edge cases (for example, missing API keys, empty filter selections, and source fallback behavior). The biggest value was rapid iteration and debugging support.  

However, AI-generated code still required human validation for correctness, clarity, and course alignment. In particular, API integration behavior, source filtering logic, and sentiment interpretation needed manual checking and adjustment.  

Overall, AI improved productivity and learning, but final accountability for design choices, testing quality, and interpretation remains with the student.
