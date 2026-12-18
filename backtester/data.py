import re
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
FIELDS = ["Open", "High", "Low", "Close"]


def symbol(value):
    name = str(value).strip().upper()
    if name != "^NSEI" and not re.fullmatch(r"[A-Z0-9][A-Z0-9&_-]{0,39}\.NS", name):
        raise ValueError("Use an NSE symbol like TCS.NS or ^NSEI.")
    return name


def dates(start, end):
    a, b = pd.Timestamp(start), pd.Timestamp(end)
    if pd.isna(a) or pd.isna(b) or a >= b:
        raise ValueError("Start must be before end.")
    return a.normalize(), b.normalize()


def validate(frame):
    if frame is None or frame.empty:
        raise ValueError("No prices returned. Check ticker, dates or Yahoo rate limits.")
    if isinstance(frame.columns, pd.MultiIndex):
        frame = frame.copy()
        for i, level in enumerate(frame.columns.levels):
            if set(FIELDS) <= set(level):
                frame.columns = frame.columns.get_level_values(i)
                break
    if not set(FIELDS) <= set(frame) or frame.columns.has_duplicates:
        raise ValueError("Expected one ticker with Open, High, Low and Close.")
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError("Prices require a date index.")
    bars = frame[FIELDS].astype(float)
    bars.index = bars.index.tz_localize(None).normalize()
    if bars.index.hasnans or bars.index.has_duplicates or not bars.index.is_monotonic_increasing:
        raise ValueError("Prices require unique dates in ascending order.")
    if not np.isfinite(bars.values).all() or (bars <= 0).any().any():
        raise ValueError("Prices must be finite and positive.")
    if ((bars.High < bars.max(axis=1)) | (bars.Low > bars.min(axis=1))).any():
        raise ValueError("Inconsistent daily highs or lows.")
    return bars


def synthetic(start, end, seed=42):
    index = pd.bdate_range(*dates(start, end))
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(rng.normal(.0004, .017, len(index)).cumsum())
    opening = np.r_[100., close][:-1] * np.exp(rng.normal(0, .005, len(index)))
    return validate(pd.DataFrame(dict(Open=opening, High=np.maximum(opening, close)*1.005,
                                      Low=np.minimum(opening, close)*.995, Close=close), index=index))


def download(name, a, b, folder):
    import yfinance as yf

    yf.set_tz_cache_location(str(folder / "yahoo"))
    return yf.download(name, start=a.date(), end=(b + pd.Timedelta(days=1)).date(),
                       auto_adjust=True, progress=False, threads=False, timeout=12)


def load(ticker, start, end, refresh=False, folder=DATA):
    name = symbol(ticker)
    a, b = dates(start, end)
    path = folder / f"prices_{name}_{a:%Y%m%d}_{b:%Y%m%d}.csv"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if not refresh and path.is_file():
            try:
                return validate(pd.read_csv(path, index_col=0, parse_dates=True).loc[a:b])
            except (ValueError, TypeError, OSError, KeyError):
                pass  # Replace a damaged cache only after a successful download.
        try:
            raw = download(name, a, b, folder)
        except Exception as exc:
            raise ValueError(f"{name} download failed. Check connection or retry after rate limits.") from exc
        bars = validate(validate(raw).loc[a:b])
        with NamedTemporaryFile(dir=folder, mode="w", newline="", delete=False) as out:
            bars.to_csv(out, index_label="Date")
        Path(out.name).replace(path)
        return bars
    except OSError as exc:
        raise ValueError("Cannot read or write the data folder. Check permissions and disk space.") from exc
