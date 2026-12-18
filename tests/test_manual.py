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


def test_index_views(monkeypatch, bars):
    levels = {"^NSEI": 2570012, "^NSEBANK": 5200034, "^BSESN": 8200056}
    def feed(name):
        return Quote(name, levels.get(name, 10000), NOW), bars

    monkeypatch.setattr(manual_page, "latest", feed)
    monkeypatch.setattr(manual_page, "clock", lambda: NOW)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    app.radio[0].set_value("Manual Trading").run()
    for label, ticker in zip(["NIFTY 50", "BANK NIFTY", "SENSEX"], levels):
        next(r for r in app.radio if r.label == "Market").set_value(label).run()
        assert not app.error and not app.exception
        assert [m.value for m in app.metric][:3] == ["25,700.12", "52,000.34", "82,000.56"]
        assert app.subheader[0].value == f"{label} · {levels[ticker] / 100:,.2f} pts"
        assert len(app.get("plotly_chart")) == 1
        with pytest.raises(ValueError, match="matching"):
            Account().trade(feed(ticker)[0], "BUY", 1, NOW)
        assert not app.button[0].disabled and app.button[1].disabled
        app.button[0].click().run()
        assert app.session_state.index_account.holdings[ticker][0] == 1
        assert not app.button[1].disabled
        app.button[1].click().run()
        assert not app.session_state.index_account.holdings
        assert app.session_state.account.cash == START
    book = app.session_state.index_account
    assert len(book.history) == 6 and book.cash < START
    assert restore(json.dumps(book.history), index_practice=True) == book
    with pytest.raises(ValueError):
        restore(json.dumps(book.history))

    def partial(name):
        if name == "^BSESN":
            raise ValueError("Unavailable")
        return feed(name)

    monkeypatch.setattr(manual_page, "latest", partial)
    app.run()
    assert app.warning and not app.get("plotly_chart")
    assert all(button.disabled for button in app.button)
    assert app.metric[0].value == "25,700.12"
