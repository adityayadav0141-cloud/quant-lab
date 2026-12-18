# Following one rupee through Quant Lab

## Prices and signals

The input is one ascending row per session with adjusted open, high, low and close.
The dashboard intersects stock and index dates before calculating signals. Synthetic
data uses cumulative random log returns with separate overnight gaps.

A strategy returns a target for each close. Zero means cash and one means long.
Before enough observations exist, the target stays zero.

- SMA compares two trailing averages of closes. Hold while the fast average exceeds the slow one.
- RSI uses simple rolling sums. Divide the sum of positive price changes by the sum of
  absolute changes and multiply by 100. Flat windows score 50. Enter at or below
  oversold, exit at or above overbought and carry the previous target in between.
- Donchian compares today's close to the highest high and lowest low of the
  preceding window. Today's high and low are excluded. Break above to enter,
  below to leave, and otherwise keep the target.

## Timing and accounting

A signal based on Monday's closing price becomes knowable only after that close.
Shifting the target down one row lets the engine first act at Tuesday's open,
including any gap. Friday naturally shifts to the next available trading day.
For example, if Monday closes at ₹20 and Tuesday opens at ₹30, ₹100 buys
three shares before costs. A Tuesday close of ₹40 leaves ₹130 including cash.
The timing test also changes the final bar and checks that earlier equity stays identical.

The buy price is open × (1 + slippage). A share costs that price × (1 + fee).
Round the affordable share count down. A sale applies both factors with minus signs.
Net trade profit equals sale proceeds less the entire purchase cost.
Holding days count calendar days. Daily equity equals cash plus shares × close.
An open trade contributes to equity but stays out of closed-trade statistics.

## Reading the numbers

Let N be the number of daily changes and r be each day's equity divided by
the previous day's equity, minus one. Use 252 sessions per year.

| Measure | Calculation |
| --- | --- |
| Total return | Final equity divided by initial equity, minus one |
| CAGR | Raise the final-to-initial ratio to the power 252/N, then subtract one |
| Annual volatility | Sample standard deviation of r times the square root of 252. Report zero for a single change |
| Sharpe | (252 × mean of r minus annual risk-free rate) divided by annual volatility |
| Drawdown | Current equity divided by highest equity so far, minus one |
| Max drawdown | Most negative drawdown |
| Trades | Number of completed round trips |
| Win rate | Count of positive net profits divided by trades, including ties in the denominator |
| Profit factor | Total positive profits divided by absolute total losses |
| NIFTY 50 buy and hold | Initial cash × current ^NSEI close divided by its first close, without fees or rounding |

A dash indicates an undefined ratio, such as Sharpe at zero volatility or
win rate without exits. Profit factor is infinite with gains and no losses.
Annualizing a few days can produce extreme numbers. Use a sufficiently long sample.
