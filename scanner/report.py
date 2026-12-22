"""Step 7 - Excel report (Summary uses live formulas over the Trades sheet)."""
from datetime import date
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import config as C

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
BODY = Font(name=FONT, size=10)
DATE_COLS = {"signal_date", "entry_date", "exit_date"}

TRADE_COLS = ["strategy", "symbol", "name", "signal_date", "entry_date", "entry", "stop", "target", "exit_date",
              "exit", "exit_reason", "days_held", "return_pct", "r_multiple", "result", "rs_rating", "setup",
              "fund_period", "eps_growth_pct", "sales_growth_pct"]
LATEST_COLS = ["strategy", "symbol", "name", "signal_date", "close", "entry_ref", "stop", "target", "risk_pct",
               "shares_1pct_risk", "rs_rating", "setup", "plan", "fund_period", "eps_growth_pct", "sales_growth_pct"]


def _sheet(wb, title, df, cols):
    ws = wb.create_sheet(title)
    ws.append([c.replace("_", " ").title() for c in cols])
    for c in ws[1]:
        c.fill, c.font = HDR_FILL, HDR_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in df.reindex(columns=cols).itertuples(index=False):
        ws.append([None if pd.isna(v) else (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v) for v in row])
    for r in ws.iter_rows(min_row=2):
        for cell in r:
            cell.font = BODY
            if cols[cell.column - 1] in DATE_COLS:
                cell.number_format = "dd-mmm-yy"
    for i, c in enumerate(cols, 1):
        w = max([len(str(c))] + [len(str(x)) for x in df[c].head(200)] if c in df else [12])
        ws.column_dimensions[get_column_letter(i)].width = min(max(w + 2, 11), 48)
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def _summary(wb, n_rows):
    ws = wb.create_sheet("Summary", 0)
    ws["A1"] = f"Swing Scanner - last {C.SCAN_MONTHS} months (generated {date.today():%d-%b-%Y})"
    ws["A1"].font = Font(name=FONT, bold=True, size=13)
    ws["A2"] = ("Stats are live formulas over the Trades sheet. Closed trades only (OPEN excluded). "
                "Unlimited capital, one position per stock per strategy, costs included.")
    ws["A2"].font = Font(name=FONT, italic=True, size=9)
    heads = ["Strategy", "Closed Trades", "Wins", "Win Rate", "Avg Win %", "Avg Loss %", "Expectancy % / trade",
             "Avg R", "Profit Factor", "Avg Days Held", "Open Trades"]
    ws.append([]); ws.append(heads)
    for c in ws[4]:
        c.fill, c.font = HDR_FILL, HDR_FONT
        c.alignment = Alignment(horizontal="center", wrap_text=True)
    T = f"Trades!$%s$2:$%s${max(n_rows + 1, 2)}"
    A, M, N, O, L = (T % (x, x) for x in "AMNOL")
    for r, strat in enumerate(["RSI2 Dip", "EMA20 Bounce"], start=5):
        ws[f"A{r}"] = strat
        ws[f"C{r}"] = f'=COUNTIFS({A},$A{r},{O},"WIN")'
        ws[f"B{r}"] = f'=C{r}+COUNTIFS({A},$A{r},{O},"LOSS")'
        ws[f"D{r}"] = f"=IFERROR(C{r}/B{r},0)"
        ws[f"E{r}"] = f'=IFERROR(AVERAGEIFS({M},{A},$A{r},{O},"WIN"),0)'
        ws[f"F{r}"] = f'=IFERROR(AVERAGEIFS({M},{A},$A{r},{O},"LOSS"),0)'
        ws[f"G{r}"] = f"=D{r}*E{r}+(1-D{r})*F{r}"
        ws[f"H{r}"] = f'=IFERROR(AVERAGEIFS({N},{A},$A{r},{O},"<>OPEN"),0)'
        ws[f"I{r}"] = f'=IFERROR(SUMIFS({M},{A},$A{r},{O},"WIN")/ABS(SUMIFS({M},{A},$A{r},{O},"LOSS")),0)'
        ws[f"J{r}"] = f'=IFERROR(AVERAGEIFS({L},{A},$A{r},{O},"<>OPEN"),0)'
        ws[f"K{r}"] = f'=COUNTIFS({A},$A{r},{O},"OPEN")'
        for col in "ABCDEFGHIJK":
            ws[f"{col}{r}"].font = BODY
        ws[f"D{r}"].number_format = "0.0%"
        for col in "EFG":
            ws[f"{col}{r}"].number_format = "0.00"
        for col in "HI":
            ws[f"{col}{r}"].number_format = "0.00"
        ws[f"J{r}"].number_format = "0.0"
    notes = [
        "Assumptions (edit in config.py):",
        f"- Market filter: Nifty above {C.MARKET_MA_PERIOD} {C.MARKET_MA_TYPE} = {C.USE_MARKET_FILTER}; liquidity: 20-day turnover >= Rs {C.MIN_AVG_TURNOVER/1e7:.0f} cr.",
        f"- RS rating computed from prices (not in uploaded CSVs): RSI2 needs >= {C.RSI2_MIN_RS}, EMA20 needs >= {C.EMA_MIN_RS}.",
        f"- Round-trip cost {C.ROUND_TRIP_COST*100:.2f}% deducted from every trade. WIN = net return > 0 (break-even stops count as LOSS).",
        "- Earnings dates are not in the data, so trades near results are NOT filtered out.",
        "- Past results do not guarantee future returns. Not financial advice.",
    ]
    for k, t in enumerate(notes, start=9):
        ws[f"A{k}"] = t
        ws[f"A{k}"].font = Font(name=FONT, size=10, bold=(k == 9))
    ws.column_dimensions["A"].width = 18
    for col in "BCDEFGHIJK":
        ws.column_dimensions[col].width = 15
    ws.row_dimensions[4].height = 32


def write_excel(trades, latest, rs_table, path):
    wb = Workbook(); wb.remove(wb.active)
    trades = trades.sort_values(["strategy", "signal_date"]).reset_index(drop=True) if len(trades) else trades
    _sheet(wb, "Latest Signals", latest, LATEST_COLS)
    _sheet(wb, "Trades", trades, TRADE_COLS)
    _sheet(wb, "RS Rating", rs_table, list(rs_table.columns))
    _summary(wb, len(trades))
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return path
