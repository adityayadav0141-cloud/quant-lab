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

## Manual Trading

Under **Market**, switch between **Stocks**, **NIFTY 50** (^NSEI), **BANK NIFTY** (^NSEBANK)
and **SENSEX** (^BSESN). Each index view shows all three latest available levels in points
with separate IST timestamps. Choose Candles or Line for the selected one-minute chart.
Index charts may lag or show the last session after hours. On each index page, BUY and
SELL use simulated units worth ₹1 per index point in a separate ₹1 lakh practice
account shared across the three indices. These units are fictional and track spot
levels only. They have no expiry or leverage. The stock account, index practice
account and F&O book have separate balances and save files. Orders on the index
pages use the same hours, freshness checks and fee as stocks. Sell only units held.

Choose **Manual Trading** in the sidebar. Each browser session starts with its own ₹1,00,000.
Search the suggestions or type an NSE ticker such as WIPRO and press Enter. Choose a whole
quantity and click BUY or SELL. The bot's SQLite portfolio stays separate.

The page requests the latest Yahoo one-minute price every 30 seconds, caching public quotes
for 25 seconds. The timestamp is the bar start in IST. Prices may be delayed. The simulator
accepts orders on weekdays from 09:15 until 15:30 IST only with a quote at most 20 minutes
old. Missing prices block that symbol's orders. There is no exchange holiday calendar.
Fills use the displayed price with a 0.10% fee on each side, rounded to paise. No short
selling, borrowing, bid/ask spread, partial fills, or corporate action adjustments.

Total P&L equals cash plus the latest value of open holdings minus starting cash.
Realized P&L uses average purchase cost including fees. A missing holding price hides totals.
Open **Save or restore portfolio** and download your JSON before closing or reloading.
Upload it in an empty session to replay your trades. These editable personal files are
for practice only. No login, shared balances, broker, or real-money orders.

## Futures & Options

Choose **Manual Trading → Futures & Options** for a separate ₹10 lakh practice book.
Choose NIFTY 50, BANK NIFTY or SENSEX. Spot charts do not supply derivative prices.
This desk uses snapshots. It has no live F&O feed.

1. **Enter quote** accepts an observed call (CE), put (PE) or future (FUT) price.
   Match the contract expiry, strike, units per lot and IST timestamp to your source.
   Supply the previous contract close for carried positions. Click **Apply quote**.
   For later updates choose the saved contract and apply its new price.
2. **Exchange CSV** alternatively reads an unzipped, single-session UDiFF equity derivatives
   bhavcopy from [NSE reports](https://www.nseindia.com/all-reports-derivatives) or
   [BSE reports](https://www.bseindia.com/markets/MarketInfo/BhavCopy.aspx).
   Select a contract and load it. Matching open contracts in the file update too.
   Only traded IDF/IDO rows with a positive close and NewBrdLotQty are supported.
   CSV parsing was tested on fixtures. Live files could not be verified because report
   downloads timed out or were denied and Yahoo supplied no index expiries.
3. Check the selected contract, date and source before buying or selling whole lots.
   SELL from flat opens a short. Close before reversing. Orders fill at the loaded
   snapshot even outside market hours. They carry a flat ₹20 simulated fee.
4. Download the F&O JSON separately before leaving. Uploaded files and manual prices
   are unverified. There is no shared leaderboard or broker integration.

Daily P&L in both books uses the IST calendar day. It equals the current position value
minus the opening quantity valued at the previous close, plus net sales, less purchases
and fees. Signed quantities include shorts. The percentage uses opening equity.
Missing marks or required prior closes produce a dash. Total P&L includes all sessions.
The stock book updates from Yahoo. F&O values only change on quote entry, file load or trade.

The simulator reserves the current premium for long options, 20% of marked notional for
futures and the premium plus 20% of the larger of strike or premium for short options,
multiplied by units. These are practice rules. There are no exchange margin calculations,
margin calls, taxes, automatic expiry settlement or forced exits. Close positions using
a traded quote by expiry. An old session can be replayed in chronological order.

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

Selecting today's survivors introduces survivorship bias. Fees are simplified and omit tax schedules, liquidity and market impact. Backtests and the automated bot use daily bars only. Adjusted historical prices can change. Yahoo may throttle requests or return incomplete data. ^NSEI is a price index and excludes reinvested dividends. Random walks use weekdays without exchange holidays.
