"""Run once after the NSE close. All balances and orders are simulated."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import sqlite3

import pandas as pd

from backtester.data import DATA, load, symbol, validate
from backtester.engine import assumptions, fill
from backtester.strategies import STRATEGIES

DB = DATA / "paper.sqlite"
IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS"]


def update(frames, strategy="SMA", capital=100000, cost=.001, slippage=.0005, db=DB):
    assumptions(capital, cost, slippage)
    if not frames or strategy not in STRATEGIES:
        raise ValueError("Specify a nonempty watchlist and a supported strategy.")
    config = json.dumps([sorted(frames), strategy, float(capital), cost, slippage])
    prices = {}
    for ticker, frame in frames.items():
        if symbol(ticker) != ticker or ticker == "^NSEI":
            raise ValueError("Use uppercase NSE stock tickers.")
        bars = validate(frame)
        signal = STRATEGIES[strategy](bars)
        prices[ticker] = (bars.index[-1].date().isoformat(), float(bars.Open.iloc[-1]),
                          float(bars.Close.iloc[-1]), int(signal.iloc[-2]), int(signal.iloc[-1]))
    if len({item[0] for item in prices.values()}) != 1:
        raise ValueError("Watchlist dates differ. Retry when all closes are available.")
    try:
        db.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(db)) as con, con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("CREATE TABLE IF NOT EXISTS settings (config TEXT)")
            con.execute("""CREATE TABLE IF NOT EXISTS positions
                (ticker TEXT PRIMARY KEY, session TEXT, cash REAL, shares INTEGER,
                 close REAL, target INTEGER, initial REAL)""")
            con.execute("""CREATE TABLE IF NOT EXISTS trades
                (session TEXT, ticker TEXT, side TEXT, shares INTEGER, price REAL,
                 fee REAL, PRIMARY KEY(session, ticker))""")
            saved = con.execute("SELECT config FROM settings").fetchone()
            if saved and saved[0] != config:
                raise ValueError("Portfolio settings changed. Archive data/paper.sqlite before starting a new book.")
            if not saved:
                con.execute("INSERT INTO settings VALUES (?)", (config,))
            count = 0
            initial = capital / len(frames)
            for ticker, (day, opening, close, prior, target) in prices.items():
                row = con.execute("SELECT session,cash,shares FROM positions WHERE ticker=?", (ticker,)).fetchone()
                if row and day <= row[0]:
                    continue
                cash, shares = row[1:] if row else (initial, 0)
                if bool(prior) != bool(shares):
                    price, unit = fill(opening, prior, cost, slippage)
                    qty = int(cash // unit) if prior else shares
                    if qty:
                        cash += (-1 if prior else 1) * qty * unit
                        shares = qty if prior else 0
                        con.execute("INSERT INTO trades VALUES (?,?,?,?,?,?)",
                                    (day, ticker, "BUY" if prior else "SELL", qty, price, qty * price * cost))
                con.execute("INSERT OR REPLACE INTO positions VALUES (?,?,?,?,?,?,?)",
                            (ticker, day, cash, shares, close, target, initial))
                count += 1
            return count
    except (OSError, sqlite3.Error) as exc:
        raise ValueError("Cannot update paper portfolio. Check database and directory permissions.") from exc


def snapshot(db=DB):
    try:
        if not db.is_file():
            return pd.DataFrame(), pd.DataFrame()
        with closing(sqlite3.connect(db)) as con:
            con.execute("BEGIN")
            positions = pd.read_sql_query("SELECT * FROM positions ORDER BY ticker", con)
            trades = pd.read_sql_query("SELECT * FROM trades ORDER BY session DESC, ticker", con)
        positions["equity"] = positions.cash + positions.shares * positions.close
        positions["P&L"] = positions.equity - positions.initial
        return positions, trades
    except (OSError, sqlite3.Error, pd.errors.DatabaseError, KeyError, AttributeError) as exc:
        raise ValueError("Cannot read paper portfolio. Check data/paper.sqlite.") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watchlist", nargs="+", default=DEFAULT, type=symbol)
    parser.add_argument("--strategy", choices=list(STRATEGIES), default="SMA")
    parser.add_argument("--capital", type=float, default=100000)
    args = parser.parse_args()
    try:
        assumptions(args.capital, .001, .0005)
        now = datetime.now(IST)
        end = now.date() - timedelta(days=int(now.hour < 16))
        frames = {name: load(name, end-timedelta(days=365), end, refresh=True)
                  for name in args.watchlist}
        count = update(frames, args.strategy, args.capital)
        positions, _ = snapshot()
        print(f"Updated {count} symbols. Target 1 = long next open, 0 = cash.")
        print(positions.round(2).to_string(index=False))
    except ValueError as exc:
        parser.exit(1, f"Paper trader stopped. {exc}\n")


if __name__ == "__main__":
    main()
