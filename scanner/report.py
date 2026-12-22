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
    for r, strat in enumerate(["RSI2 Dip"], start=5):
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
        f"- RS rating computed from prices (not in uploaded CSVs): RSI2 needs >= {C.RSI2_MIN_RS}; entry when RSI(2) < {C.RSI2_ENTRY_BELOW}.",
        f"- Round-trip cost {C.ROUND_TRIP_COST*100:.2f}% deducted from every trade. WIN = net return > 0.",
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


PF_COLS = ["symbol", "name", "signal_date", "entry_date", "exit_date", "entry", "exit", "exit_reason",
           "return_pct", "amount", "pnl_rs", "status"]


def _portfolio_sheets(wb, pf):
    p = pf.reindex(columns=PF_COLS).copy()
    p["amount"] = C.PORTFOLIO_PER_TRADE
    p["status"] = ["OPEN" if x == "OPEN" else "CLOSED" for x in pf.get("result", [])]
    n = len(p)
    p["pnl_rs"] = [f"=ROUND(J{i}*I{i}/100,2)" for i in range(2, n + 2)]
    _sheet(wb, "Portfolio Trades", p, PF_COLS)

    ws = wb.create_sheet("Portfolio 1L", 0)
    last = max(n + 1, 2)
    col = lambda x: f"'Portfolio Trades'!${x}$2:${x}${last}"
    E, K, L = col("E"), col("K"), col("L")
    ws.append([f"Test: capital Rs {C.PORTFOLIO_CAPITAL:,}, Rs {C.PORTFOLIO_PER_TRADE:,} per trade, "
               f"entries {C.PORTFOLIO_START} to {C.PORTFOLIO_END}"])
    ws.append(["Closed trades are booked in their exit month. Open trades are shown separately (not booked)."])
    ws.append([])
    ws.append(["Month", "Closed Trades", "Wins", "Losses", "Gross Profit", "Gross Loss", "Net P&L",
               "Profit Factor", "Capital at Month End"])
    months = pd.date_range(C.PORTFOLIO_START, C.PORTFOLIO_END, freq="MS")
    r = 5
    for m in months:
        ws[f"A{r}"] = m.to_pydatetime()
        ws[f"A{r}"].number_format = "mmm-yy"
        crit = f'{L},"CLOSED",{E},">="&A{r},{E},"<"&EDATE(A{r},1)'
        ws[f"C{r}"] = f'=COUNTIFS({crit},{K},">0")'
        ws[f"D{r}"] = f'=COUNTIFS({crit},{K},"<=0")'
        ws[f"B{r}"] = f"=C{r}+D{r}"
        ws[f"E{r}"] = f'=SUMIFS({K},{crit},{K},">0")'
        ws[f"F{r}"] = f'=SUMIFS({K},{crit},{K},"<=0")'
        ws[f"G{r}"] = f"=E{r}+F{r}"
        ws[f"H{r}"] = f'=IFERROR(E{r}/ABS(F{r}),"-")'
        prev = str(C.PORTFOLIO_CAPITAL) if r == 5 else f"I{r-1}"
        ws[f"I{r}"] = f"={prev}+G{r}"
        r += 1
    end = r - 1
    ws[f"A{r}"] = "TOTAL"
    for c in "BCDEFG":
        ws[f"{c}{r}"] = f"=SUM({c}5:{c}{end})"
    ws[f"H{r}"] = f'=IFERROR(E{r}/ABS(F{r}),"-")'
    ws[f"I{r}"] = f"=I{end}"
    total = r
    for k, (label, formula, fmt) in enumerate([
            ("Win rate", f"=IFERROR(C{total}/B{total},0)", "0.0%"),
            ("Return on capital", f"=G{total}/{C.PORTFOLIO_CAPITAL}", "0.0%"),
            ("Open trades", f'=COUNTIFS({L},"OPEN")', "0"),
            ("Open P&L (unrealised)", f'=SUMIFS({K},{L},"OPEN")', "#,##0;-#,##0")], start=total + 2):
        ws[f"A{k}"], ws[f"B{k}"] = label, formula
        ws[f"B{k}"].number_format = fmt
    for row in ws.iter_rows(min_row=3):
        for c in row:
            c.font = Font(name=FONT, size=10, bold=(c.row == total))
    for row in ws.iter_rows(min_row=5, max_row=total, min_col=5, max_col=9):
        for c in row:
            c.number_format = "0.00" if c.column == 8 else "#,##0;-#,##0"
    for c in ws[4]:
        c.fill, c.font = HDR_FILL, HDR_FONT
        c.alignment = Alignment(horizontal="center", wrap_text=True)
    ws["A1"].font = Font(name=FONT, bold=True, size=12)
    ws["A2"].font = Font(name=FONT, italic=True, size=9)
    ws.column_dimensions["A"].width = 22
    for c in "BCDEFGHI":
        ws.column_dimensions[c].width = 15


def write_excel(trades, latest, rs_table, portfolio, path):
    wb = Workbook(); wb.remove(wb.active)
    trades = trades.sort_values(["strategy", "signal_date"]).reset_index(drop=True) if len(trades) else trades
    _sheet(wb, "Latest Signals", latest, LATEST_COLS)
    _sheet(wb, "Trades", trades, TRADE_COLS)
    _sheet(wb, "RS Rating", rs_table, list(rs_table.columns))
    _summary(wb, len(trades))
    _portfolio_sheets(wb, portfolio)
    wb.calculation.fullCalcOnLoad = True
    wb.save(path)
    return path
