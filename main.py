"""Swing Scanner: RSI(2) dip, VCP, Bollinger squeeze (long only, NSE) - paper trading report.
Usage:  python main.py | python main.py --use-cache | python main.py --demo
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
from scanner.strategies import scan_symbol
from scanner.breakouts import scan_breakouts, eps_table
from scanner.fundamentals import load_fundamentals
from scanner.report import write_excel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--use-cache", action="store_true", help="reuse today's cached prices")
    ap.add_argument("--demo", action="store_true", help="synthetic data, no internet needed")
    args = ap.parse_args()

    uni = load_universe()
    if args.demo:
        uni = uni.sample(80, random_state=1)
    names = dict(zip(uni["ticker"], uni["name"]))

    if args.demo:
        from scanner.demo_data import make_demo_prices
        allp = make_demo_prices(list(uni["ticker"]) + [C.BENCHMARK])
    else:
        allp = download_prices(list(uni["ticker"]) + [C.BENCHMARK], use_cache=args.use_cache)
    bench = allp.pop(C.BENCHMARK, None)
    prices = {t: d for t, d in allp.items() if len(d) >= C.MIN_BARS}
    if not prices or bench is None:
        raise SystemExit("No price data - check internet / Yahoo rate limit and try again")

    bma = bench["Close"].rolling(C.MARKET_MA_PERIOD).mean()
    mkt = bench["Close"] > bma
    rs_panel = compute_rs_panel(prices)
    as_of = rs_panel.index[-1]
    start = as_of - pd.DateOffset(months=C.SCAN_MONTHS)
    recent_from = rs_panel.index[-C.RECENT_DAYS]

    trades, fresh, now = [], [], {}
    eps = eps_table(load_fundamentals())
    for t, df in tqdm(prices.items(), desc="Scanning", unit="stk"):
        sym = t.replace(".NS", "")
        d = add_indicators(df)
        tr, lt = scan_symbol(sym, names.get(t, sym), d, rs_panel[t], mkt, start)
        tr2, lt2 = scan_breakouts(sym, names.get(t, sym), d, rs_panel[t], mkt, start, eps)
        tr, lt = tr + tr2, lt + lt2
        trades += tr
        fresh += [x for x in lt if x["signal_date"] == as_of]     # ignore stale/suspended stocks
        now[sym] = {"last_close": round(float(d["Close"].iat[-1]), 2),
                    "sma5": round(float(d["SMA5"].iat[-1]), 2), "rsi2_now": round(float(d["RSI2"].iat[-1]), 1),
                    "middle_band": round(float(d["Close"].tail(C.BB_LEN).mean()), 2)}

    trades, fresh = pd.DataFrame(trades), pd.DataFrame(fresh)

    def rank(r):      # RSI2: lowest RSI first; breakouts: highest RS first
        key = float(r["setup"].split("=")[1]) if r["strategy"] == "RSI2 Dip" else -r["rs_rating"]
        return r["strategy"], key

    recent = []
    if len(fresh):
        for r in sorted(fresh.to_dict("records"), key=rank):
            r.update(action="BUY next open", entry=None, stop=None, qty=int(C.PER_TRADE // r["close"]), **now[r["symbol"]])
            recent.append(r)
    if len(trades):
        sel = trades[(trades["signal_date"] >= recent_from) | (trades["result"] == "OPEN")]
        for r in sel.sort_values("signal_date", ascending=False).to_dict("records"):
            r["qty"] = int(C.PER_TRADE // r["entry"])
            if r["result"] == "OPEN":
                r.update(action="HOLD - check exit at close", exit=None, exit_date=None, exit_reason=None, **now[r["symbol"]])
            else:
                r.update(action="EXITED")
            recent.append(r)
        trades = trades.sort_values(["strategy", "signal_date", "symbol"], ascending=[True, False, True])

    C.OUTPUT_DIR.mkdir(exist_ok=True)
    out = C.OUTPUT_DIR / f"swing_scan_{datetime.now():%Y%m%d_%H%M}.xlsx"
    write_excel(pd.DataFrame(recent), trades, bool(mkt.iloc[-1]), as_of, out)
    print(f"[done] {len(fresh)} new signals, {len(trades)} trades in {C.SCAN_MONTHS} months -> {out}")


if __name__ == "__main__":
    main()
