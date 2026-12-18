import numpy as np
import pandas as pd
import pytest

from backtester import data
from backtester.engine import backtest, benchmark, drawdown, metrics
from backtester.strategies import donchian, rsi, sma


def test_sma(path):
    assert sma(path(1, 2, 3, 1, 1), 2, 3).tolist() == [0, 0, 1, 0, 0]


def test_rsi(path):
    assert rsi(path(3, 2, 1, 2, 3), 2).tolist() == [0, 0, 1, 1, 0]
    assert not rsi(path(2, 2, 2, 2), 2).any()


def test_donchian(path):
    assert donchian(path(2, 3, 4, 4, 3), 2).tolist() == [0, 0, 1, 1, 0]


@pytest.mark.parametrize("strategy,args", [(sma,(3,3)), (rsi,(2,80,40)), (donchian,(0,))])
def test_validation(strategy, args, bars):
    for frame, params in [(bars,args), (bars.iloc[:2],()), (bars.iloc[:0],()),
                          (bars.assign(Close=np.nan),())]:
        with pytest.raises(ValueError):
            strategy(frame, *params)


def test_next_open_and_future_independence(path):
    bars = path(10, 20, 40, 50)
    bars.iloc[2] = [30, 40, 30, 40]
    signals = sma(bars, 1, 2)
    equity, _ = backtest(bars, signals, 100, 0, 0)
    assert equity.tolist() == [100, 100, 130, 160]
    bars.iloc[-1] = 1
    changed, _ = backtest(bars, sma(bars, 1, 2), 100, 0, 0)
    pd.testing.assert_series_equal(equity.iloc[:-1], changed.iloc[:-1])


def test_round_trip(path):
    bars = path(9, 10, 20)
    equity, trades = backtest(bars, pd.Series([1,0,0], index=bars.index), 100, .01, .1)
    # Buy 9 at 11 + 0.11, sell at 18 - 0.18.
    assert equity.tolist() == pytest.approx([100,90.01,160.39])
    trade = trades.iloc[0]
    assert [trade.Entry, trade.Exit] == list(bars.index[1:])
    assert trade.iloc[2:].tolist() == pytest.approx([11,18,9,60.39,1])


def test_metrics(path):
    equity = path(100, 110, 99).Close
    trades = pd.DataFrame({"P&L":[10., -5., 0.]})
    # +10% and -10% have mean zero and sample variance .02.
    result = metrics(equity, trades, .05)
    vol = (.02 * 252)**.5
    assert result == pytest.approx({"Total return":-.01, "CAGR":.99**126-1,
        "Annual volatility":vol, "Sharpe":-.05/vol, "Max drawdown":-.1,
        "Win rate":1/3, "Profit factor":2, "Trades":3})
    assert drawdown(equity).tolist() == pytest.approx([0, 0, -.1])
    assert benchmark(equity, 200).tolist() == pytest.approx([200,220,198])


def test_flat_and_invalid(bars):
    signal = sma(bars)
    eq, trades = backtest(bars, signal*0)
    stats = metrics(eq, trades)
    assert stats["Trades"] == stats["Annual volatility"] == 0
    assert all(np.isnan(stats[key]) for key in ("Sharpe","Win rate","Profit factor"))
    for args in [(-1,), (100,-.1), (100,0,1)]:
        with pytest.raises(ValueError):
            backtest(bars, signal, *args)
    with pytest.raises(ValueError):
        backtest(bars, signal.iloc[1:])


def test_cache_and_errors(bars, monkeypatch, tmp_path):
    multi = pd.concat({"TCS.NS": bars}, axis=1)
    monkeypatch.setattr(data, "download", lambda *_: multi)
    def fetch(name="TCS.NS", refresh=False):
        return data.load(name, bars.index[0], bars.index[-1], refresh, tmp_path)
    assert np.allclose(fetch(), bars)
    monkeypatch.setattr(data, "download", lambda *_: pd.DataFrame())
    assert np.allclose(fetch(), bars)
    with pytest.raises(ValueError, match="No prices"):
        fetch(refresh=True)
    with pytest.raises(ValueError, match="NSE symbol"):
        fetch("../bad")
    def limited(*args):
        raise TimeoutError()
    monkeypatch.setattr(data, "download", limited)
    with pytest.raises(ValueError, match="rate limits"):
        fetch("^NSEI")
