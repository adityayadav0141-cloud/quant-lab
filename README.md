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

## Design decisions

- Use adjusted daily OHLC from yfinance. Enter symbols such as TCS.NS, RELIANCE.NS, INFY.NS or HDFCBANK.NS. Dates include both endpoints. CSV cache keys include symbol and date range. Refresh to replace a snapshot. Failed downloads leave existing snapshots intact.
- Shift targets one session, buy whole shares at the next open, value at the close and leave final positions open. Start with ₹100,000, a 0.10% fee and 0.05% adverse slippage per side. API rates use fractions. Annual risk-free rate defaults to zero.
- SMA uses 20/50 sessions. RSI uses a 14-change simple window and 30/70 thresholds. Donchian uses the previous 20 sessions. Each run starts flat with no pre-range history.
- Read [How it works](docs/HOW_IT_WORKS.md) for accounting, signal timing and formulas.

## Known limitations

Selecting today's survivors introduces survivorship bias. Fees are simplified and omit tax schedules, liquidity and market impact. No intraday data. Adjusted historical prices can change. Yahoo may throttle requests or return incomplete data. ^NSEI is a price index and excludes reinvested dividends. Random walks use weekdays without exchange holidays.
