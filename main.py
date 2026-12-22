"""Swing Scanner: RSI(2) dip (long only, NSE).
Usage:  python main.py                 # full run
        python main.py --use-cache     # reuse today's downloaded prices
        python main.py --demo          # offline test with synthetic data
"""
import argparse
from datetime import datetime

import pandas as pd
from tqdm import tqdm

import config as C
from scanner.universe import load_universe
from scanner.downloader import download_prices
from scanner.indicators import add_indicators
from scanner.rs_rating import compute_rs_panel
from scanner.fundamentals import load_fundamentals, attach_fundamentals
from scanner.strategies import scan_symbol
from scanner.report import write_excel
from scanner.portfolio import build_portfolio
from scanner.compare import run_compare, add_compare_sheet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--use-cache", action="store_true", help="reuse today's cached prices")
    ap.add_argument("--demo", action="store_true", help="synthetic data, no internet needed")
    ap.add_argument("--limit", type=int, default=0, help="only first N symbols (quick test)")
    ap.add_argument("--workers", type=int, default=C.MAX_WORKERS)
    args = ap.parse_args()
    C.MAX_WORKERS = args.workers

    # Step 1: universe
    uni = load_universe()
    if args.demo:
        uni = uni.sample(80, random_state=1)
    if args.limit:
        uni = uni.head(args.limit)
    names = dict(zip(uni["ticker"], uni["name"]))

    # Step 2: prices (parallel)
    if args.demo:
        from scanner.demo_data import make_demo_prices
        allp = make_demo_prices(list(uni["ticker"]) + [C.BENCHMARK])
    else:
        allp = download_prices(list(uni["ticker"]) + [C.BENCHMARK], use_cache=args.use_cache)
    bench = allp.pop(C.BENCHMARK, None)
    prices = {t: d for t, d in allp.items() if len(d) >= C.MIN_BARS}
    print(f"[data] {len(prices)} stocks with >= {C.MIN_BARS} bars")
    if not prices or bench is None:
        raise SystemExit("No price data (check internet / Yahoo rate limit) - try again or use --use-cache")

    # Step 3-4: market filter + RS rating
    if C.MARKET_MA_TYPE == "EMA":
        bma = bench["Close"].ewm(span=C.MARKET_MA_PERIOD, adjust=False).mean()
    else:
        bma = bench["Close"].rolling(C.MARKET_MA_PERIOD).mean()
    mkt = (bench["Close"] > bma) if C.USE_MARKET_FILTER else pd.Series(True, index=bench.index)
    rs_panel = compute_rs_panel(prices)
    last_date = max(d.index[-1] for d in prices.values())
    scan_start = min(last_date - pd.DateOffset(months=C.SCAN_MONTHS),
                     pd.Timestamp(C.PORTFOLIO_START) - pd.DateOffset(days=10))
    print(f"[scan] window {scan_start:%d-%b-%Y} -> {last_date:%d-%b-%Y} | Nifty filter today: "
          f"{'ON (bullish)' if bool(mkt.iloc[-1]) else f'OFF (below {C.MARKET_MA_PERIOD} {C.MARKET_MA_TYPE})'}")

    # Step 5-6: scan every stock
    trades, latest, frames = [], [], []
    for t, df in tqdm(prices.items(), desc="Scanning", unit="stk"):
        sym = t.replace(".NS", "")
        d = add_indicators(df)
        frames.append((sym, names.get(t, sym), d, rs_panel[t]))
        tr, lt = scan_symbol(sym, names.get(t, sym), d, rs_panel[t], mkt, scan_start)
        trades += tr; latest += lt
    trades, latest = pd.DataFrame(trades), pd.DataFrame(latest)

    # Step 7: fundamentals (point-in-time) + optional filter
    fund = load_fundamentals()
    for name, frame in (("trades", trades), ("latest", latest)):
        if len(frame):
            frame["signal_date"] = pd.to_datetime(frame["signal_date"]).astype("datetime64[ns]")
    fund["avail"] = fund["avail"].astype("datetime64[ns]")
    trades, latest = attach_fundamentals(trades, fund), attach_fundamentals(latest, fund)
    if C.USE_FUNDAMENTAL_FILTER:
        ok = lambda f: (f["eps_growth_pct"] > 0) & (f["sales_growth_pct"] > 0)
        trades, latest = trades[ok(trades)], latest[ok(latest)]

    # RS table (latest rating of every scanned stock)
    last_rs = rs_panel.iloc[-1].dropna().sort_values(ascending=False)
    rs_table = pd.DataFrame({
        "symbol": [t.replace(".NS", "") for t in last_rs.index],
        "name": [names.get(t, "") for t in last_rs.index],
        "close": [round(prices[t]["Close"].iat[-1], 2) for t in last_rs.index],
        "rs_rating": last_rs.values})

    # Step 8: Excel
    C.OUTPUT_DIR.mkdir(exist_ok=True)
    out = C.OUTPUT_DIR / f"swing_scan_{datetime.now():%Y%m%d_%H%M}.xlsx"
    write_excel(trades, latest, rs_table, build_portfolio(trades), out)
    add_compare_sheet(out, run_compare(frames, mkt, scan_start, last_date), scan_start, last_date)
    print(f"[done] {len(trades)} trades, {len(latest)} fresh signals -> {out}")


if __name__ == "__main__":
    main()
