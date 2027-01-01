"""Build a text message and an Excel report for one scanner from its saved output.
Usage: python tools/make_report.py <key>      e.g. killer_wave, bb_trap, bb_vcp, bb_blast, rsi2, monthly
Writes output/<key>/<key>_message.txt and output/<key>/<key>_report.xlsx
Columns are matched by name (case and spaces ignored). Missing columns are printed as a warning."""
import glob
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SPECS = {
    "rsi2": dict(name="RSI2 Daily Swing", pattern="output/rsi2/*.xlsx", sheet="Last 4 Days",
                 window="last 4 trading days", only_action="BUY", cols=[
                     ("Symbol", ["symbol"]), ("Name", ["name", "stock name"]),
                     ("Signal Date", ["signal date"]), ("Entry", ["entry", "last close", "close"]),
                     ("RSI(2)", ["rsi2 at signal", "rsi2"])]),
    "monthly": dict(name="Monthly Scan", pattern="output/monthly/*.xlsx", sheet="Latest Month",
                    window="latest completed month", cols=[
                        ("Symbol", ["symbol"]), ("Name", ["name"]), ("Signal Month", ["signal month"]),
                        ("Close", ["close"]), ("Distance %", ["distance pct", "distance"]),
                        ("RSI(2)", ["rsi2"])]),
    "killer_wave": dict(name="Killer Wave", pattern="output/killer_wave/*.xlsx", sheet="Last_2_Days",
                        window="last 2 trading days", cols=[
                            ("Symbol", ["symbol"]), ("Stock Name", ["stock name", "name"]),
                            ("Date", ["date"]), ("Time", ["time"]),
                            ("Entry Price", ["entry price", "entry", "close"]),
                            ("Strategy", ["strategy"]), ("Source Sheet", ["source sheet", "source_sheet"])]),
    "bb_trap": dict(name="BB Trap", pattern="output/bb_trap/*.xlsx", sheet="Last_2_Days",
                    window="last 2 trading days", cols=[
                        ("Symbol", ["symbol"]), ("Stock Name", ["stock name", "name"]),
                        ("Category", ["category"]), ("Entry Date Time", ["entry date time", "entry_date_time"]),
                        ("Entry Price", ["entry price", "entry", "close"]),
                        ("Source Sheet", ["source sheet", "source_sheet"])]),
    "bb_vcp": dict(name="BB VCP", pattern="output/bb_vcp/*.xlsx", sheet="Last_7_Days",
                   window="last 7 trading days", cols=[
                       ("Symbol", ["symbol"]), ("Stock Name", ["stock name", "name"]),
                       ("Entry Date", ["entry date"]), ("Entry Close", ["entry close", "close"]),
                       ("EPS Growth %", ["eps growth %", "eps growth"]),
                       ("Sales Growth %", ["sales growth %", "sales growth"])]),
    "bb_blast": dict(name="BB Blast", pattern="output/bb_blast/*.csv", sheet=None,
                     window="last 3 months", cols=[
                         ("Symbol", ["symbol"]), ("Breakout Month", ["breakout_month", "breakout month", "breakout date", "breakout_date"]),
                         ("Previous Close", ["previous close", "prev close", "previous_close"]),
                         ("Sales Growth %", ["sales growth", "sales_growth"]),
                         ("NI Growth %", ["ni growth", "ni_growth", "net income growth"])]),
}


def norm(x):
    return re.sub(r"[^a-z0-9%()]", "", str(x).lower())


def pick_file(pattern, key):
    files = glob.glob(pattern)
    if key == "bb_blast":
        files = [f for f in files if "3" in Path(f).name.upper() and "MONTH" in Path(f).name.upper()] or files
    if not files:
        raise SystemExit(f"[{key}] no file matches {pattern}")
    return max(files, key=lambda f: Path(f).stat().st_mtime)


def read_table(path, sheet):
    if path.endswith(".csv"):
        return pd.read_csv(path)
    raw = pd.read_excel(path, sheet_name=sheet, header=None)
    head = next(i for i in range(min(len(raw), 40))
                if any(norm(v) == "symbol" for v in raw.iloc[i].tolist()))
    df = raw.iloc[head + 1:].copy()
    df.columns = [str(v) for v in raw.iloc[head].tolist()]
    return df.dropna(how="all")


def build(key):
    s = SPECS[key]
    path = pick_file(s["pattern"], key)
    df = read_table(path, s["sheet"])
    headers = {norm(c): c for c in df.columns}
    out_cols, missing = [], []
    for label, aliases in s["cols"]:
        src = next((headers[norm(a)] for a in aliases if norm(a) in headers), None)
        if src is None:
            missing.append(label)
            df[label] = ""
        else:
            df[label] = df[src]
        out_cols.append(label)
    if "only_action" in s:
        act = next((c for c in df.columns if norm(c) == "action"), None)
        if act is not None:
            df = df[df[act].astype(str).str.upper().str.startswith(s["only_action"])]
    df = df[out_cols].dropna(subset=[out_cols[0]])
    df = df[df[out_cols[0]].astype(str).str.strip() != ""]
    if "Breakout Month" in df.columns:
        df["Breakout Month"] = pd.to_datetime(df["Breakout Month"], errors="coerce").dt.strftime("%b-%Y").fillna("")
    if missing:
        print(f"[{key}] WARNING columns not found: {missing}. Available: {list(headers.values())}")

    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    outdir = Path("output") / key
    outdir.mkdir(parents=True, exist_ok=True)
    lines = [f"{s['name']} scan {now:%d %b %Y %H:%M} IST",
             f"Signals in {s['window']}: {len(df)}"]
    if len(df):
        lines.append(" | ".join(out_cols))
        for _, r in df.iterrows():
            lines.append(" | ".join("" if pd.isna(v) else str(v) for v in r.tolist()))
    else:
        lines.append("No signals in this window.")
    text = "\n".join(lines) + "\n"
    (outdir / f"{key}_message.txt").write_text(text, encoding="utf-8")

    wb = Workbook()
    ws = wb.active
    ws.title = "Signals"
    ws.append(out_cols)
    for c in ws[1]:
        c.fill = PatternFill("solid", fgColor="1F3864")
        c.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        c.alignment = Alignment(horizontal="center", wrap_text=True)
    for row in df.itertuples(index=False):
        ws.append([None if pd.isna(v) else (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v) for v in row])
    for i, c in enumerate(out_cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(34, len(c) + 4))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(outdir / f"{key}_report.xlsx")
    print(f"[{key}] {len(df)} signals from {path} -> {outdir}")


if __name__ == "__main__":
    build(sys.argv[1])
