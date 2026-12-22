"""Step 5 - Point-in-time quarterly fundamentals (no look-ahead)."""
import pandas as pd
import config


def load_fundamentals() -> pd.DataFrame:
    f = pd.read_csv(config.FUNDAMENTALS_CSV)
    f["symbol"] = f["symbol"].astype(str).str.upper().str.strip()
    f["period_end"] = pd.to_datetime(f["period"], format="%b-%y") + pd.offsets.MonthEnd(0)
    lag = f["period_end"].dt.month.eq(3).map({True: config.ANNUAL_LAG_DAYS, False: config.Q_LAG_DAYS})
    f["avail"] = f["period_end"] + pd.to_timedelta(lag, unit="D")      # results become public here
    f = f.rename(columns={"eps_change_pct": "eps_growth_pct", "sales_change_pct": "sales_growth_pct"})
    return f[["symbol", "period", "avail", "eps", "eps_growth_pct", "sales_growth_pct"]].sort_values("avail")


def attach_fundamentals(trades: pd.DataFrame, fund: pd.DataFrame) -> pd.DataFrame:
    """For each signal, attach the latest quarter that was public on the signal date."""
    if trades.empty:
        return trades.assign(fund_period=None, eps_growth_pct=None, sales_growth_pct=None)
    t = trades.sort_values("signal_date")
    f = fund.rename(columns={"period": "fund_period"})
    m = pd.merge_asof(t, f[["symbol", "fund_period", "avail", "eps_growth_pct", "sales_growth_pct"]],
                      left_on="signal_date", right_on="avail", by="symbol", direction="backward")
    return m.drop(columns="avail")
