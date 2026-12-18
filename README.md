# Quant Lab

A from-scratch Python simulator for daily, long-only NSE strategies. Compare SMA crossover, RSI mean reversion and Donchian breakout against NIFTY 50 (^NSEI).

**Educational tool. Not financial advice. Past performance does not predict future results.**

## Install on Windows

From the repository root in PowerShell, use the installed Python 3.15 launcher. Skip environment creation if .venv already exists.

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Direct dependencies are pinned. All tests run offline with synthetic prices. The project started in an empty folder, so Git was initialized locally.

## Dashboard

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Start offline with two seeded random walks. Changing the ticker changes the stock seed.
Disable **Synthetic data** for Yahoo prices. Submit settings with **Run backtest**.
The dashboard uses common dates for fair comparison, displays percentage inputs,
and lets you adjust all three strategies together. Only closed trades appear in the log.
Use **Refresh Yahoo cache** when the last session in a saved range may have been partial.
The smoke test uses AppTest without a server.

### Screenshots

_Reserved for the equity curve and three-strategy comparison._

## Daily paper trader

```powershell
.\.venv\Scripts\python.exe paper_trader.py
```

The default book uses SMA, ₹100,000 and equal independent cash allocations to RELIANCE.NS, TCS.NS, INFY.NS and HDFCBANK.NS. To customize the first run, append flags such as `--watchlist INFY.NS TCS.NS --strategy RSI --capital 200000`. Choices are SMA, RSI and Donchian with their default windows. Reuse the same settings each time. To change books, close the app and archive data/paper.sqlite under a different name first. Keep backups because data/ is ignored by Git.

Run after 16:00 India time. Earlier runs exclude today's bar. Each run refreshes a year of prices and checks for matching latest dates across the watchlist. Even on first use, the preceding close's signal drives a simulated fill at the latest session's open. The latest close sets the next target. Missed sessions are not replayed. The bot has no exchange calendar and depends on Yahoo publishing complete bars.

SQLite locks the update and saves all symbols together. Each symbol ignores previously processed or older sessions. A unique session and ticker pair also prevents duplicate fills. Open **Paper Trading** in the sidebar to see cash, shares, targets, fills and virtual P&L including open positions. No keys, broker, real orders or scheduled tasks are involved.

### Optional Windows Task Scheduler setup

1. In Task Scheduler choose **Create Task**. Add a weekly trigger for Monday through Friday at 16:30 IST, adjusting for the computer's time zone.
2. Add **Start a program**. For **Program/script** browse to the project's `.venv\Scripts\python.exe`.
3. Set **Add arguments** to `paper_trader.py` followed by any flags used to initialize the book. Set **Start in** to the full project directory containing the script.
4. Select **Do not start a new instance** under Settings and save. Check Last Run Result and the dashboard after the first run.

## Design decisions

- Use adjusted daily OHLC from yfinance. Enter symbols such as TCS.NS, RELIANCE.NS, INFY.NS or HDFCBANK.NS. Dates include both endpoints. CSV cache keys include symbol and date range. Refresh to replace a snapshot. Failed downloads leave existing snapshots intact.
- Shift targets one session, buy whole shares at the next open, value at the close and leave final positions open. Start with ₹100,000, a 0.10% fee and 0.05% adverse slippage per side. API rates use fractions. Annual risk-free rate defaults to zero.
- SMA uses 20/50 sessions. RSI uses a 14-change simple window and 30/70 thresholds. Donchian uses the previous 20 sessions. Each run starts flat with no pre-range history.
- Read [How it works](docs/HOW_IT_WORKS.md) for accounting, signal timing and formulas.

## Known limitations

Selecting today's survivors introduces survivorship bias. Fees are simplified and omit tax schedules, liquidity and market impact. No intraday data. Adjusted historical prices can change. Yahoo may throttle requests or return incomplete data. ^NSEI is a price index and excludes reinvested dividends. Random walks use weekdays without exchange holidays.
