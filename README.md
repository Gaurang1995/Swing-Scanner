# Swing Scanner - RSI(2) Dip + 20 EMA Bounce (NSE, long only)

Scans your NSE stock list, downloads prices in parallel, computes an RS rating, finds both setups,
simulates every signal of the last 6 months and writes one Excel file.

## Files
| Path | Purpose |
|---|---|
| `data/Equity_stocks.csv` | your stock list (cleaned: rights/warrants/price < Rs20 removed) |
| `data/fundamentals_quarterly.csv` | quarterly EPS/sales growth, joined point-in-time (45 / 69 day result lag) |
| `config.py` | every rule and number - edit here |
| `scanner/` | universe, downloader, indicators, rs_rating, fundamentals, strategies, report |
| `main.py` | runs everything |

## Run
```bash
pip install -r requirements.txt
python main.py                # full run (downloads ~2 years of data, ~5-10 min)
python main.py --use-cache    # re-run today without re-downloading
python main.py --demo         # offline test with fake prices (results are meaningless)
```
Output: `output/swing_scan_YYYYMMDD_HHMM.xlsx`
Sheets: **Summary** (win rate, expectancy, profit factor - live formulas), **Latest Signals** (plan for next session with
entry/stop/target/position size), **Trades** (every signal of last 6 months with outcome), **RS Rating** (all stocks).

GitHub: push the folder, then Actions > "Daily swing scan" > Run workflow. The Excel is an artifact.

## Rules
**RSI2 Dip:** Nifty > 50 DMA; close > 50 DMA > 200 DMA; within 25% of 52w high; turnover >= Rs5 cr; RS >= 50; RSI(2) < 10.
Buy next open. Exit: close > 5 DMA, RSI(2) > 70, 7 days, or 8% stop.

**EMA20 Bounce:** same trend filters, RS >= 70, within 20% of 52w high; EMA20 rising; 5-bar pullback of 3-15% touching EMA20
on lighter volume; bullish candle closing above EMA20 in its upper 40%. Buy-stop above that candle's high (next day only).
Stop under pullback low (max 8% risk). Target 1.5R, stop to break-even at +1R, exit on close < EMA20, 10-day time stop.

## Honest limits
- RS rating is **computed from prices** (neither CSV contains one): weighted 3/6/9/12-month return, percentile-ranked 1-99.
- No earnings-date data, so results-day gaps are not filtered. Check results dates before trading.
- Yahoo data can have gaps; delisted stocks are skipped. Backtest has no capital limit and 0.15% round-trip cost.
- Fundamental filter is off by default (`USE_FUNDAMENTAL_FILTER` in config).
- Education only, not financial advice. Paper trade before using real money.
