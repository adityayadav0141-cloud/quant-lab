from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import paper_trader as bot


def test_one_fill_per_session_and_exit(path, tmp_path):
    db = tmp_path / "book.sqlite"
    bars = path(*range(1, 52), 1, 2)
    def run(n):
        return bot.update({"TCS.NS":bars.iloc[:n]}, "Donchian", 510, 0, 0, db)
    assert run(51) == 1
    assert run(51) == 0
    positions, trades = bot.snapshot(db)
    assert trades.side.tolist() == ["BUY"]
    assert positions.shares.tolist() == [10]
    assert run(52) == 1
    positions, trades = bot.snapshot(db)
    assert positions.target.tolist() == [0]
    assert positions.shares.tolist() == [10]
    assert run(53) == 1
    assert run(53) == run(51) == 0
    positions, trades = bot.snapshot(db)
    assert trades.side.tolist() == ["SELL", "BUY"]
    assert positions.cash.tolist() == [20]
    assert positions["P&L"].tolist() == [-490]


def test_book_protection(bars, tmp_path):
    db = tmp_path / "book.sqlite"
    with pytest.raises(ValueError, match="dates differ"):
        bot.update({"TCS.NS":bars, "INFY.NS":bars.iloc[:-1]}, db=db)
    assert bot.snapshot(db)[0].empty
    bot.update({"TCS.NS":bars, "INFY.NS":bars}, db=db)
    with pytest.raises(ValueError, match="settings"):
        bot.update({"TCS.NS":bars}, db=db)
    assert bot.snapshot(db)[0].initial.tolist() == [50000, 50000]


def test_paper_page(path, tmp_path, monkeypatch):
    db = tmp_path / "demo.sqlite"
    read = bot.snapshot
    monkeypatch.setattr(bot, "snapshot", lambda: read(db))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    app.radio[0].set_value("Paper Trading").run()
    assert app.info and not app.exception and not app.error
    bot.update({"INFY.NS":path(*range(1, 60))}, db=db)
    app.run()
    assert len(app.metric) == len(app.dataframe) == 2
    assert not app.exception and not app.error
