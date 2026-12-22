"""Excel report for paper trading: 'Last 4 Days' and 'Last 6 Months'."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import config as C

HDR_FILL = PatternFill("solid", fgColor="1F3864")
NEW_FILL = PatternFill("solid", fgColor="E2EFDA")
DATE_COLS = {"signal_date", "entry_date", "exit_date"}

RECENT_COLS = ["action", "symbol", "name", "signal_date", "rsi2_at_signal", "rs_rating", "entry_date", "entry",
               "qty", "stop", "exit_date", "exit", "exit_reason", "days_held", "return_pct",
               "last_close", "sma5", "rsi2_now"]
HISTORY_COLS = ["symbol", "name", "signal_date", "entry_date", "entry", "stop", "exit_date", "exit",
                "exit_reason", "days_held", "return_pct", "result", "rs_rating", "rsi2_at_signal"]


def _sheet(wb, title, notes, df, cols):
    ws = wb.create_sheet(title)
    for n in notes:
        ws.append([n])
        ws.cell(ws.max_row, 1).font = Font(name="Arial", size=10, bold=ws.max_row == 1)
    head = len(notes) + 1
    ws.append([c.replace("_", " ").title() for c in cols])
    for c in ws[head]:
        c.fill = HDR_FILL
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", wrap_text=True)
    for row in df.reindex(columns=cols).itertuples(index=False):
        ws.append([None if pd.isna(v) else (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v) for v in row])
        for cell, col in zip(ws[ws.max_row], cols):
            cell.font = Font(name="Arial", size=10)
            if col in DATE_COLS:
                cell.number_format = "dd-mmm-yy"
            if str(row[0]).startswith("BUY"):
                cell.fill = NEW_FILL
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = 30 if c in ("name", "action") else 13
    ws.freeze_panes = f"C{head + 1}"
    ws.auto_filter.ref = f"A{head}:{get_column_letter(len(cols))}{ws.max_row}"


def write_excel(recent, history, market_on, as_of, path):
    wb = Workbook()
    wb.remove(wb.active)
    state = "ON - new entries allowed" if market_on else "OFF - take NO new entries"
    _sheet(wb, "Last 4 Days", [
        f"Data as of {as_of:%d-%b-%Y} | Nifty {C.MARKET_MA_PERIOD} DMA filter: {state}",
        f"Rs {C.PER_TRADE:,} per trade, max {C.MAX_POSITIONS} open. If more BUY rows than free slots, take from the top (lowest RSI2).",
        f"Exit at close when: close > 5 DMA, or RSI2 > {C.RSI2_EXIT_ABOVE}, or {C.RSI2_TIME_STOP_DAYS} trading days after entry. "
        f"Stop: {C.RSI2_STOP_PCT:.0%} below your entry price.",
    ], recent, RECENT_COLS)
    _sheet(wb, "Last 6 Months", ["Simulated trades. Return % is after costs. OPEN rows are marked at the last close."],
           history, HISTORY_COLS)
    wb.save(path)
    return path
