"""Portfolio test: fixed capital, fixed amount per trade, first come first served by entry date.
Same-day ties: lowest RSI(2) first. A slot is reused on the day its trade exits."""
import pandas as pd
import config as C


def build_portfolio(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return trades
    start, end = pd.Timestamp(C.PORTFOLIO_START), pd.Timestamp(C.PORTFOLIO_END)
    t = trades[(trades["entry_date"] >= start) & (trades["entry_date"] <= end)].copy()
    t["_rsi"] = t["setup"].str.extract(r"RSI2=([\d.]+)", expand=False).astype(float)
    t = t.sort_values(["entry_date", "_rsi", "symbol"])

    cash, size = C.PORTFOLIO_CAPITAL, C.PORTFOLIO_PER_TRADE
    max_pos = C.PORTFOLIO_CAPITAL // size
    open_pos, taken = [], []
    for day, todays in t.groupby("entry_date", sort=True):
        for p in [p for p in open_pos if p[0] <= day]:        # release closed positions
            cash += size + p[1]
            open_pos.remove(p)
        for idx, r in todays.iterrows():
            if len(open_pos) < max_pos and cash >= size:
                cash -= size
                exit_day = pd.Timestamp.max if r["result"] == "OPEN" else r["exit_date"]
                open_pos.append((exit_day, size * r["return_pct"] / 100))
                taken.append(idx)
    return t.loc[taken].drop(columns="_rsi").reset_index(drop=True)
