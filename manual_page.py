import json
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backtester.manual import Account, INDICES, IST, START, fetch_session, restore, stock
from derivatives_page import daily_metric, derivatives

POPULAR = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ITC.NS", "SBIN.NS"]


def clock():
    return datetime.now(IST)


def money(paise):
    return f"₹{paise / 100:,.2f}"


@st.cache_data(ttl=25, max_entries=300, show_spinner=False)
def latest(name):
    return fetch_session(name)


def price_chart(quote, bars):
    title, options = st.columns([2, 1])
    index = INDICES.get(quote.ticker)
    prefix = "" if index else "₹"
    level = f"{quote.price / 100:,.2f} pts" if index else money(quote.price)
    title.subheader(f"{index or quote.ticker} · {level}")
    title.caption(f"{quote.stamp:%d %b %Y} · 1 minute · IST · Last bar {quote.stamp:%H:%M}")
    mode = options.radio("Price chart", ["Candles", "Line"], horizontal=True,
                         label_visibility="collapsed")
    times = bars.index.strftime("%H:%M").tolist()
    fig = go.Figure()
    if mode == "Candles":
        fig.add_candlestick(x=times, open=bars.Open, high=bars.High, low=bars.Low,
                            close=bars.Close, increasing_line_color="#12a98a",
                            decreasing_line_color="#ef6359", name=quote.ticker)
    else:
        fig.add_scatter(x=times, y=bars.Close, mode="lines" if len(times)>1 else "markers",
                        line=dict(color="#12a98a", width=2),
                        hovertemplate="%{x} IST · " + prefix + "%{y:,.2f}<extra></extra>")
    fig.update_xaxes(type="category", rangeslider_visible=False,
                     tickvals=times[::max(1, (len(times)+6)//7)])
    fig.update_yaxes(tickprefix=prefix, tickformat=",.2f", side="right")
    fig.update_layout(height=355, margin=dict(l=8,r=8,t=8,b=8), hovermode="x",
                      uirevision=f"{quote.ticker}-{quote.stamp.date()}-{mode}")
    st.plotly_chart(fig, width="stretch", key="manual_price")


def submit(quote, side, qty):
    try:
        account = st.session_state.index_account if quote.ticker in INDICES else st.session_state.account
        account.trade(quote, side, qty, clock())
        label = INDICES.get(quote.ticker, quote.ticker)
        st.session_state.notice = (True, f"Paper {side} · {qty} × {label} at {money(quote.price)}")
    except ValueError as exc:
        st.session_state.notice = (False, str(exc))


def manual():
    st.title("Manual Trading")
    st.caption("Virtual orders only · Yahoo stock and index prices may be delayed.")
    if "account" not in st.session_state:
        st.session_state.account = Account()
    desk()


def backup(account):
    key = "index_account" if account.index_practice else "account"
    filename = "quant-lab-indices.json" if account.index_practice else "quant-lab.json"
    with st.expander("Save or restore portfolio · Download before reloading or closing this tab"):
        if account.history:
            st.download_button("Save portfolio", json.dumps(account.history), filename,
                               "application/json", on_click="ignore")
        else:
            upload = st.file_uploader("Restore your saved trades", type="json", max_upload_size=2, key=f"restore_{key}")
            if upload and st.button("Restore portfolio"):
                st.session_state[key] = restore(upload.getvalue(), index_practice=account.index_practice)
                st.rerun()


@st.fragment(run_every=30)
def desk():
    try:
        render_desk(st.session_state.account)
    except ValueError as exc:
        st.error(str(exc))
    except Exception:
        st.error("Could not display the trading desk. Check your connection and retry.")


def index_board(selected):
    st.caption("Index practice · ₹1,00,000 shared across the three indices. One simulated unit tracks "
               "the index at ₹1 per point. For calls, puts and futures, choose Futures & Options.")
    if "index_account" not in st.session_state:
        st.session_state.index_account = Account(index_practice=True)
    account = st.session_state.index_account
    backup(account)
    quotes = {}
    selected_bars = None
    selected_name = next(name for name, label in INDICES.items() if label == selected)
    for column, (ticker, label) in zip(st.columns(3), INDICES.items()):
        try:
            quote, bars = latest(ticker)
        except ValueError as exc:
            column.metric(label, "—")
            column.caption(str(exc))
            continue
        quotes[ticker] = quote
        column.metric(label, f"{quote.price / 100:,.2f}")
        column.caption(f"{quote.stamp:%d %b %Y · %H:%M} IST")
        if selected == label:
            selected_bars = bars
    portfolio(account, selected_name, quotes, selected_bars, clock().date())


def render_desk(account):
    market = st.radio("Market", ["Stocks", *INDICES.values(), "Futures & Options"], horizontal=True)
    if market == "Futures & Options":
        derivatives(clock())
        return
    if market != "Stocks":
        index_board(market)
        return
    backup(account)
    names = list(dict.fromkeys([*POPULAR, *account.holdings]))
    ticker = stock(st.selectbox("Search or enter an NSE symbol, e.g. WIPRO",
                                names, accept_new_options=True, key="manual_symbol"))
    quotes = {}
    selected_bars = None
    today = clock().date()
    sold = [r["ticker"] for r in account.history if r["time"][:10] == today.isoformat() and r["side"] == "SELL"]
    for name in dict.fromkeys([ticker, *account.holdings, *sold]):
        try:
            quotes[name], bars = latest(name)
            if name == ticker:
                selected_bars = bars
        except ValueError as exc:
            st.warning(str(exc))
    portfolio(account, ticker, quotes, selected_bars, today)


def portfolio(account, ticker, quotes, selected_bars, today):
    label = INDICES.get(ticker, ticker)
    units = "Units" if account.index_practice else "Shares"
    notice = st.session_state.pop("notice", None)
    if notice:
        (st.success if notice[0] else st.error)(notice[1])
    complete = account.holdings.keys() <= quotes.keys()
    equity = account.cash + sum(qty * quotes[name].price for name, (qty, _) in
                                account.holdings.items() if name in quotes)
    cash, value, daily, pnl, realized = st.columns(5)
    cash.metric("Available cash", money(account.cash))
    value.metric("Portfolio value", money(equity) if complete else "—")
    pnl.metric("Total P&L", money(equity - START) if complete else "—")
    realized.metric("Realized P&L", money(account.realized))
    change = account.daily(quotes, today)
    daily_metric(daily, change, equity if complete else None)
    if change is None:
        st.caption("Today's P&L requires current session prices and prior closes for overnight positions.")
    q = quotes.get(ticker)
    if q:
        price_chart(q, selected_bars)
        with st.container(border=True):
            left, right = st.columns(2)
            left.metric(f"{label} · per unit" if account.index_practice else label, money(q.price))
            left.caption(f"Bar starts {q.stamp:%d %b %Y · %H:%M} IST · Updates every 30s")
            held = account.holdings.get(ticker, (0, 0))[0]
            left.write(f"{held} {units.lower()} held")
            qty = right.number_input(units, 1, 10000000, 1, key=f"qty_{ticker}")
            gross = qty * q.price
            fee = (gross + 500) // 1000
            right.caption(f"Order {money(gross)} · Fee {money(fee)} (0.10%)")
            try:
                q.check(clock(), index_practice=account.index_practice)
                ready = True
            except ValueError as exc:
                st.info(str(exc))
                ready = False
            buy, sell = st.columns(2)
            buy.button(f"BUY · {money(gross + fee)}", type="primary", width="stretch",
                       disabled=not ready or gross + fee > account.cash,
                       on_click=submit, args=(q, "BUY", qty))
            sell.button(f"SELL · {money(gross - fee)}", width="stretch",
                        disabled=not ready or qty > held, on_click=submit, args=(q, "SELL", qty))
            if gross + fee > account.cash:
                st.caption("Reduce the quantity to buy within your available cash.")
    else:
        st.warning(f"No quote for {label}. Orders are paused until a price is available.")
        buy, sell = st.columns(2)
        buy.button("BUY", disabled=True, width="stretch")
        sell.button("SELL", disabled=True, width="stretch")
    st.subheader("Holdings")
    rows = []
    for name, (qty, basis) in account.holdings.items():
        mark = quotes.get(name)
        rows.append({"Instrument":INDICES.get(name, name), units:qty, "Avg incl. fees":money(basis / qty),
                     "Last":money(mark.price) if mark else "—",
                     "Open P&L":money(qty * mark.price - basis) if mark else "—",
                     "Bar (IST)":mark.stamp.strftime("%d %b %H:%M") if mark else "Unavailable"})
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        st.caption(f"No open positions. Buy {units.lower()} to start.")
    if account.history:
        st.subheader("Order history")
        history = pd.DataFrame(account.history[::-1])
        history["Price"] = history.pop("paise").map(money)
        history["Fee"] = history.pop("fee").map(money)
        st.dataframe(history, hide_index=True, width="stretch")
