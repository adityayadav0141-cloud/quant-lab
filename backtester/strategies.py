import numpy as np
import pandas as pd

from .data import validate


def window(n):
    if type(n) is not int or n < 1:
        raise ValueError("Windows must be positive integers.")
    return n


def require(bars, n):
    if len(bars) < n:
        raise ValueError(f"Need at least {n} daily prices. Extend the range or shorten windows.")


def state(enter, leave):
    target = pd.Series(np.nan, index=enter.index)
    target[enter] = 1
    target[leave] = 0
    return target.ffill().fillna(0).astype(int)


def sma(bars, fast=20, slow=50):
    close = validate(bars).Close
    if window(fast) >= window(slow):
        raise ValueError("Fast window must be smaller than slow.")
    require(close, slow + 1)
    return (close.rolling(fast).mean() > close.rolling(slow).mean()).astype(int)


def rsi(bars, period=14, oversold=30, overbought=70):
    close = validate(bars).Close
    require(close, window(period) + 2)
    if not 0 <= oversold < overbought <= 100:
        raise ValueError("Require 0 ≤ oversold < overbought ≤ 100.")
    change = close.diff()
    gains = change.clip(lower=0).rolling(period).mean()
    movement = change.abs().rolling(period).mean()
    score = (100 * gains / movement).mask(movement == 0, 50)
    return state(score <= oversold, score >= overbought)


def donchian(bars, lookback=20):
    bars = validate(bars)
    require(bars, window(lookback) + 2)
    return state(bars.Close > bars.High.rolling(lookback).max().shift(),
                 bars.Close < bars.Low.rolling(lookback).min().shift())


STRATEGIES = {"SMA": sma, "RSI": rsi, "Donchian": donchian}
