"""Monthly scanner (long only). Uses completed months only; the running month is ignored.
Signal month : close within +/-5% of EMA5(Low) and RSI(2) of monthly close < 10
Month before : low strictly above EMA5(Low)
Usage: python monthly.py | python monthly.py --use-cache | python monthly.py --demo
"""
import argparse
from datetime import date

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from tqdm import tqdm

import config as C
from scanner.universe import load_universe
from scanner.downloader import download_prices
from scanner.indicators import rsi_wilder

EMA_LEN = 5
BAND = 0.05
RSI_BELOW = 10
HISTORY_DAYS = 3650          # about 10 years
MIN_MONTHS = 24
HOLD = (1, 3, 6)


def to_monthly(d: pd.DataFrame, today: pd.Timestamp) -> pd.DataFrame:
    """All months including the running one; 'done' marks completed months."""
    d = d.assign(Turn=d["Close"] * d["Volume"])
    m = d.resample("MS").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Turn": "mean"})
    m = m.dropna(subset=["Close"])
    m["done"] = m.index < today.normalize().replace(day=1)
    return m


def signals(m: pd.DataFrame) -> pd.DataFrame:
    c = m[m["done"]].copy()
    c["ema"] = c["Low"].ewm(span=EMA_LEN, adjust=False).mean()
    c["rsi2"] = rsi_wilder(c["Close"], 2)
    month_no = pd.Series(c.index.year * 12 + c.index.month, index=c.index)
    prev_above = (c["Low"] > c["ema"]).shift(1, fill_value=False) & (month_no.diff() == 1)
    near = (c["Close"] / c["ema"] - 1).abs() <= BAND
    enough = pd.Series(range(1, len(c) + 1), index=c.index) >= MIN_MONTHS
    c["signal"] = near & (c["rsi2"] < RSI_BELOW) & prev_above & enough \
        & (c["Close"] >= C.MIN_PRICE) & (c["Turn"] >= C.MIN_AVG_TURNOVER)
    c["prev_low"], c["prev_ema"] = c["Low"].shift(1), c["ema"].shift(1)
    return c


def rows_for(sym, name, m, nifty) -> list:
    c = signals(m)
    out = []
    for i in range(len(c)):
        if not c["signal"].iat[i]:
            continue
        r = {"symbol": sym, "name": name, "signal_month": c.index[i], "close": c["Close"].iat[i],
             "ema5_low": c["ema"].iat[i], "distance_pct": (c["Close"].iat[i] / c["ema"].iat[i] - 1) * 100,
             "rsi2": c["rsi2"].iat[i], "prev_month_low": c["prev_low"].iat[i], "prev_month_ema5_low": c["prev_ema"].iat[i]}
        e = i + 1                                      # position in m: the month after the signal
        if e < len(m):
            entry = m["Open"].iat[e]
            r.update(entry=entry, price_now=m["Close"].iat[-1], change_pct=(m["Close"].iat[-1] / entry - 1) * 100)
            for h in HOLD:
                x = e + h - 1
                if x < len(m) and m["done"].iat[x]:
                    r[f"ret_{h}m_pct"] = (m["Close"].iat[x] / entry - 1 - C.ROUND_TRIP_COST) * 100
                    day0, day1 = m.index[e], m.index[x]
                    if nifty is not None and day0 in nifty.index and day1 in nifty.index:
                        r[f"nifty_{h}m_pct"] = (nifty["Close"].loc[day1] / nifty["Open"].loc[day0] - 1) * 100
            if e + 2 < len(m) and m["done"].iat[e + 2]:
                r["worst_drop_3m_pct"] = (m["Low"].iloc[e:e + 3].min() / entry - 1) * 100
        out.append({k: (round(float(v), 2) if k not in ("symbol", "name", "signal_month") else v) for k, v in r.items()})
    return out


BASE = ["symbol", "name", "signal_month", "close", "ema5_low", "distance_pct", "rsi2",
        "prev_month_low", "prev_month_ema5_low", "entry"]
LATEST_COLS = BASE + ["price_now", "change_pct"]
PAST_COLS = BASE + [f"{p}_{h}m_pct" for h in HOLD for p in ("ret", "nifty")] + ["worst_drop_3m_pct"]


def _head(ws, row):
    for c in ws[row]:
        c.fill = PatternFill("solid", fgColor="1F3864")
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", wrap_text=True)


def _table(wb, title, df, cols):
    ws = wb.create_sheet(title)
    ws.append([c.replace("_", " ").title() for c in cols])
    _head(ws, 1)
    for row in df.reindex(columns=cols).itertuples(index=False):
        ws.append([None if pd.isna(v) else (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v) for v in row])
        for cell, col in zip(ws[ws.max_row], cols):
            cell.font = Font(name="Arial", size=10)
            if col == "signal_month":
                cell.number_format = "mmm-yy"
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = 32 if c == "name" else 13
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions


def write_excel(df, last_month, path):
    wb = Workbook()
    wb.remove(wb.active)
    latest = df[df["signal_month"] == last_month].sort_values("rsi2") if len(df) else df
    past = df[df["signal_month"] < last_month].sort_values("signal_month", ascending=False) if len(df) else df
    _table(wb, "Latest Month", latest, LATEST_COLS)
    _table(wb, "Past Signals", past, PAST_COLS)
    ws = wb.create_sheet("Summary")
    ws.append([f"Signal month {last_month:%b-%Y} | Past results: buy next month's open, hold 1/3/6 months, 0.15% cost"])
    ws.append(["Holding", "Signals", "Win Rate", "Avg Return %", "Median %", "Avg Nifty %", "Profit Factor"])
    _head(ws, 2)
    n = max(len(past) + 1, 2)
    for r, h in enumerate(HOLD, start=3):
        a, b = (get_column_letter(PAST_COLS.index(f"{p}_{h}m_pct") + 1) for p in ("ret", "nifty"))
        x, y = f"'Past Signals'!{a}2:{a}{n}", f"'Past Signals'!{b}2:{b}{n}"
        ws.append([f"{h} month", f"=COUNT({x})", f'=IFERROR(COUNTIF({x},">0")/B{r},"-")',
                   f'=IFERROR(AVERAGE({x}),"-")', f'=IFERROR(MEDIAN({x}),"-")', f'=IFERROR(AVERAGE({y}),"-")',
                   f'=IFERROR(SUMIF({x},">0")/-SUMIF({x},"<0"),"-")'])
        for c in ws[r]:
            c.font = Font(name="Arial", size=10)
            c.number_format = "0.00"
        ws[f"B{r}"].number_format, ws[f"C{r}"].number_format = "0", "0.0%"
    for col in "ABCDEFG":
        ws.column_dimensions[col].width = 15
    wb.move_sheet("Summary", offset=-2)
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--use-cache", action="store_true")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    today = pd.Timestamp(date.today())

    uni = load_universe()
    if args.demo:
        uni = uni.sample(200, random_state=1)
    names = dict(zip(uni["ticker"], uni["name"]))
    tickers = list(uni["ticker"]) + [C.BENCHMARK]
    if args.demo:
        from scanner.demo_data import make_demo_prices
        prices = make_demo_prices(tickers, bars=2500)
    else:
        C.HISTORY_DAYS = HISTORY_DAYS
        C.CACHE_DIR = C.DATA_DIR / "cache" / "monthly"      # separate from the daily cache
        prices = download_prices(tickers, use_cache=args.use_cache)
    if not prices:
        raise SystemExit("No price data - check internet / Yahoo rate limit and try again")

    bench = prices.pop(C.BENCHMARK, None)
    nifty = None if bench is None else to_monthly(bench, today)
    last_month = today.normalize().replace(day=1) - pd.DateOffset(months=1)

    rows = []
    for t, d in tqdm(prices.items(), desc="Scanning monthly", unit="stk"):
        rows += rows_for(t.replace(".NS", ""), names.get(t, t), to_monthly(d, today), nifty)
    df = pd.DataFrame(rows, columns=None if rows else PAST_COLS)

    C.OUTPUT_DIR.mkdir(exist_ok=True)
    path = C.OUTPUT_DIR / f"monthly_scan_{today:%Y%m%d}.xlsx"
    write_excel(df, last_month, path)
    n_new = int((df["signal_month"] == last_month).sum()) if len(df) else 0
    print(f"[done] {n_new} signals in {last_month:%b-%Y}, {len(df) - n_new} past signals -> {path}")


if __name__ == "__main__":
    main()
