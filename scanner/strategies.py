"""Step 6 - RSI(2) signal rules + trade simulation (long only)."""
import numpy as np
import pandas as pd
import config as C


# ---------------------------------------------------------------- shared filters
def _common(d: pd.DataFrame, rs: pd.Series, mkt: pd.Series, min_rs: float, max_dist: float) -> pd.Series:
    return (
        mkt.reindex(d.index, method="ffill").fillna(False).astype(bool)
        & (d["Close"] > d["SMA50"]) & (d["SMA50"] > d["SMA200"])
        & (d["Close"] >= (1 - max_dist) * d["HH252"])
        & (d["TURN20"] >= C.MIN_AVG_TURNOVER)
        & (d["Close"] >= C.MIN_PRICE)
        & (rs.reindex(d.index) >= min_rs)
    )


# ---------------------------------------------------------------- Strategy 1: RSI(2)
def rsi2_signals(d, rs, mkt) -> pd.DataFrame:
    base = _common(d, rs, mkt, C.RSI2_MIN_RS, C.RSI2_MAX_DIST_FROM_HIGH) & (d["Close"] > d["SMA200"])
    out = pd.DataFrame(index=d.index)
    out["signal"] = base & (d["RSI2"] < C.RSI2_ENTRY_BELOW)
    out["note"] = "RSI2=" + d["RSI2"].round(1).astype(str)
    return out


def rsi2_simulate(d: pd.DataFrame, i: int):
    """Signal at close of bar i -> buy next open. Exit: close>SMA5 | RSI2>70 | 7 days | 8% stop."""
    n = len(d)
    if i + 1 >= n:
        return None
    O, L, Cl = d["Open"].values, d["Low"].values, d["Close"].values
    sma5, rsi = d["SMA5"].values, d["RSI2"].values
    e = i + 1
    entry = O[e]
    stop = entry * (1 - C.RSI2_STOP_PCT)
    target = np.nan
    for j in range(e, n):
        held = j - e
        if L[j] <= stop:
            px = stop if j == e else min(stop, O[j]); reason = "STOP"; break
        if Cl[j] > sma5[j]:
            px = Cl[j]; reason = "Close>SMA5"; break
        if rsi[j] > C.RSI2_EXIT_ABOVE:
            px = Cl[j]; reason = "RSI2>70"; break
        if held >= C.RSI2_TIME_STOP_DAYS:
            px = Cl[j]; reason = "TIME"; break
    else:
        j, px, reason = n - 1, Cl[n - 1], "OPEN"
    return dict(entry_idx=e, entry=entry, init_stop=entry * (1 - C.RSI2_STOP_PCT), init_risk=entry * C.RSI2_STOP_PCT,
                target=target, exit_idx=j, exit=px, reason=reason)


# ---------------------------------------------------------------- runner
def scan_symbol(sym, name, d, rs, mkt, scan_start) -> tuple:
    """Return (trades list, latest-signal list) for one symbol."""
    trades, latest = [], []
    last_idx = len(d) - 1
    for strat, sigf, simf in (("RSI2 Dip", rsi2_signals, rsi2_simulate),):
        sig = sigf(d, rs, mkt)
        idxs = np.flatnonzero(sig["signal"].fillna(False).values & (d.index >= scan_start))
        free_after = -1                                   # one open position per symbol/strategy
        for i in idxs:
            if i <= free_after:
                continue
            if i == last_idx:                             # fresh signal: plan for next session
                latest.append(_plan(strat, sym, name, d, i, sig, rs))
                continue
            res = simf(d, i)
            if res is None:
                continue
            free_after = res["exit_idx"] if res["reason"] != "OPEN" else last_idx
            trades.append(_trade_row(strat, sym, name, d, i, res, sig, rs))
    return trades, latest


def _trade_row(strat, sym, name, d, i, r, sig, rs):
    ret = r["exit"] / r["entry"] - 1 - C.ROUND_TRIP_COST
    r_mult = (r["exit"] - r["entry"] - C.ROUND_TRIP_COST * r["entry"]) / r["init_risk"]
    return {
        "strategy": strat, "symbol": sym, "name": name,
        "signal_date": d.index[i], "entry_date": d.index[r["entry_idx"]],
        "entry": round(r["entry"], 2), "stop": round(r["init_stop"], 2),
        "target": None if np.isnan(r["target"]) else round(r["target"], 2),
        "exit_date": d.index[r["exit_idx"]], "exit": round(r["exit"], 2), "exit_reason": r["reason"],
        "days_held": int(r["exit_idx"] - r["entry_idx"]), "return_pct": round(ret * 100, 2),
        "r_multiple": round(r_mult, 2),
        "result": "OPEN" if r["reason"] == "OPEN" else ("WIN" if ret > 0 else "LOSS"),
        "rs_rating": float(rs.reindex([d.index[i]]).iat[0]),
        "setup": sig["note"].iat[i],
    }


def _plan(strat, sym, name, d, i, sig, rs):
    close = d["Close"].iat[i]
    stop = close * (1 - C.RSI2_STOP_PCT)
    shares = int(C.CAPITAL * C.RISK_PER_TRADE // (close - stop))
    return {
        "strategy": strat, "symbol": sym, "name": name, "signal_date": d.index[i], "close": round(close, 2),
        "entry_ref": round(close, 2), "stop": round(stop, 2), "target": None,
        "risk_pct": round(C.RSI2_STOP_PCT * 100, 2), "shares_1pct_risk": shares,
        "rs_rating": float(rs.reindex([d.index[i]]).iat[0]), "setup": sig["note"].iat[i],
        "plan": "Buy next open | exit close>SMA5 / RSI2>70 / 7 days",
    }
