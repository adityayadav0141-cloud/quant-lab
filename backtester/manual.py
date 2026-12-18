"""Session-local paper accounts. All money is stored as integer paise."""
import json
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from math import isfinite

from .data import DATA, symbol

IST = timezone(timedelta(hours=5, minutes=30))
START = 10_000_000
INDICES = {"^NSEI": "NIFTY 50", "^NSEBANK": "BANK NIFTY", "^BSESN": "SENSEX"}


def stock(value):
    name = str(value).strip().upper()
    return symbol(name if name.endswith(".NS") else name + ".NS")


@dataclass(frozen=True)
class Quote:
    ticker: str
    price: int
    stamp: datetime
    previous: int | None = None

    def check(self, now, *, index_practice=False):
        if (self.ticker in INDICES) != index_practice:
            raise ValueError("Use the matching stock or index practice account.")
        if (not index_practice and stock(self.ticker) != self.ticker) or type(self.price) is not int or self.price <= 0:
            raise ValueError("Invalid quote.")
        if now.tzinfo is None or self.stamp.tzinfo is None:
            raise ValueError("Missing time zone.")
        local = now.astimezone(IST)
        if local.weekday() >= 5 or not time(9, 15) <= local.time() < time(15, 30):
            raise ValueError("Orders are open weekdays from 09:15 to 15:30 IST.")
        if not timedelta() <= now - self.stamp <= timedelta(minutes=20):
            raise ValueError("Quote outside the 20-minute window. Waiting for a recent price.")


def fetch_session(ticker):
    import yfinance as yf

    name = ticker if ticker in INDICES else stock(ticker)
    try:
        yf.set_tz_cache_location(str(DATA / "yahoo"))
        instrument = yf.Ticker(name)
        bars = instrument.history(period="1d", interval="1m", auto_adjust=False,
                                       timeout=6, raise_errors=True)
        price = float(bars.Close.iloc[-1])
        stamp = bars.index[-1].to_pydatetime()
        if not isfinite(price) or price < .01 or stamp.tzinfo is None:
            raise ValueError
        bars = bars[["Open", "High", "Low", "Close"]].tz_convert(IST)
        previous = instrument.history_metadata.get("previousClose")
        prior = round(previous * 100) if isinstance(previous, (float, int)) and isfinite(previous) and previous > 0 else None
        return Quote(name, round(price * 100), stamp.astimezone(IST), prior), bars
    except Exception as exc:
        if name in INDICES:
            raise ValueError(f"{INDICES[name]} minute data unavailable. Retrying at the next refresh.") from exc
        raise ValueError(f"No minute quote for {name}. Check the NSE symbol or retry later.") from exc


def fetch_quote(ticker):
    return fetch_session(ticker)[0]


@dataclass
class Account:
    index_practice: bool = False
    cash: int = START
    holdings: dict = field(default_factory=dict)
    history: list = field(default_factory=list)
    realized: int = 0

    def daily(self, quotes, day):
        """Closing position value minus opening value plus today's net cash flows."""
        opening = {name: qty for name, (qty, _) in self.holdings.items()}
        result = 0
        for row in self.history:
            if row["time"][:10] == day.isoformat():
                delta = row["quantity"] * (1 if row["side"] == "BUY" else -1)
                name = row["ticker"]
                opening[name] = opening.get(name, 0) - delta
                result -= delta * row["paise"] + row["fee"]
        for name, qty in opening.items():
            held = self.holdings.get(name, (0, 0))[0]
            if not (held or qty):
                continue
            mark = quotes.get(name)
            if not mark or mark.stamp.astimezone(IST).date() != day or (qty and not mark.previous):
                return None
            result += held * mark.price - qty * (mark.previous or 0)
        return result

    def trade(self, quote, side, qty, now):
        quote.check(now, index_practice=self.index_practice)
        if side not in ("BUY", "SELL") or type(qty) is not int or qty < 1:
            raise ValueError("Choose BUY or SELL and a positive whole quantity.")
        ticker = quote.ticker
        held, basis = self.holdings.get(ticker, (0, 0))
        gross = qty * quote.price
        fee = (gross + 500) // 1000
        if side == "BUY":
            if gross + fee > self.cash:
                raise ValueError("Insufficient virtual cash including fees.")
            self.cash -= gross + fee
            self.holdings[ticker] = (held + qty, basis + gross + fee)
        else:
            if qty > held:
                raise ValueError("Cannot sell more shares than you own.")
            released = (basis * qty + held // 2) // held
            self.cash += gross - fee
            self.realized += gross - fee - released
            if held == qty:
                del self.holdings[ticker]
            else:
                self.holdings[ticker] = (held - qty, basis - released)
        self.history.append(dict(time=now.astimezone(IST).isoformat(timespec="seconds"),
                                 ticker=ticker, side=side, quantity=qty, paise=quote.price,
                                 quote_time=quote.stamp.isoformat(), fee=fee))


def restore(raw, *, index_practice=False):
    try:
        rows = json.loads(raw)
        if not isinstance(rows, list) or not rows:
            raise ValueError
        account = Account(index_practice=index_practice)
        for row in rows:
            quote = Quote(row["ticker"], row["paise"], datetime.fromisoformat(row["quote_time"]))
            account.trade(quote, row["side"], row["quantity"], datetime.fromisoformat(row["time"]))
        return account
    except (KeyError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise ValueError("Invalid portfolio. Choose a Quant Lab JSON export.") from exc
