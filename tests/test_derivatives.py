from datetime import datetime, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import manual_page
from backtester.derivatives import Book, Contract, Mark, SYMBOLS, read_report
from backtester.manual import Account, IST, Quote

DAY = datetime(2026, 1, 6, 11)
NEXT = DAY + timedelta(days=1)


@pytest.mark.parametrize("symbol", SYMBOLS)
@pytest.mark.parametrize("kind,side", [("CE", 1), ("PE", -1), ("FUT", 1), ("FUT", -1)])
def test_roundtrip(bars, symbol, kind, side):
    book = Book()
    c = Contract(symbol, NEXT.date(), kind, 0 if kind=="FUT" else 2000000, 25)
    price = round(bars.Close.iloc[0] * 100)
    first = Mark(c, DAY, price, None, "Manual")
    book.update(first)
    book.trade(first, 2 * side)
    assert book.pnl() == -2000
    second = Mark(c, NEXT, price + 500, price + 100, "Manual")
    book.update(second)
    book.trade(second, -side)
    assert book.pnl(NEXT.date()) == 400 * 50 * side - 2000
    assert book.pnl() == 500 * 50 * side - 4000
    assert Book.load(book.dump()) == book
    with pytest.raises(ValueError):
        book.trade(first, 1)
    with pytest.raises(ValueError):
        book.trade(second, -side * 2)
    book.trade(second, -side)
    assert not book.positions
    assert book.pnl(NEXT.date()) == 400 * 50 * side - 4000


def test_csv_and_risk(bars):
    price = round(bars.Close.iloc[0], 2)
    csv = ("TradDt,FinInstrmTp,TckrSymb,XpryDt,StrkPric,OptnTp,ClsPric,PrvsClsgPric,NewBrdLotQty,TtlTradgVol\n"
           f"2026-01-06,IDO,NIFTY,2026-01-20,22000,CE,{price},80,50,1\n"
           "2026-01-06,IDF,SENSEX,2026-01-29,,,82000,80000,20,200")
    opt, fut = read_report(csv.encode()).values()
    assert opt.contract.kind == "CE" and fut.contract.lot == 20
    book = Book()
    book.update(fut)
    with pytest.raises(ValueError):
        book.trade(fut, 4)
    assert not book.orders
    with pytest.raises(ValueError):
        read_report(b"bad")
    with pytest.raises(ValueError):
        Mark(opt.contract, NEXT + timedelta(days=30), 200, None, "Manual")


def test_daily_stock_sale(bars):
    account = Account()
    price = round(bars.Close.iloc[0] * 100)
    t = DAY.replace(tzinfo=IST)
    account.trade(Quote("TCS.NS", price, t), "BUY", 5, t)
    q = Quote("TCS.NS", price+300, t + timedelta(days=1), price+100)
    account.trade(q, "SELL", 5, q.stamp)
    assert account.daily({}, NEXT.date()) is None
    assert account.daily({"TCS.NS":q}, NEXT.date()) == 1000 - account.history[-1]["fee"]
    assert account.daily({}, NEXT.date()+timedelta(days=1)) == 0


def test_desk(monkeypatch, bars):
    monkeypatch.setattr(manual_page, "clock", lambda: NEXT.replace(tzinfo=IST))
    monkeypatch.setattr(manual_page, "latest", lambda name: (Quote(name, 10000, NEXT), bars))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    app.radio[0].set_value("Manual Trading").run()
    def get(widgets, label):
        return next(w for w in widgets if w.label == label)
    get(app.radio, "Market").set_value("Futures & Options").run()
    assert not app.error and not app.exception
    assert get(app.button, "BUY").disabled and get(app.button, "SELL").disabled
    get(app.date_input, "Expiry").set_value(NEXT.date())
    get(app.number_input, "Strike").set_value(25000)
    get(app.number_input, "Units per lot").set_value(50)
    get(app.number_input, "Contract price ₹").set_value(100.)
    app.time_input[0].set_value(DAY.time())
    get(app.button, "Apply quote").click().run()
    assert not app.error and not app.exception
    get(app.button, "BUY").click().run()
    assert app.session_state.fo.positions
    get(app.button, "SELL").click().run()
    assert not app.session_state.fo.positions
    assert get(app.metric, "Today's P&L").value == "₹-40.00"
