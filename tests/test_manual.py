import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import manual_page
from backtester.manual import Account, IST, Quote, START, restore, stock

NOW = datetime(2026, 12, 18, 11, 0, tzinfo=IST)


def test_account_and_restore(bars):
    account = Account()
    price = round(bars.Close.iloc[-1] * 100)
    quote = Quote(stock("tcs"), price, NOW)
    account.trade(quote, "BUY", 4, NOW)
    account.trade(Quote("TCS.NS", price + 200, NOW), "SELL", 2, NOW)
    assert account.holdings["TCS.NS"][0] == 2
    assert restore(json.dumps(account.history)) == account
    account.trade(quote, "SELL", 2, NOW)
    assert not account.holdings
    assert account.cash == START + account.realized
    assert account.realized == 400 - sum(r["fee"] for r in account.history)
    with pytest.raises(ValueError):
        restore('[{"cash": 90000000}]')


def test_invalid_orders(bars):
    q = Quote("TCS.NS", round(bars.Close.iloc[0] * 100), NOW)
    book = Account()
    for side, qty, minutes in [("BUY",0,0), ("BUY",1.5,0), ("SELL",1,0),
                               ("BUY",START,0), ("BUY",1,21), ("BUY",1,-1)]:
        with pytest.raises(ValueError):
            book.trade(q, side, qty, NOW + timedelta(minutes=minutes))
    for stamp in [NOW.replace(hour=16), NOW + timedelta(days=1)]:
        with pytest.raises(ValueError):
            book.trade(Quote(q.ticker, q.price, stamp), "BUY", 1, stamp)
    assert book == Account()


def test_manual_ui(monkeypatch, bars):
    price = round(bars.Close.iloc[-1]*100)
    bars.index = [NOW - timedelta(minutes=i) for i in reversed(range(len(bars)))]
    monkeypatch.setattr(manual_page, "latest", lambda name: (Quote(name, price, NOW), bars))
    monkeypatch.setattr(manual_page, "clock", lambda: NOW)
    def open_desk():
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        app.radio[0].set_value("Manual Trading").run()
        assert not app.error and not app.exception
        return app
    app = open_desk()
    assert len(app.get("plotly_chart")) == 1
    next(r for r in app.radio if r.label == "Price chart").set_value("Line").run()
    assert len(app.get("plotly_chart")) == 1 and not app.error
    app.number_input[0].set_value(3).run()
    app.button[0].click().run()
    assert app.session_state.account.holdings["RELIANCE.NS"][0] == 3
    assert not open_desk().session_state.account.history
    app.button[1].click().run()
    assert not app.error and not app.exception
    assert not app.session_state.account.holdings
    assert len(app.session_state.account.history) == 2
