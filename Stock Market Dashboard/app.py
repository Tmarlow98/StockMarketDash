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
from datetime import datetime
from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors as rl_colors
from reportlab.lib.units import inch

# ---------- Page config ----------
st.set_page_config(
    page_title="Stock Market Dashboard",
    page_icon="\U0001F4C8",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Session state ----------
if "positions" not in st.session_state:
    st.session_state.positions = {}  # {ticker: {"shares": float, "avg_cost": float}}

# ---------- Sidebar navigation ----------
st.sidebar.title("Navigation")
page = st.sidebar.radio("", ["Market Dashboard", "Portfolio Tracker"], label_visibility="collapsed")
st.sidebar.markdown("---")

# ---------- Data fetching ----------
@st.cache_data(ttl=300)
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


def get_current_price(ticker: str):
    df = fetch_history(ticker, "5d", "1d")
    if df.empty:
        return None
    return float(df["Close"].iloc[-1])


# ---------- PDF generation ----------
def generate_pdf_report(positions_data: list, summary: dict) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    elements = []

    # Title
    title_style = ParagraphStyle("title", parent=styles["Title"], spaceAfter=4)
    elements.append(Paragraph("Portfolio Report", title_style))
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]))
    elements.append(Spacer(1, 0.15 * inch))
    elements.append(HRFlowable(width="100%", thickness=1, color=rl_colors.grey))
    elements.append(Spacer(1, 0.15 * inch))

    # Summary section
    elements.append(Paragraph("Portfolio Summary", styles["Heading2"]))
    elements.append(Spacer(1, 0.08 * inch))

    pnl_color = rl_colors.green if summary["total_pnl"] >= 0 else rl_colors.red
    ret_color = rl_colors.green if summary["total_return_pct"] >= 0 else rl_colors.red

    summary_data = [
        ["Total Market Value", f"${summary['total_value']:,.2f}"],
        ["Total Cost Basis",   f"${summary['total_cost']:,.2f}"],
        ["Unrealized P&L",     f"${summary['total_pnl']:+,.2f}"],
        ["Total Return",       f"{summary['total_return_pct']:+.2f}%"],
        ["Number of Positions", str(summary["num_positions"])],
    ]
    summary_table = Table(summary_data, colWidths=[2.5 * inch, 2 * inch])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (0, -1), rl_colors.HexColor("#f0f0f0")),
        ("FONTNAME",    (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 10),
        ("GRID",        (0, 0), (-1, -1), 0.5, rl_colors.grey),
        ("PADDING",     (0, 0), (-1, -1), 6),
        ("TEXTCOLOR",   (1, 2), (1, 2), pnl_color),
        ("TEXTCOLOR",   (1, 3), (1, 3), ret_color),
    ]))
    elements.append(summary_table)
    elements.append(Spacer(1, 0.2 * inch))

    # Holdings table
    elements.append(Paragraph("Holdings", styles["Heading2"]))
    elements.append(Spacer(1, 0.08 * inch))

    headers = ["Ticker", "Shares", "Avg Cost", "Current", "Mkt Value", "P&L", "Return %"]
    table_data = [headers]
    for pos in positions_data:
        table_data.append([
            pos["ticker"],
            f"{pos['shares']:,.4f}",
            f"${pos['avg_cost']:,.2f}",
            f"${pos['current_price']:,.2f}" if pos["current_price"] else "N/A",
            f"${pos['market_value']:,.2f}" if pos["market_value"] else "N/A",
            f"${pos['pnl']:+,.2f}" if pos["pnl"] is not None else "N/A",
            f"{pos['return_pct']:+.2f}%" if pos["return_pct"] is not None else "N/A",
        ])

    col_widths = [0.75 * inch, 0.8 * inch, 0.85 * inch, 0.85 * inch, 1.0 * inch, 1.0 * inch, 0.85 * inch]
    positions_table = Table(table_data, colWidths=col_widths)

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#2c3e50")),
        ("TEXTCOLOR",  (0, 0), (-1, 0), rl_colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 9),
        ("GRID",       (0, 0), (-1, -1), 0.5, rl_colors.grey),
        ("PADDING",    (0, 0), (-1, -1), 5),
        ("ALIGN",      (1, 0), (-1, -1), "RIGHT"),
    ]
    for i, pos in enumerate(positions_data, start=1):
        if pos["pnl"] is not None:
            c = rl_colors.green if pos["pnl"] >= 0 else rl_colors.red
            style_cmds.append(("TEXTCOLOR", (5, i), (6, i), c))
        if i % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, i), (-1, i), rl_colors.HexColor("#f9f9f9")))

    positions_table.setStyle(TableStyle(style_cmds))
    elements.append(positions_table)
    elements.append(Spacer(1, 0.2 * inch))

    # Footer
    elements.append(HRFlowable(width="100%", thickness=0.5, color=rl_colors.lightgrey))
    elements.append(Spacer(1, 0.1 * inch))
    elements.append(Paragraph(
        "Data sourced from Yahoo Finance. This report is for informational purposes only.",
        ParagraphStyle("footer", parent=styles["Normal"], fontSize=8, textColor=rl_colors.grey),
    ))

    doc.build(elements)
    return buffer.getvalue()


# ============================================================
# PAGE: MARKET DASHBOARD
# ============================================================
if page == "Market Dashboard":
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

    # Header
    st.title("\U0001F4C8 Stock Market Dashboard")
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if not tickers:
        st.warning("Add at least one ticker in the sidebar to get started.")
        st.stop()

    # Summary metrics row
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

    # Per-ticker tabs
    tabs = st.tabs(tickers)

    for tab, ticker in zip(tabs, tickers):
        with tab:
            df = ticker_data[ticker]["history"]
            info = ticker_data[ticker]["info"]

            if df.empty:
                st.warning(f"No data available for {ticker}.")
                continue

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
                    row=1, col=1,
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
                    row=1, col=1,
                )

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
                        row=1, col=1,
                    )

            if show_volume:
                vol_colors = [
                    "rgba(0,200,0,0.5)" if c >= o else "rgba(220,0,0,0.5)"
                    for o, c in zip(df["Open"], df["Close"])
                ]
                fig.add_trace(
                    go.Bar(x=df.index, y=df["Volume"], name="Volume", marker_color=vol_colors),
                    row=2, col=1,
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

            with st.expander("Recent news", expanded=False):
                news_items = fetch_news(ticker)
                if not news_items:
                    st.caption("No recent news found.")
                else:
                    for item in news_items[:8]:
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

            with st.expander("Raw data", expanded=False):
                st.dataframe(df.tail(50), use_container_width=True)
                csv = df.to_csv().encode("utf-8")
                st.download_button(
                    "Download CSV",
                    data=csv,
                    file_name=f"{ticker}_{period}_{interval}.csv",
                    mime="text/csv",
                )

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


# ============================================================
# PAGE: PORTFOLIO TRACKER
# ============================================================
elif page == "Portfolio Tracker":
    # Sidebar: add position form
    st.sidebar.title("Add Position")

    DEMO_POSITIONS = {
        "AAPL":  {"shares": 25.0,  "avg_cost": 145.00},
        "MSFT":  {"shares": 15.0,  "avg_cost": 310.00},
        "NVDA":  {"shares": 10.0,  "avg_cost": 480.00},
        "GOOGL": {"shares": 8.0,   "avg_cost": 135.00},
        "TSLA":  {"shares": 20.0,  "avg_cost": 220.00},
        "JPM":   {"shares": 12.0,  "avg_cost": 175.00},
        "SPY":   {"shares": 5.0,   "avg_cost": 430.00},
    }
    if st.sidebar.button("Load Demo Portfolio"):
        st.session_state.positions = DEMO_POSITIONS.copy()
        st.rerun()

    with st.sidebar.form("add_position_form", clear_on_submit=True):
        ticker_input = st.text_input("Ticker", placeholder="e.g. AAPL").strip().upper()
        shares_input = st.number_input("Shares", min_value=0.0001, step=0.01, format="%.4f")
        cost_input = st.number_input("Avg Cost per Share ($)", min_value=0.01, step=0.01, format="%.2f")
        submitted = st.form_submit_button("Add Position")
        if submitted and ticker_input:
            if ticker_input in st.session_state.positions:
                existing = st.session_state.positions[ticker_input]
                total_shares = existing["shares"] + shares_input
                total_cost = (existing["shares"] * existing["avg_cost"]) + (shares_input * cost_input)
                st.session_state.positions[ticker_input] = {
                    "shares": total_shares,
                    "avg_cost": total_cost / total_shares,
                }
            else:
                st.session_state.positions[ticker_input] = {
                    "shares": shares_input,
                    "avg_cost": cost_input,
                }
            st.rerun()

    if st.session_state.positions:
        st.sidebar.markdown("---")
        st.sidebar.markdown("**Current Positions**")
        for t in list(st.session_state.positions.keys()):
            pos = st.session_state.positions[t]
            col1, col2 = st.sidebar.columns([3, 1])
            col1.caption(f"{t}: {pos['shares']:.2f} @ ${pos['avg_cost']:.2f}")
            if col2.button("✕", key=f"remove_{t}"):
                del st.session_state.positions[t]
                st.rerun()

    st.sidebar.markdown("---")
    st.sidebar.caption("Data source: Yahoo Finance (yfinance)")

    # Main content
    st.title("\U0001F4CA Portfolio Tracker")
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    if not st.session_state.positions:
        st.info("Add positions using the sidebar to get started.")
        st.stop()

    # Build positions data
    positions_data = []
    for ticker, pos in st.session_state.positions.items():
        current_price = get_current_price(ticker)
        shares = pos["shares"]
        avg_cost = pos["avg_cost"]
        cost_basis = shares * avg_cost
        info = fetch_info(ticker)

        if current_price is not None:
            market_value = shares * current_price
            pnl = market_value - cost_basis
            return_pct = (pnl / cost_basis) * 100
        else:
            market_value = pnl = return_pct = None

        positions_data.append({
            "ticker": ticker,
            "name": info.get("shortName") or ticker,
            "sector": info.get("sector") or "Unknown",
            "shares": shares,
            "avg_cost": avg_cost,
            "cost_basis": cost_basis,
            "current_price": current_price,
            "market_value": market_value,
            "pnl": pnl,
            "return_pct": return_pct,
        })

    valid = [p for p in positions_data if p["current_price"] is not None]
    total_value = sum(p["market_value"] for p in valid)
    total_cost_valid = sum(p["cost_basis"] for p in valid)
    total_pnl = total_value - total_cost_valid
    total_return_pct = (total_pnl / total_cost_valid * 100) if total_cost_valid else 0.0

    summary = {
        "total_value": total_value,
        "total_cost": sum(p["cost_basis"] for p in positions_data),
        "total_pnl": total_pnl,
        "total_return_pct": total_return_pct,
        "num_positions": len(positions_data),
    }

    # Summary metrics
    st.subheader("Summary")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Portfolio Value",  f"${total_value:,.2f}")
    m2.metric("Total Cost Basis", f"${summary['total_cost']:,.2f}")
    m3.metric("Unrealized P&L",   f"${total_pnl:+,.2f}", delta=f"{total_return_pct:+.2f}%")
    m4.metric("Positions", str(len(positions_data)))

    st.markdown("---")

    # Allocation charts
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("Allocation by Value")
        if valid:
            pie_fig = go.Figure(go.Pie(
                labels=[p["ticker"] for p in valid],
                values=[p["market_value"] for p in valid],
                hole=0.4,
                textinfo="label+percent",
            ))
            pie_fig.update_layout(height=350, margin=dict(l=10, r=10, t=30, b=10), showlegend=False)
            st.plotly_chart(pie_fig, use_container_width=True)

    with chart_col2:
        st.subheader("Sector Allocation")
        if valid:
            sector_df = (
                pd.DataFrame(valid)
                .groupby("sector")["market_value"]
                .sum()
                .reset_index()
            )
            sector_fig = go.Figure(go.Pie(
                labels=sector_df["sector"],
                values=sector_df["market_value"],
                hole=0.4,
                textinfo="label+percent",
            ))
            sector_fig.update_layout(height=350, margin=dict(l=10, r=10, t=30, b=10), showlegend=False)
            st.plotly_chart(sector_fig, use_container_width=True)

    st.markdown("---")

    # Holdings table
    st.subheader("Holdings")
    holdings_rows = []
    for p in positions_data:
        port_pct = (p["market_value"] / total_value * 100) if p["market_value"] and total_value else None
        holdings_rows.append({
            "Ticker":         p["ticker"],
            "Company":        p["name"],
            "Shares":         f"{p['shares']:,.4f}",
            "Avg Cost":       f"${p['avg_cost']:,.2f}",
            "Current Price":  f"${p['current_price']:,.2f}" if p["current_price"] else "N/A",
            "Market Value":   f"${p['market_value']:,.2f}" if p["market_value"] else "N/A",
            "Unrealized P&L": f"${p['pnl']:+,.2f}" if p["pnl"] is not None else "N/A",
            "Return %":       f"{p['return_pct']:+.2f}%" if p["return_pct"] is not None else "N/A",
            "% of Portfolio": f"{port_pct:.1f}%" if port_pct is not None else "N/A",
        })
    st.dataframe(pd.DataFrame(holdings_rows), use_container_width=True, hide_index=True)

    st.markdown("---")

    # Performance vs SPY
    st.subheader("1Y Performance vs. S&P 500")
    if valid:
        perf_fig = go.Figure()
        for p in valid:
            hist = fetch_history(p["ticker"], "1y", "1d")
            if not hist.empty:
                normalized = hist["Close"] / hist["Close"].iloc[0] * 100
                perf_fig.add_trace(go.Scatter(x=hist.index, y=normalized, mode="lines", name=p["ticker"]))

        spy = fetch_history("SPY", "1y", "1d")
        if not spy.empty:
            norm_spy = spy["Close"] / spy["Close"].iloc[0] * 100
            perf_fig.add_trace(go.Scatter(
                x=spy.index, y=norm_spy, mode="lines", name="SPY (Benchmark)",
                line=dict(width=2, dash="dash", color="rgba(0,0,0,0.35)"),
            ))

        perf_fig.update_layout(
            height=400,
            margin=dict(l=10, r=10, t=30, b=10),
            template="plotly_white",
            yaxis_title="Indexed price (start = 100)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(perf_fig, use_container_width=True)

    st.markdown("---")

    # PDF export
    st.subheader("Export Report")
    if st.button("Generate PDF Report"):
        with st.spinner("Generating report..."):
            pdf_bytes = generate_pdf_report(positions_data, summary)
        st.download_button(
            label="Download PDF",
            data=pdf_bytes,
            file_name=f"portfolio_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf",
        )
