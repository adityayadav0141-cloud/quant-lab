from datetime import datetime

import streamlit as st

from backtester.derivatives import Book, Contract, FEE, INITIAL, Mark, SYMBOLS, paise, read_report


def rupees(value):
    return "—" if value is None else f"₹{value / 100:,.2f}"


def daily_metric(column, daily, equity):
    opening = equity - daily if daily is not None and equity is not None else None
    percent = f"{daily / opening:+.2%}" if opening and opening > 0 else None
    column.metric("Today's P&L", rupees(daily), delta=percent)


def backup_book(book):
    with st.expander("Save or restore F&O · Save before refreshing your browser"):
        if book.events:
            st.download_button("Save F&O", book.dump(), "quant-lab-fo.json", "application/json",
                               on_click="ignore")
        else:
            data = st.file_uploader("F&O save file", type="json", max_upload_size=2)
            if data and st.button("Restore F&O"):
                st.session_state.fo = Book.load(data.getvalue())
                st.rerun()


def manual_mark(book, now):
    st.caption("Copy the contract's traded price and lot size from your market data source. "
               "Manual quotes are unverified. Never enter the spot index level as an option premium.")
    existing = st.selectbox("Contract", [None, *book.marks], format_func=lambda c: str(c) if c else "New contract")
    if not existing:
        left, middle, right = st.columns(3)
        name = left.selectbox("Underlying", list(SYMBOLS), format_func=SYMBOLS.get)
        kind = middle.selectbox("Instrument", ["CE", "PE", "FUT"],
                                format_func={"CE":"Call (CE)", "PE":"Put (PE)", "FUT":"Future"}.get)
        expiry = right.date_input("Expiry", value=None)
        strike = left.number_input("Strike", min_value=0, value=0, disabled=kind == "FUT")
        lot = middle.number_input("Units per lot", min_value=1, value=None)
    with st.form("fo_price", clear_on_submit=True):
        left, right = st.columns(2)
        price = left.number_input("Contract price ₹", min_value=.01, value=None, step=.05)
        previous = right.number_input("Previous close ₹ (for overnight P&L)", min_value=0., value=None, step=.05)
        day = left.date_input("Quote date (IST)", now.date(), max_value=now.date())
        when = right.time_input("Quote time (IST)", value=None, step=60)
        if st.form_submit_button("Apply quote"):
            if not when or not price or (not existing and (not expiry or not lot)):
                raise ValueError("Enter all contract details, quote price and time.")
            c = existing or Contract(name, expiry, kind, 0 if kind == "FUT" else paise(strike), lot)
            stamp = datetime.combine(day, when)
            if stamp > now:
                raise ValueError("Future quotes cannot be used.")
            book.update(Mark(c, stamp, paise(price), paise(previous) if previous else None, "Manual"))
            st.session_state.fo_ticket = c


def import_marks(book, now):
    st.caption("Upload an unzipped NSE or BSE UDiFF equity derivatives bhavcopy. "
               "Prices are end-of-day closes. 15:30 IST denotes the session, not the actual last trade.")
    upload = st.file_uploader("F&O daily report", type="csv", max_upload_size=30)
    if upload is None:
        return
    marks = read_report(upload.getvalue())
    if next(iter(marks.values())).stamp > now:
        raise ValueError("Choose a completed session.")
    symbols = sorted({c.symbol for c in marks})
    name = st.selectbox("Index", symbols, format_func=SYMBOLS.get)
    contracts = [c for c in marks if c.symbol == name]
    expiry = st.selectbox("Expiry", sorted({c.expiry for c in contracts}))
    contracts = [c for c in contracts if c.expiry == expiry]
    kind = st.selectbox("Type", sorted({c.kind for c in contracts}))
    c = st.selectbox("Strike / contract", sorted(c for c in contracts if c.kind == kind), format_func=str)
    m = marks[c]
    st.write(f"{m.stamp:%d %b %Y} · Close {rupees(m.price)} · {c.lot} units per lot")
    if st.button("Load contract and refresh matching positions"):
        changes = [marks[k] for k in book.positions if k in marks and k != c]
        if any(mark.stamp > m.stamp for mark in book.marks.values()):
            raise ValueError("Choose a report at least as recent as your saved quotes.")
        book.update(m)
        for mark in changes:
            book.update(mark)
        st.session_state.fo_ticket = c


def place(mark, lots):
    try:
        st.session_state.fo.trade(mark, lots)
        st.session_state.fo_message = ("success", f"Paper fill · {lots:+} lots · {mark.contract} · {rupees(mark.price)}")
    except ValueError as exc:
        st.session_state.fo_message = ("error", str(exc))


def derivatives(clock):
    now = clock.replace(tzinfo=None)
    st.subheader("Index futures & options")
    st.info("Snapshot practice · No automatic F&O feed. Trades use the last price you load, "
            "even for historical sessions. Load a new quote to update P&L.")
    st.caption("Separate ₹10,00,000 virtual account · ₹20 per order · Simplified reserves · "
               "Close positions by expiry. No automatic settlement.")
    if "fo" not in st.session_state:
        st.session_state.fo = Book()
    book = st.session_state.fo
    backup_book(book)
    top = st.container()
    source = st.radio("Price source", ["Enter quote", "Exchange CSV"], horizontal=True)
    try:
        if source == "Enter quote":
            manual_mark(book, now)
        else:
            import_marks(book, now)
    except ValueError as exc:
        st.error(str(exc))
    equity = INITIAL + book.pnl()
    daily = book.pnl(now.date())
    with top:
        a, b, c, d = st.columns(4)
        daily_metric(a, daily, equity)
        b.metric("Total P&L", rupees(book.pnl()))
        c.metric("Equity", rupees(equity))
        d.metric("Free funds", rupees(equity - book.reserve()))
        if daily is None:
            st.caption("Daily P&L needs today's marks and previous closes for overnight positions.")
        if book.orders and book.orders[-1][0].stamp.date() < now.date():
            day = book.orders[-1][0].stamp.date()
            if all(book.marks[k].stamp.date() == day for k in book.positions):
                st.caption(f"Last order session · {day} · P&L {rupees(book.pnl(day))}")
    if not book.marks:
        st.caption("Apply a contract quote or load a CSV price to enable BUY and SELL.")
        buy, sell = st.columns(2)
        buy.button("BUY", type="primary", width="stretch", disabled=True)
        sell.button("SELL", width="stretch", disabled=True)
        return
    notice = st.session_state.pop("fo_message", None)
    if notice:
        getattr(st, notice[0])(notice[1])
    with st.container(border=True):
        contract = st.selectbox("Paper order", list(book.marks), format_func=str, key="fo_ticket")
        mark = book.marks[contract]
        st.write(f"**{rupees(mark.price)}** · {mark.source} · {mark.stamp:%d %b %Y %H:%M} IST "
                 f"· {contract.lot} units/lot · Position {book.positions.get(contract, 0):+} lots")
        lots = st.number_input("Lots", 1, 1000, 1)
        st.caption(f"{lots * contract.lot} units · Contract value {rupees(lots * contract.lot * mark.price)} "
                   f"· Order fee {rupees(FEE)} · Selling from flat opens a short.")
        buy, sell = st.columns(2)
        buy.button("BUY", type="primary", on_click=place, args=(mark, lots), width="stretch")
        sell.button("SELL", on_click=place, args=(mark, -lots), width="stretch")
    if book.positions:
        st.subheader("Open contracts")
        st.dataframe([{"Contract":str(k), "Lots":n, "Units":n*k.lot, "Last":rupees(book.marks[k].price),
                       "Net P&L incl. closed trades":rupees(book.pnl(contract=k)),
                       "Quote (IST)":str(book.marks[k].stamp), "Reserved":rupees(book.reserve({k:n}))}
                      for k,n in book.positions.items()], hide_index=True)
    if book.orders:
        st.subheader("F&O history")
        st.dataframe([{"Quote (IST)":str(m.stamp), "Contract":str(m.contract),
                       "Side":"BUY" if n > 0 else "SELL", "Lots":abs(n), "Price":rupees(m.price),
                       "Source":m.source} for m,n in reversed(book.orders)], hide_index=True)
