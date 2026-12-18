from datetime import date, timedelta
from zlib import crc32

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backtester.data import load, symbol, synthetic
from backtester.engine import backtest, benchmark, drawdown, metrics
from backtester.strategies import STRATEGIES
from paper_trader import snapshot
from manual_page import manual

st.set_page_config(page_title="Quant Lab", layout="wide")
st.sidebar.title("Quant Lab")
st.sidebar.caption("NSE  /  VIRTUAL PORTFOLIOS")
PERCENT = {"Total return", "CAGR", "Annual volatility", "Max drawdown", "Win rate"}


def table(rows):
    def display(key, value):
        if pd.isna(value):
            return "—"
        if key == "Trades":
            return str(int(value))
        return f"{value:.2%}" if key in PERCENT else f"{value:.2f}"

    st.table(pd.DataFrame({name: {k: display(k, v) for k, v in stats.items()}
                           for name, stats in rows.items()}))


def chart(lines, area=False):
    fig = go.Figure()
    for (label, series), color in zip(lines.items(), ["#e06c50" if area else "#009688", "#7386b8"]):
        fig.add_scatter(x=series.index, y=series, name=label, mode="lines",
                        line=dict(color=color, width=2), fill="tozeroy" if area else None)
    fig.update_layout(height=205 if area else 350, hovermode="x unified",
                      margin=dict(t=0,b=0,l=0,r=0), legend=dict(orientation="h", y=1.12),
                      yaxis_tickformat=".1%" if area else ",.0f")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar":False})


def research():
    with st.sidebar:
        offline = st.toggle("Synthetic data", value=True)
        with st.form("settings"):
            ticker = st.text_input("Ticker", "RELIANCE.NS")
            today = date.today()
            start = st.date_input("Start", today - timedelta(days=730), max_value=today)
            end = st.date_input("End", today, max_value=today)
            choice = st.selectbox("Strategy", list(STRATEGIES))
            number = st.number_input
            with st.expander("Strategy parameters"):
                params = {
                    "SMA": (number("Fast", 1, value=20), number("Slow", 2, value=50)),
                    "RSI": (number("Period", 1, value=14), number("Oversold", 0, 100, 30),
                            number("Overbought", 0, 100, 70)),
                    "Donchian": (number("Lookback", 1, value=20),),
                }
            capital = number("Capital (₹)", 1, value=100000)
            fee = number("Fee per side (%)", 0., 99., .1, .01) / 100
            slip = number("Slippage per side (%)", 0., 99., .05, .01) / 100
            rf = number("Annual risk-free rate (%)", 0., 100., 0.) / 100
            refresh = st.checkbox("Refresh Yahoo cache")
            st.form_submit_button("Run backtest", type="primary")
    ticker = symbol(ticker)
    if ticker == "^NSEI":
        raise ValueError("Choose a stock ending in .NS. ^NSEI is the benchmark.")
    st.title(f"{ticker} · {choice}")
    if offline:
        st.info("Synthetic simulation · Both series are random walks. Turn off Synthetic data for Yahoo prices.")
        bars = synthetic(start, end, crc32(ticker.encode()))
        index = synthetic(start, end, 7)
    else:
        bars = load(ticker, start, end, refresh)
        index = load("^NSEI", start, end, refresh)
    bars, index = bars.align(index, join="inner", axis=0)
    base = benchmark(index.Close, capital)
    results = {}
    for name, strategy in STRATEGIES.items():
        try:
            results[name] = backtest(bars, strategy(bars, *params[name]), capital, fee, slip)
        except ValueError as exc:
            if name == choice:
                raise
            st.warning(f"{name} excluded from comparison. {exc}")
    equity, trades = results[choice]
    stats = {name: metrics(*pair, rf) for name, pair in results.items()}
    st.caption(f"{len(bars)} sessions  ·  {bars.index[0]:%d %b %Y} – {bars.index[-1]:%d %b %Y}  ·  INR")
    left, right = st.columns([2,1])
    with left:
        st.subheader("Portfolio value")
        chart({choice:equity, "^NSEI":base})
    with right:
        st.subheader("Performance")
        table({choice:stats[choice], "^NSEI":metrics(base, trades.iloc[:0], rf)})
    st.subheader("Drawdown")
    chart({choice:drawdown(equity)}, True)
    st.subheader("Strategy comparison")
    table(stats)
    st.subheader("Closed trades")
    if trades.empty:
        st.caption("No round trips in this period.")
    else:
        st.dataframe(trades, hide_index=True, width="stretch")


def paper():
    st.title("Paper Trading")
    st.caption("Virtual INR portfolio · Target 1 means long next open, 0 means cash.")
    positions, history = snapshot()
    if positions.empty:
        st.info("No portfolio yet. Run paper_trader.py after market close to begin.")
        return
    total, pnl = st.columns(2)
    total.metric("Portfolio value", f"₹{positions.equity.sum():,.2f}")
    pnl.metric("Virtual P&L", f"₹{positions['P&L'].sum():,.2f}")
    st.subheader("Positions")
    st.dataframe(positions.round(2), hide_index=True, width="stretch")
    st.subheader("Trade history")
    if history.empty:
        st.caption("No simulated fills yet.")
    else:
        st.dataframe(history.round(2), hide_index=True, width="stretch")


st.caption("Educational tool. Not financial advice. Past performance does not predict future results.")
try:
    page = st.sidebar.radio("Workspace", ["Backtest", "Manual Trading", "Paper Trading"])
    if page == "Backtest":
        research()
    elif page == "Manual Trading":
        manual()
    else:
        paper()
except ValueError as error:
    st.error(str(error))
except Exception:
    st.error("Unable to display results. Check the data, dates and parameters, then retry.")
