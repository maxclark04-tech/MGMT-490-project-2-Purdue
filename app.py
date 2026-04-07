"""
Stock Sentiment Analyzer — Streamlit app with mock data.
Replace mock generators with real API calls where marked (NewsAPI, X/Twitter, etc.).
"""

from __future__ import annotations

import re
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import urlopen
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# -----------------------------------------------------------------------------
# Sentiment (VADER) — good for short text and headlines
# -----------------------------------------------------------------------------
try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

    _VADER_AVAILABLE = True
except Exception:  # pragma: no cover
    _VADER_AVAILABLE = False
    SentimentIntensityAnalyzer = None  # type: ignore


def _get_analyzer() -> "SentimentIntensityAnalyzer | None":
    if not _VADER_AVAILABLE:
        return None
    try:
        return SentimentIntensityAnalyzer()
    except Exception:
        return None


def analyze_text_compound(text: str, analyzer: "SentimentIntensityAnalyzer | None") -> float:
    """Return VADER compound score in [-1, 1]. Falls back to 0.0 on failure."""
    if not text or not str(text).strip():
        return 0.0
    if analyzer is None:
        return 0.0
    try:
        scores = analyzer.polarity_scores(str(text)[:8000])
        return float(scores.get("compound", 0.0))
    except Exception:
        return 0.0


def compound_to_label(compound: float) -> str:
    if compound >= 0.05:
        return "positive"
    if compound <= -0.05:
        return "negative"
    return "neutral"


def signal_from_aggregate(aggregate: float) -> tuple[str, str]:
    """(signal, explanation) — simple rule-based signal for analysts."""
    if aggregate > 0.08:
        return "Buy / Bullish tilt", "Aggregate sentiment is meaningfully positive vs. baseline."
    if aggregate < -0.08:
        return "Sell / Bearish tilt", "Aggregate sentiment is meaningfully negative vs. baseline."
    return "Hold / Neutral", "Sentiment is mixed or close to neutral; no strong directional read."


# -----------------------------------------------------------------------------
# Mock data — swap these for real API integrations
# -----------------------------------------------------------------------------

NEWS_TEMPLATES = [
    "{ticker} beats revenue expectations as margins improve, analysts raise targets",
    "Institutional investors trim {ticker} exposure amid sector rotation concerns",
    "{ticker} CEO outlines AI roadmap; shares volatile in after-hours trading",
    "Regulatory headline spooks {ticker} holders; legal experts see limited near-term risk",
    "{ticker} supply chain update: management confident on inventory and demand",
    "Wall Street desk: {ticker} valuation debate heats up after recent rally",
    "{ticker} dividend chatter grows as cash flow outlook stabilizes",
    "Macro data weighs on {ticker}; risk-off tone dominates the tape",
    "{ticker} partnership rumor mill: no confirmation from company spokesperson",
    "Earnings preview: {ticker} focus on guidance and cost discipline this quarter",
]

NEWS_OUTLETS = [
    "MarketWire Daily",
    "Finance Tribune",
    "Capital Observer",
    "Street Brief",
    "Globe Ledger",
]

SUMMARY_STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "with",
    "as",
    "by",
    "is",
    "are",
    "was",
    "were",
    "be",
    "from",
    "at",
    "this",
    "that",
    "it",
    "its",
    "after",
    "into",
    "amid",
    "over",
    "up",
    "down",
    "stock",
    "shares",
    "company",
    "today",
    "quarter",
    "market",
}

def parse_tickers(raw: str) -> list[str]:
    if not raw or not str(raw).strip():
        return []
    parts = re.split(r"[\s,;]+", str(raw).strip().upper())
    tickers = []
    for p in parts:
        p = re.sub(r"[^A-Z]", "", p)
        if 1 <= len(p) <= 5:
            tickers.append(p)
    # preserve order, unique
    seen = set()
    out = []
    for t in tickers:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def generate_mock_dataset(
    tickers: list[str],
    lookback_days: int,
    rng: np.random.Generator,
    *,
    n_news_per_ticker_range: tuple[int, int] = (12, 28),
) -> pd.DataFrame:
    """
    Build a realistic mock corpus of news articles in [now - lookback_days, now].

    TODO: Replace with real fetches, e.g.:
      - News: https://newsapi.org/ (NewsAPI) — query by ticker/company name
    """
    if not tickers:
        return pd.DataFrame(
            columns=[
                "timestamp_utc",
                "ticker",
                "source_type",
                "text",
                "display_source",
            ]
        )

    now = datetime.now(timezone.utc)
    start = now - timedelta(days=int(lookback_days))

    rows: list[dict] = []

    for ticker in tickers:
        n_news = int(rng.integers(n_news_per_ticker_range[0], n_news_per_ticker_range[1] + 1))

        for _ in range(n_news):
            ts = start + timedelta(seconds=float(rng.uniform(0, (now - start).total_seconds())))
            template = str(rng.choice(NEWS_TEMPLATES))
            text = template.format(ticker=ticker)
            outlet = str(rng.choice(NEWS_OUTLETS))
            rows.append(
                {
                    "timestamp_utc": ts,
                    "ticker": ticker,
                    "source_type": "news",
                    "text": text,
                    "display_source": outlet,
                }
            )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.sort_values("timestamp_utc", ascending=False).reset_index(drop=True)
    return df


def _safe_parse_newsapi_time(value: str) -> datetime:
    """Parse NewsAPI publishedAt safely, fallback to current UTC timestamp."""
    try:
        # NewsAPI typically uses ISO 8601 with trailing Z
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


@st.cache_data(ttl=900, show_spinner=False)
def fetch_newsapi_dataset(
    tickers: tuple[str, ...],
    lookback_days: int,
    api_key: str,
    per_ticker_limit: int = 50,
) -> pd.DataFrame:
    """
    Fetch news from NewsAPI for each ticker.
    Returns empty DataFrame on any failure to keep UI stable.
    """
    if not tickers or not api_key:
        return pd.DataFrame(columns=["timestamp_utc", "ticker", "source_type", "text", "display_source"])

    from_dt = (datetime.now(timezone.utc) - timedelta(days=int(lookback_days))).strftime("%Y-%m-%d")
    rows: list[dict] = []

    for ticker in tickers:
        params = {
            "q": ticker,
            "from": from_dt,
            "sortBy": "publishedAt",
            "language": "en",
            "pageSize": int(per_ticker_limit),
            "apiKey": api_key,
        }
        url = f"https://newsapi.org/v2/everything?{urlencode(params)}"

        try:
            with urlopen(url, timeout=12) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except Exception:
            continue

        if not isinstance(payload, dict) or payload.get("status") != "ok":
            continue

        for article in payload.get("articles", []) or []:
            if not isinstance(article, dict):
                continue
            title = str(article.get("title") or "").strip()
            description = str(article.get("description") or "").strip()
            text = " - ".join([x for x in [title, description] if x]).strip()
            if not text:
                continue
            source_name = str((article.get("source") or {}).get("name") or "NewsAPI")
            published_at = _safe_parse_newsapi_time(str(article.get("publishedAt") or ""))
            rows.append(
                {
                    "timestamp_utc": published_at,
                    "ticker": ticker,
                    "source_type": "news",
                    "text": text,
                    "display_source": source_name,
                }
            )

    if not rows:
        return pd.DataFrame(columns=["timestamp_utc", "ticker", "source_type", "text", "display_source"])

    out = pd.DataFrame(rows)
    out = out.sort_values("timestamp_utc", ascending=False).reset_index(drop=True)
    return out


@st.cache_data(ttl=900, show_spinner=False)
def fetch_marketaux_dataset(
    tickers: tuple[str, ...],
    lookback_days: int,
    api_key: str,
    per_ticker_limit: int = 50,
) -> pd.DataFrame:
    """
    Fetch news from Marketaux for each ticker.
    Returns empty DataFrame on failure to keep the app stable.
    """
    if not tickers or not api_key:
        return pd.DataFrame(columns=["timestamp_utc", "ticker", "source_type", "text", "display_source"])

    from_dt = (datetime.now(timezone.utc) - timedelta(days=int(lookback_days))).strftime("%Y-%m-%d")
    rows: list[dict] = []

    for ticker in tickers:
        params = {
            "symbols": ticker,
            "language": "en",
            "filter_entities": "true",
            "limit": int(per_ticker_limit),
            "published_after": from_dt,
            "api_token": api_key,
        }
        url = f"https://api.marketaux.com/v1/news/all?{urlencode(params)}"

        try:
            with urlopen(url, timeout=12) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except Exception:
            continue

        data = payload.get("data", []) if isinstance(payload, dict) else []
        if not isinstance(data, list):
            continue

        for article in data:
            if not isinstance(article, dict):
                continue
            title = str(article.get("title") or "").strip()
            description = str(article.get("description") or "").strip()
            snippet = str(article.get("snippet") or "").strip()
            text = " - ".join([x for x in [title, description, snippet] if x]).strip()
            if not text:
                continue
            source_name = str(article.get("source") or "Marketaux")
            published_at = _safe_parse_newsapi_time(str(article.get("published_at") or ""))
            rows.append(
                {
                    "timestamp_utc": published_at,
                    "ticker": ticker,
                    "source_type": "news",
                    "text": text,
                    "display_source": source_name,
                }
            )

    if not rows:
        return pd.DataFrame(columns=["timestamp_utc", "ticker", "source_type", "text", "display_source"])

    out = pd.DataFrame(rows)
    out = out.sort_values("timestamp_utc", ascending=False).reset_index(drop=True)
    return out


@st.cache_data(ttl=300, show_spinner=False)
def check_newsapi_status(api_key: str) -> tuple[bool, str]:
    """Return (ok, message) for NewsAPI key health."""
    if not api_key:
        return False, "Missing NEWS_API_KEY"
    params = {
        "q": "AAPL",
        "language": "en",
        "pageSize": 1,
        "apiKey": api_key,
    }
    url = f"https://newsapi.org/v2/everything?{urlencode(params)}"
    try:
        with urlopen(url, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return False, f"Request failed: {e}"
    if not isinstance(payload, dict):
        return False, "Unexpected response format"
    if payload.get("status") == "ok":
        return True, "Key accepted"
    return False, f"{payload.get('code', 'error')}: {payload.get('message', 'Unknown error')}"


@st.cache_data(ttl=300, show_spinner=False)
def check_marketaux_status(api_key: str) -> tuple[bool, str]:
    """Return (ok, message) for Marketaux key health."""
    if not api_key:
        return False, "Missing MARKETAUX_API_KEY"
    params = {
        "symbols": "AAPL",
        "language": "en",
        "limit": 1,
        "api_token": api_key,
    }
    url = f"https://api.marketaux.com/v1/news/all?{urlencode(params)}"
    try:
        with urlopen(url, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return False, f"Request failed: {e}"
    if not isinstance(payload, dict):
        return False, "Unexpected response format"
    # Marketaux returns "data" list on success
    if isinstance(payload.get("data"), list):
        return True, "Key accepted"
    msg = payload.get("error", {}).get("message") if isinstance(payload.get("error"), dict) else None
    if msg:
        return False, str(msg)
    return False, "Key rejected or quota/plan issue"


def compute_aggregate_sentiment(df: pd.DataFrame) -> float:
    """Aggregate mean of compound scores. Empty -> 0.0."""
    if df.empty or "compound" not in df.columns:
        return 0.0
    return float(df["compound"].mean())


def build_news_summary(df: pd.DataFrame, tickers: list[str], lookback_days: int) -> str:
    """Build a short analyst-friendly summary from the currently displayed news rows."""
    if df.empty:
        return "No news found for the current selection."

    total = int(len(df))
    pos = int((df["sentiment_label"] == "positive").sum())
    neg = int((df["sentiment_label"] == "negative").sum())
    neu = int((df["sentiment_label"] == "neutral").sum())

    top_pos = (
        df.sort_values("compound", ascending=False)
        .loc[:, ["ticker", "text", "compound"]]
        .head(1)
        .to_dict("records")
    )
    top_neg = (
        df.sort_values("compound", ascending=True)
        .loc[:, ["ticker", "text", "compound"]]
        .head(1)
        .to_dict("records")
    )

    tokens = (
        df["text"]
        .astype(str)
        .str.lower()
        .str.findall(r"[a-z]{4,}")
        .explode()
        .dropna()
    )
    if tokens.empty:
        top_terms = []
    else:
        top_terms = [
            w
            for w, _ in tokens[~tokens.isin(SUMMARY_STOPWORDS)].value_counts().head(5).items()
            if w not in {t.lower() for t in tickers}
        ]

    parts = []
    parts.append(
        f"Across {total} article(s) in the last {lookback_days} day(s) for {', '.join(tickers)}, "
        f"sentiment splits into {pos} positive, {neg} negative, and {neu} neutral items."
    )
    if top_terms:
        parts.append(f"Most recurring themes/terms: {', '.join(top_terms)}.")
    if top_pos:
        p = top_pos[0]
        parts.append(f"Most positive headline ({p['ticker']}, {p['compound']:+.2f}): {p['text']}")
    if top_neg:
        n = top_neg[0]
        parts.append(f"Most negative headline ({n['ticker']}, {n['compound']:+.2f}): {n['text']}")
    return " ".join(parts)


def daily_sentiment_series(df: pd.DataFrame) -> pd.DataFrame:
    """One row per calendar day: mean compound and count."""
    if df.empty or "timestamp_utc" not in df.columns:
        return pd.DataFrame(columns=["date", "mean_compound", "n"])
    x = df.copy()
    x["date"] = pd.to_datetime(x["timestamp_utc"], utc=True).dt.date
    g = x.groupby("date", as_index=False).agg(mean_compound=("compound", "mean"), n=("compound", "count"))
    g["date"] = pd.to_datetime(g["date"])
    return g.sort_values("date")


def build_trend_chart(daily: pd.DataFrame, title: str) -> go.Figure:
    if daily.empty:
        fig = go.Figure()
        fig.update_layout(
            title=title,
            annotations=[
                dict(
                    text="No data in this window / filter.",
                    xref="paper",
                    yref="paper",
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                    font=dict(size=16),
                )
            ],
            xaxis_title="Date",
            yaxis_title="Mean sentiment (compound)",
            height=420,
            margin=dict(l=40, r=20, t=50, b=40),
        )
        return fig

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=daily["date"],
            y=daily["mean_compound"],
            mode="lines+markers",
            name="Daily mean",
            line=dict(width=2),
            marker=dict(size=6),
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color="rgba(128,128,128,0.6)", annotation_text="Neutral")
    fig.update_layout(
        title=title,
        xaxis_title="Date (UTC)",
        yaxis_title="Mean VADER compound",
        height=420,
        margin=dict(l=40, r=20, t=50, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        yaxis=dict(range=[-1, 1]),
    )
    return fig


# -----------------------------------------------------------------------------
# Streamlit UI
# -----------------------------------------------------------------------------

st.set_page_config(page_title="Stock Sentiment Analyzer", layout="wide")

st.title("Stock Sentiment Analyzer")
st.caption(
    "News-only sentiment analyzer with optional live NewsAPI data and mock fallback."
)

if not _VADER_AVAILABLE:
    st.error(
        "VADER is not available. Install dependencies: `pip install -r requirements.txt` "
        "and restart the app."
    )
    st.stop()

analyzer = _get_analyzer()
if analyzer is None:
    st.error("Could not initialize the sentiment analyzer. Check your environment.")
    st.stop()

with st.sidebar:
    st.header("Controls")
    tickers_raw = st.text_input(
        "Ticker(s)",
        value="AAPL, MSFT",
        help="Comma or space separated (e.g. AAPL, TSLA).",
    )
    lookback_days = st.select_slider(
        "Lookback period",
        options=[7, 30, 90],
        value=30,
        help="Data and charts update for this selected lookback window.",
    )
    prefer_live_news = st.toggle(
        "Use live API data (if key exists)",
        value=True,
        help="If enabled, app tries NEWS_API_KEY then MARKETAUX_API_KEY. Falls back to mock data when needed.",
    )
    live_source_mode = st.selectbox(
        "Live source toggle",
        options=["Auto", "NewsAPI only", "Marketaux only", "Blend both"],
        index=0,
        help="Choose which provider(s) to query when live mode is enabled.",
    )
    st.divider()
    seed = st.number_input("Random seed (mock data)", value=42, step=1, help="Reproducible mock corpus per seed.")
    st.caption("Stability: invalid tickers are ignored; empty states never crash the app.")

tickers = parse_tickers(tickers_raw)

if not tickers:
    st.warning("Enter at least one valid ticker (letters only, length 1–5).")
    st.stop()

try:
    rng = np.random.default_rng(int(seed))
except Exception:
    rng = np.random.default_rng(42)

news_api_key = str(st.secrets.get("NEWS_API_KEY", "")).strip()
marketaux_api_key = str(st.secrets.get("MARKETAUX_API_KEY", "")).strip()
raw_df = pd.DataFrame()
data_mode_label = "Mock news"
provider_col = "provider"

with st.sidebar.expander("API diagnostics"):
    st.write(f"NEWS_API_KEY detected: {'Yes' if bool(news_api_key) else 'No'}")
    st.write(f"MARKETAUX_API_KEY detected: {'Yes' if bool(marketaux_api_key) else 'No'}")
    run_diag = st.button("Check API keys now", use_container_width=True)
    if run_diag:
        news_ok, news_msg = check_newsapi_status(news_api_key)
        mkt_ok, mkt_msg = check_marketaux_status(marketaux_api_key)
        st.write(f"NewsAPI: {'OK' if news_ok else 'Issue'} - {news_msg}")
        st.write(f"Marketaux: {'OK' if mkt_ok else 'Issue'} - {mkt_msg}")

if prefer_live_news:
    frames: list[pd.DataFrame] = []

    if live_source_mode in ("Auto", "NewsAPI only", "Blend both") and news_api_key:
        try:
            news_df = fetch_newsapi_dataset(tuple(tickers), int(lookback_days), news_api_key)
            if not news_df.empty:
                news_df[provider_col] = "NewsAPI"
                frames.append(news_df)
        except Exception:
            pass

    if live_source_mode in ("Auto", "Marketaux only", "Blend both") and marketaux_api_key:
        try:
            marketaux_df = fetch_marketaux_dataset(tuple(tickers), int(lookback_days), marketaux_api_key)
            if not marketaux_df.empty:
                marketaux_df[provider_col] = "Marketaux"
                frames.append(marketaux_df)
        except Exception:
            pass

    if frames:
        if live_source_mode == "NewsAPI only":
            raw_df = next((f for f in frames if "NewsAPI" in set(f[provider_col].unique())), pd.DataFrame())
            data_mode_label = "Live NewsAPI" if not raw_df.empty else data_mode_label
        elif live_source_mode == "Marketaux only":
            raw_df = next((f for f in frames if "Marketaux" in set(f[provider_col].unique())), pd.DataFrame())
            data_mode_label = "Live Marketaux" if not raw_df.empty else data_mode_label
        elif live_source_mode == "Blend both":
            raw_df = pd.concat(frames, ignore_index=True)
            data_mode_label = "Live Blend (NewsAPI + Marketaux)"
        else:
            # Auto: load all available live providers so source filtering can toggle between them.
            raw_df = pd.concat(frames, ignore_index=True)
            data_mode_label = "Live Auto (available providers)"

try:
    if raw_df.empty:
        raw_df = generate_mock_dataset(tickers, lookback_days=int(lookback_days), rng=rng)
        raw_df[provider_col] = "Mock"
        data_mode_label = "Mock news"
except Exception as e:
    st.error(f"Data retrieval failed: {e}")
    st.stop()

if raw_df.empty:
    st.info("No rows found for this query and lookback window.")
    st.stop()

# Score each row
compounds: list[float] = []
labels: list[str] = []
for _, row in raw_df.iterrows():
    c = analyze_text_compound(str(row.get("text", "")), analyzer)
    compounds.append(c)
    labels.append(compound_to_label(c))

scored = raw_df.copy()
scored["compound"] = compounds
scored["sentiment_label"] = labels

source_options: list[str] = []
if provider_col in scored.columns:
    source_options.extend(sorted([str(x) for x in scored[provider_col].dropna().unique()]))

# Keep provider options visible in the filter even when one source has 0 rows in this query.
if news_api_key and "NewsAPI" not in source_options:
    source_options.append("NewsAPI")
if marketaux_api_key and "Marketaux" not in source_options:
    source_options.append("Marketaux")
if "Mock" in set(scored.get(provider_col, pd.Series(dtype=str)).astype(str).tolist()) and "Mock" not in source_options:
    source_options.append("Mock")
source_options = sorted(source_options)

# Persist filter state across reruns so the user's selection does not get reset.
if "selected_sources" not in st.session_state:
    st.session_state["selected_sources"] = source_options.copy()
else:
    current = [s for s in st.session_state["selected_sources"] if s in source_options]
    if not current and source_options:
        current = source_options.copy()
    st.session_state["selected_sources"] = current

selected_sources = st.sidebar.multiselect(
    "Filter loaded sources",
    options=source_options,
    key="selected_sources",
    help="Toggle which loaded sources are included in sentiment, summary, charts, and table.",
)
row_counts = scored[provider_col].value_counts().to_dict() if provider_col in scored.columns else {}
if source_options:
    counts_label = ", ".join([f"{src}: {int(row_counts.get(src, 0))}" for src in source_options])
    st.sidebar.caption(f"Rows by source -> {counts_label}")

if provider_col in scored.columns:
    if selected_sources:
        filtered = scored[scored[provider_col].isin(selected_sources)].copy()
    else:
        filtered = scored.iloc[0:0].copy()
else:
    filtered = scored.copy()

try:
    aggregate = compute_aggregate_sentiment(filtered)
except Exception:
    aggregate = 0.0

signal, signal_note = signal_from_aggregate(aggregate)

# Layout
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("Tickers", ", ".join(tickers))
with c2:
    st.metric("Lookback (days)", str(int(lookback_days)))
with c3:
    st.metric("Aggregate sentiment", f"{aggregate:+.3f}", help="Mean VADER compound for news items.")
with c4:
    st.metric("Signal", signal, help=f"Current feed: {data_mode_label}")

st.info(signal_note)
st.caption(f"Data source currently in use: **{data_mode_label}**")

st.subheader("Recent news summary")
# Force black text in the summary text area for readability.
st.markdown(
    """
<style>
div[data-testid="stTextArea"] textarea {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
}
</style>
""",
    unsafe_allow_html=True,
)
try:
    summary_text = build_news_summary(filtered, tickers, int(lookback_days))
except Exception:
    summary_text = "Summary could not be generated for the current selection."
st.text_area(
    "Summary",
    value=summary_text,
    height=170,
    disabled=True,
    help="Auto-generated narrative from the selected news set.",
)

st.subheader("Sentiment trend (daily mean)")
chart_kind = st.radio("Chart type", options=["Line", "Bar"], horizontal=True)
daily = daily_sentiment_series(filtered)
try:
    base_title = f"News sentiment over last {lookback_days} days"
    if chart_kind == "Line":
        fig = build_trend_chart(daily, title=base_title)
    else:
        fig = go.Figure()
        if daily.empty:
            fig.update_layout(
                title=base_title,
                annotations=[
                    dict(
                        text="No data in this window / filter.",
                        xref="paper",
                        yref="paper",
                        x=0.5,
                        y=0.5,
                        showarrow=False,
                        font=dict(size=16),
                    )
                ],
                xaxis_title="Date",
                yaxis_title="Mean sentiment (compound)",
                height=420,
                margin=dict(l=40, r=20, t=50, b=40),
            )
        else:
            fig.add_trace(
                go.Bar(
                    x=daily["date"],
                    y=daily["mean_compound"],
                    name="Daily mean",
                )
            )
            fig.add_hline(
                y=0,
                line_dash="dot",
                line_color="rgba(128,128,128,0.6)",
                annotation_text="Neutral",
            )
            fig.update_layout(
                title=base_title,
                xaxis_title="Date (UTC)",
                yaxis_title="Mean VADER compound",
                height=420,
                margin=dict(l=40, r=20, t=50, b=40),
                yaxis=dict(range=[-1, 1]),
            )
    st.plotly_chart(fig, use_container_width=True)
except Exception as e:
    st.warning(f"Chart could not be rendered: {e}")

st.subheader("Source items and scores")
st.caption("Each row is one news article with VADER sentiment scoring.")

display_cols = [
    "timestamp_utc",
    "ticker",
    "provider",
    "source_type",
    "display_source",
    "text",
    "compound",
    "sentiment_label",
]

try:
    view = filtered[display_cols].copy()
    view["timestamp_utc"] = pd.to_datetime(view["timestamp_utc"], utc=True).dt.strftime("%Y-%m-%d %H:%M UTC")
    view = view.rename(
        columns={
            "timestamp_utc": "Time (UTC)",
            "ticker": "Ticker",
            "provider": "Provider",
            "source_type": "Source type",
            "display_source": "Source",
            "text": "Text",
            "compound": "Score",
            "sentiment_label": "Label",
        }
    )
    st.dataframe(view, use_container_width=True, hide_index=True, height=420)
except Exception as e:
    st.warning(f"Table could not be displayed: {e}")

with st.expander("Developer notes: plug in real data"):
    st.markdown(
        """
- **NewsAPI (example):** HTTP GET `https://newsapi.org/v2/everything?q={ticker}&from={date}&apiKey=KEY`  
  Map articles to rows: `source_type='news'`, `text=title + description`, `timestamp_utc=publishedAt`.
- **Marketaux (example):** HTTP GET `https://api.marketaux.com/v1/news/all?symbols={ticker}&api_token=KEY`  
  Map rows using `title/description/snippet`, `source`, and `published_at`.
- **Caching:** wrap fetches in `@st.cache_data(ttl=...)` to avoid hammering APIs.
- **Multiple tickers:** loop tickers or use a combined query; tag each row with `ticker`.
        """
    )
