"""
Stock Market Dashboard
----------------------
A Streamlit dashboard that pulls live data from Yahoo Finance via the yfinance library.

How to run:
    1. pip install -r requirements.txt
    2. streamlit run app.py
    3. The app will open in your browser at http://localhost:8501
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# ---------- Page config ----------
st.set_page_config(
    page_title="Stock Market Dashboard",
    page_icon="\U0001F4C8",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Sidebar controls ----------
st.sidebar.title("Dashboard Controls")

default_tickers = "AAPL, MSFT, GOOGL, NVDA, TSLA"
tickers_input = st.sidebar.text_area(
    "Tickers (comma-separated)",
    value=default_tickers,
    help="Enter one or more ticker symbols, e.g. AAPL, MSFT, SPY",
)
tickers = [t.strip().upper() for t in tickers_input.split(",") if t.strip()]

period = st.sidebar.selectbox(
    "Time period",
    options=["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"],
    index=5,
)

interval = st.sidebar.selectbox(
    "Interval",
    options=["1m", "5m", "15m", "30m", "60m", "1d", "1wk", "1mo"],
    index=5,
    help="Intraday intervals only work for short periods (e.g., 1m needs 1d-7d)",
)

chart_type = st.sidebar.radio("Chart type", options=["Candlestick", "Line"], index=0)

show_volume = st.sidebar.checkbox("Show volume", value=True)
show_ma = st.sidebar.checkbox("Show moving averages", value=True)
ma_windows = [20, 50, 200] if show_ma else []

st.sidebar.markdown("---")
st.sidebar.caption("Data source: Yahoo Finance (yfinance)")

# ---------- Data fetching ----------
@st.cache_data(ttl=300)  # cache for 5 minutes
def fetch_history(ticker: str, period: str, interval: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).history(period=period, interval=interval)
        return df
    except Exception as e:
        st.error(f"Error fetching {ticker}: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=600)
def fetch_info(ticker: str) -> dict:
    try:
        return yf.Ticker(ticker).info or {}
    except Exception:
        return {}


@st.cache_data(ttl=900)
def fetch_news(ticker: str) -> list:
    try:
        return yf.Ticker(ticker).news or []
    except Exception:
        return []


# ---------- Helpers ----------
def format_number(n):
    if n is None or pd.isna(n):
        return "N/A"
    try:
        n = float(n)
    except Exception:
        return str(n)
    for unit, divisor in [("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)]:
        if abs(n) >= divisor:
            return f"{n/divisor:.2f}{unit}"
    return f"{n:.2f}"


def pct_change(df: pd.DataFrame) -> float:
    if df.empty or len(df) < 2:
        return 0.0
    first = df["Close"].iloc[0]
    last = df["Close"].iloc[-1]
    return (last - first) / first * 100


# ---------- Header ----------
st.title("\U0001F4C8 Stock Market Dashboard")
st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if not tickers:
    st.warning("Add at least one ticker in the sidebar to get started.")
    st.stop()

# ---------- Summary metrics row ----------
st.subheader("Snapshot")
metric_cols = st.columns(len(tickers))
ticker_data = {}

for i, ticker in enumerate(tickers):
    df = fetch_history(ticker, period, interval)
    info = fetch_info(ticker)
    ticker_data[ticker] = {"history": df, "info": info}

    with metric_cols[i]:
        if df.empty:
            st.metric(ticker, "No data")
            continue
        last_price = df["Close"].iloc[-1]
        change = pct_change(df)
        st.metric(
            label=f"{ticker}",
            value=f"${last_price:,.2f}",
            delta=f"{change:+.2f}% ({period})",
        )

st.markdown("---")

# ---------- Per-ticker tabs ----------
tabs = st.tabs(tickers)

for tab, ticker in zip(tabs, tickers):
    with tab:
        df = ticker_data[ticker]["history"]
        info = ticker_data[ticker]["info"]

        if df.empty:
            st.warning(f"No data available for {ticker}.")
            continue

        # Company header
        long_name = info.get("longName") or info.get("shortName") or ticker
        sector = info.get("sector", "")
        industry = info.get("industry", "")
        website = info.get("website", "")

        st.markdown(f"### {long_name} ({ticker})")
        meta_bits = [b for b in [sector, industry] if b]
        if meta_bits:
            st.caption(" • ".join(meta_bits))
        if website:
            st.caption(f"[{website}]({website})")

        # Key stats grid
        stat_cols = st.columns(4)
        stats = [
            ("Market Cap", format_number(info.get("marketCap"))),
            ("P/E (TTM)", f"{info.get('trailingPE', 'N/A'):.2f}" if isinstance(info.get("trailingPE"), (int, float)) else "N/A"),
            ("EPS (TTM)", f"{info.get('trailingEps', 'N/A'):.2f}" if isinstance(info.get("trailingEps"), (int, float)) else "N/A"),
            ("Dividend Yield", f"{info.get('dividendYield', 0)*100:.2f}%" if info.get("dividendYield") else "N/A"),
            ("52W High", f"${info.get('fiftyTwoWeekHigh', 'N/A'):,.2f}" if isinstance(info.get("fiftyTwoWeekHigh"), (int, float)) else "N/A"),
            ("52W Low", f"${info.get('fiftyTwoWeekLow', 'N/A'):,.2f}" if isinstance(info.get("fiftyTwoWeekLow"), (int, float)) else "N/A"),
            ("Beta", f"{info.get('beta', 'N/A'):.2f}" if isinstance(info.get("beta"), (int, float)) else "N/A"),
            ("Avg Volume", format_number(info.get("averageVolume"))),
        ]
        for idx, (label, value) in enumerate(stats):
            with stat_cols[idx % 4]:
                st.metric(label, value)

        # Chart
        rows = 2 if show_volume else 1
        fig = make_subplots(
            rows=rows,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.75, 0.25] if show_volume else [1.0],
        )

        if chart_type == "Candlestick":
            fig.add_trace(
                go.Candlestick(
                    x=df.index,
                    open=df["Open"],
                    high=df["High"],
                    low=df["Low"],
                    close=df["Close"],
                    name="Price",
                ),
                row=1,
                col=1,
            )
        else:
            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df["Close"],
                    mode="lines",
                    name="Close",
                    line=dict(width=2),
                ),
                row=1,
                col=1,
            )

        # Moving averages
        for window in ma_windows:
            if len(df) >= window:
                ma = df["Close"].rolling(window=window).mean()
                fig.add_trace(
                    go.Scatter(
                        x=df.index,
                        y=ma,
                        mode="lines",
                        name=f"MA{window}",
                        line=dict(width=1, dash="dot"),
                    ),
                    row=1,
                    col=1,
                )

        # Volume
        if show_volume:
            colors = [
                "rgba(0,200,0,0.5)" if c >= o else "rgba(220,0,0,0.5)"
                for o, c in zip(df["Open"], df["Close"])
            ]
            fig.add_trace(
                go.Bar(x=df.index, y=df["Volume"], name="Volume", marker_color=colors),
                row=2,
                col=1,
            )

        fig.update_layout(
            height=600,
            margin=dict(l=10, r=10, t=30, b=10),
            xaxis_rangeslider_visible=False,
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            template="plotly_white",
        )
        fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
        if show_volume:
            fig.update_yaxes(title_text="Volume", row=2, col=1)

        st.plotly_chart(fig, use_container_width=True)

        # News
        with st.expander("Recent news", expanded=False):
            news_items = fetch_news(ticker)
            if not news_items:
                st.caption("No recent news found.")
            else:
                for item in news_items[:8]:
                    # yfinance news shape can vary; handle both old and new schemas
                    content = item.get("content", item)
                    title = content.get("title") or item.get("title", "Untitled")
                    publisher = (
                        content.get("provider", {}).get("displayName")
                        if isinstance(content.get("provider"), dict)
                        else item.get("publisher", "")
                    )
                    link = (
                        content.get("canonicalUrl", {}).get("url")
                        if isinstance(content.get("canonicalUrl"), dict)
                        else item.get("link", "")
                    )
                    pub_date = content.get("pubDate") or ""
                    if link:
                        st.markdown(f"**[{title}]({link})**")
                    else:
                        st.markdown(f"**{title}**")
                    meta = " • ".join([x for x in [publisher, pub_date[:10]] if x])
                    if meta:
                        st.caption(meta)

        # Raw data
        with st.expander("Raw data", expanded=False):
            st.dataframe(df.tail(50), use_container_width=True)
            csv = df.to_csv().encode("utf-8")
            st.download_button(
                "Download CSV",
                data=csv,
                file_name=f"{ticker}_{period}_{interval}.csv",
                mime="text/csv",
            )

# ---------- Comparison chart ----------
if len(tickers) > 1:
    st.markdown("---")
    st.subheader("Performance Comparison (normalized to 100)")
    comp_fig = go.Figure()
    for ticker in tickers:
        df = ticker_data[ticker]["history"]
        if df.empty:
            continue
        normalized = df["Close"] / df["Close"].iloc[0] * 100
        comp_fig.add_trace(
            go.Scatter(x=df.index, y=normalized, mode="lines", name=ticker)
        )
    comp_fig.update_layout(
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        template="plotly_white",
        yaxis_title="Indexed price (start = 100)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(comp_fig, use_container_width=True)
