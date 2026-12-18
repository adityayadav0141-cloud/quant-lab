import numpy as np
import pandas as pd

from .data import validate

COLUMNS = ["Entry", "Exit", "Entry price", "Exit price", "Shares", "P&L", "Holding days"]


def positive(values):
    if (not isinstance(values, pd.Series) or len(values) < 2 or
            not np.isfinite(values).all() or (values <= 0).any()):
        raise ValueError("Need at least two finite, positive observations.")


def assumptions(capital, cost, slippage):
    if not np.isfinite([capital, cost, slippage]).all() or capital <= 0:
        raise ValueError("Capital must be positive and inputs finite.")
    if not (0 <= cost < 1 and 0 <= slippage < 1):
        raise ValueError("Fees and slippage must each be between 0 and 100% (exclusive upper bound).")


def fill(opening, buying, cost, slippage):
    sign = 1 if buying else -1
    price = opening * (1 + sign * slippage)
    return price, price * (1 + sign * cost)


def backtest(bars, signals, capital=100000, cost=.001, slippage=.0005):
    bars = validate(bars)
    positive(bars.Close)
    assumptions(capital, cost, slippage)
    if (not isinstance(signals, pd.Series) or not signals.index.equals(bars.index)
            or not signals.isin([0, 1]).all()):
        raise ValueError("Use aligned positions containing only 0 or 1.")
    targets = signals.shift(1, fill_value=0)
    cash, shares = capital, 0
    values, trades = [], []
    for day, opening, close, target in zip(bars.index, bars.Open, bars.Close, targets):
        if target and not shares:
            price, unit = fill(opening, True, cost, slippage)
            shares = int(cash // unit)
            if shares:
                entry, paid, basis = day, price, shares * unit
                cash -= basis
        elif not target and shares:
            price, unit = fill(opening, False, cost, slippage)
            proceeds = shares * unit
            cash += proceeds
            trades.append([entry, day, paid, price, shares, proceeds - basis, (day-entry).days])
            shares = 0
        values.append(cash + shares * close)
    return pd.Series(values, index=bars.index, name="Equity"), pd.DataFrame(trades, columns=COLUMNS)


def drawdown(equity):
    positive(equity)
    return equity / equity.cummax() - 1


def benchmark(close, capital):
    positive(close)
    assumptions(capital, 0, 0)
    return close / close.iloc[0] * capital


def metrics(equity, trades, risk_free=0.):
    positive(equity)
    if not np.isfinite(risk_free) or risk_free <= -1:
        raise ValueError("Annual risk-free rate must exceed -100%.")
    returns = equity.pct_change().dropna()
    ratio = equity.iloc[-1] / equity.iloc[0]
    volatility = returns.std() * np.sqrt(252) if len(returns) > 1 else 0.
    pnl = trades["P&L"].astype(float)
    if not np.isfinite(pnl).all():
        raise ValueError("Invalid trade P&L.")
    gains, losses = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    return {
        "Total return": ratio - 1,
        "CAGR": ratio ** (252 / len(returns)) - 1,
        "Annual volatility": volatility,
        "Sharpe": (returns.mean()*252 - risk_free) / volatility if volatility else np.nan,
        "Max drawdown": drawdown(equity).min(),
        "Win rate": (pnl > 0).mean() if len(pnl) else np.nan,
        "Profit factor": gains / losses if losses else (np.inf if gains else np.nan),
        "Trades": len(pnl),
    }
