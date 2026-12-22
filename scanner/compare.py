"""Re-run the same signals with different stop / RSI levels and compare them on two halves of the window."""
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from tqdm import tqdm

import config as C
from scanner.strategies import scan_symbol
from scanner.portfolio import build_portfolio


def _pf(pnl: pd.Series):
    loss = -pnl[pnl <= 0].sum()
    return round(float(pnl[pnl > 0].sum() / loss), 2) if loss > 0 else None


def run_compare(frames: list, mkt, scan_start, last_date) -> pd.DataFrame:
    """frames = [(symbol, name, indicator_frame, rs_series), ...]"""
    saved = (C.RSI2_ENTRY_BELOW, C.RSI2_STOP_PCT, C.PORTFOLIO_START, C.PORTFOLIO_END)
    C.PORTFOLIO_START, C.PORTFOLIO_END = str(scan_start.date()), str(last_date.date())
    mid = scan_start + (last_date - scan_start) / 2
    rows = []
    try:
        for rsi in C.COMPARE_RSI:
            for stop in C.COMPARE_STOPS:
                C.RSI2_ENTRY_BELOW, C.RSI2_STOP_PCT = rsi, stop
                trades = []
                for sym, name, d, rs in tqdm(frames, desc=f"RSI<{rsi} stop {stop:.0%}", unit="stk"):
                    trades += scan_symbol(sym, name, d, rs, mkt, scan_start)[0]
                t = pd.DataFrame(trades)
                if t.empty:
                    continue
                pf = build_portfolio(t)
                pf = pf[pf["result"] != "OPEN"]
                pnl = pf["return_pct"] / 100 * C.PORTFOLIO_PER_TRADE
                old, new = pnl[pf["entry_date"] < mid], pnl[pf["entry_date"] >= mid]
                closed = t[t["result"] != "OPEN"]
                equity = pnl.loc[pf.sort_values("exit_date").index].cumsum()
                rows.append({
                    "RSI2 below": rsi, "Stop %": round(stop * 100), "All trades": len(closed),
                    "All PF": _pf(closed["return_pct"]), "Portfolio trades": len(pnl),
                    "Win %": round(float((pnl > 0).mean() * 100), 1), "Net P&L Rs": round(float(pnl.sum())),
                    "Max drawdown Rs": round(float((equity - equity.cummax().clip(lower=0)).min())),
                    "PF full": _pf(pnl), "PF 1st half": _pf(old), "PF 2nd half": _pf(new)})
    finally:
        C.RSI2_ENTRY_BELOW, C.RSI2_STOP_PCT, C.PORTFOLIO_START, C.PORTFOLIO_END = saved
    out = pd.DataFrame(rows)
    if len(out):
        ok = (out["PF 1st half"].fillna(0) >= 1.3) & (out["PF 2nd half"].fillna(0) >= 1.3)
        out["Verdict"] = ok.map({True: "PASS - paper trade", False: "FAIL"})
    return out


def add_compare_sheet(path, table: pd.DataFrame, scan_start, last_date):
    wb = load_workbook(path)
    ws = wb.create_sheet("Compare", 0)
    ws.append([f"{scan_start:%d-%b-%Y} to {last_date:%d-%b-%Y} | Rs {C.PORTFOLIO_CAPITAL:,} capital, "
               f"Rs {C.PORTFOLIO_PER_TRADE:,} per trade"])
    ws.append(["PASS = portfolio profit factor at least 1.3 in BOTH halves. If nothing passes, do not trade it."])
    ws.append([])
    ws.append(list(table.columns))
    for row in table.astype(object).where(table.notna(), None).values.tolist():
        ws.append(row)
    for row in ws.iter_rows():
        for c in row:
            c.font = Font(name="Arial", size=10, bold=c.row in (1, 4))
    for c in ws[4]:
        c.fill = PatternFill("solid", fgColor="1F3864")
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", wrap_text=True)
    for i, col in enumerate("ABCDEFGHIJKL"):
        ws.column_dimensions[col].width = 20 if col == "L" else 13
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
