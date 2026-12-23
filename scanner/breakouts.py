"""VCP and Bollinger squeeze breakout (long only). Signal at close, entry next open, no look-ahead."""
import numpy as np
import pandas as pd
import config as C


def eps_table(fund: pd.DataFrame) -> dict:
    """symbol -> (public dates, EPS growth acceleration in points)."""
    out = {}
    for sym, g in fund.sort_values("avail").groupby("symbol"):
        gap = g["avail"].diff().dt.days
        accel = g["eps_growth_pct"].diff().where(gap <= 130)      # consecutive quarters only
        out[sym] = (g["avail"].values, accel.values)
    return out


def _accel_on(eps, sym, day):
    if sym not in eps:
        return np.nan
    dates, acc = eps[sym]
    k = np.searchsorted(dates, np.datetime64(day), side="right") - 1
    if k < 0 or (day - pd.Timestamp(dates[k])).days > 135:        # stale results
        return np.nan
    return acc[k]


def _base_filter(d, rs, mkt, min_rs, vol_mult):
    return (mkt.reindex(d.index, method="ffill").fillna(False).astype(bool)
            & (d["Close"] > d["SMA50"]) & (d["SMA50"] > d["SMA200"])
            & (d["TURN20"] >= C.MIN_AVG_TURNOVER) & (d["Close"] >= C.MIN_PRICE)
            & (rs.reindex(d.index) >= min_rs)
            & (d["Volume"] >= vol_mult * d["VOL20"].shift(1)))


def _vcp_pattern(t, high, low, close, ema, pivots):
    """Return (breakout level, contraction depths) if bar t breaks out of a VCP, else None."""
    k = C.VCP_PIVOT_BARS
    start = max(0, t - C.VCP_BASE_LOOKBACK)
    base = start + int(np.argmax(high[start:t]))
    ph = pivots[(pivots >= base) & (pivots <= t - k - 1)]          # confirmed, >= 3 candles after it
    if len(ph) == 0:
        return None
    h = int(ph[-1])
    level = high[h]
    if not (close[t] > level and close[h + 1:t].max() <= level):   # first close above the swing high
        return None
    if (close[h + 1:t] < ema[h + 1:t]).sum() > 1:
        return None
    points = [base] + [int(p) for p in ph if p > base]
    depths = []
    for a, b in zip(points[:-1], points[1:]):
        dp = (high[a] - low[a:b + 1].min()) / high[a]
        if dp >= C.VCP_MIN_SWING:
            depths.append(dp)
    depths.append((level - low[h + 1:t].min()) / level)
    if not 1 <= len(depths) <= C.VCP_MAX_CONTRACTIONS:
        return None
    if depths[0] > C.VCP_MAX_FIRST_DEPTH or depths[-1] > C.VCP_MAX_FINAL_DEPTH:
        return None
    if any(y >= x for x, y in zip(depths[:-1], depths[1:])):
        return None
    return level, depths


def vcp_signals(sym, d, rs, mkt, eps, scan_start) -> dict:
    """bar index -> dict(level, note)"""
    base = _base_filter(d, rs, mkt, C.VCP_MIN_RS + 0.5, C.VCP_VOL_MULT) \
        & (d["SMA200"] > d["SMA200"].shift(21)) & (d.index >= scan_start)
    if not base.any():
        return {}
    high, low, close, ema = (d[c].values for c in ["High", "Low", "Close", "EMA20"])
    k = C.VCP_PIVOT_BARS
    pivots = np.flatnonzero((d["High"] == d["High"].rolling(2 * k + 1, center=True).max()).values)
    out = {}
    for t in np.flatnonzero(base.values):
        acc = _accel_on(eps, sym, d.index[t])
        if not acc > C.VCP_EPS_ACCEL:
            continue
        res = _vcp_pattern(t, high, low, close, ema, pivots)
        if res:
            level, depths = res
            path = " > ".join(f"{x * 100:.0f}%" for x in depths)
            out[int(t)] = dict(level=level, note=f"Contractions {path}; EPS accel {acc:.0f}")
    return out


def bb_signals(d, rs, mkt, scan_start) -> dict:
    mid = d["Close"].rolling(C.BB_LEN).mean()
    sd = d["Close"].rolling(C.BB_LEN).std(ddof=0)
    upper, width = mid + C.BB_SD * sd, 2 * C.BB_SD * sd / mid
    squeeze = width.rolling(C.BB_RANK_LOOKBACK).rank(pct=True) <= C.BB_SQUEEZE_PCT
    recent = squeeze.astype(float).shift(1).rolling(C.BB_SQUEEZE_RECENT).max() == 1
    sig = _base_filter(d, rs, mkt, C.BB_MIN_RS, C.BB_VOL_MULT) & recent & (d["Close"] > upper) \
        & (d.index >= scan_start)
    return {int(t): dict(level=mid.iat[t], note=f"Squeeze breakout; middle band {mid.iat[t]:.2f}")
            for t in np.flatnonzero(sig.values)}


def _simulate(strat, d, t, level, mid):
    n, e = len(d), t + 1
    O, H, L, Cl = (d[c].values for c in ["Open", "High", "Low", "Close"])
    entry = O[e]
    if strat == "VCP":
        if entry > level * (1 + C.VCP_MAX_GAP):
            return None
        stop, target = entry * (1 - C.VCP_STOP), entry * (1 + C.VCP_TARGET)
    else:
        stop, target = level, np.nan
        if not 0 < (entry - stop) / entry <= C.BB_MAX_RISK:
            return None
    for j in range(e, n):
        if L[j] <= stop:
            return e, entry, stop, target, j, (stop if j == e else min(stop, O[j])), "STOP"
        if H[j] >= target:                                     # always False when target is nan
            return e, entry, stop, target, j, (target if j == e else max(target, O[j])), "TARGET"
        if strat == "VCP" and j - e >= C.VCP_DAYS:
            return e, entry, stop, target, j, Cl[j], "TIME"
        if strat == "BB Squeeze" and Cl[j] < mid[j]:
            return e, entry, stop, target, j, Cl[j], "Close<middle band"
    return e, entry, stop, target, n - 1, Cl[n - 1], "OPEN"


def scan_breakouts(sym, name, d, rs, mkt, scan_start, eps) -> tuple:
    trades, latest = [], []
    mid = d["Close"].rolling(C.BB_LEN).mean().values
    last = len(d) - 1
    for strat, sigs in (("VCP", vcp_signals(sym, d, rs, mkt, eps, scan_start)),
                        ("BB Squeeze", bb_signals(d, rs, mkt, scan_start))):
        free_after = -1
        for t in sorted(sigs):
            if t <= free_after:
                continue
            s = sigs[t]
            common = {"strategy": strat, "symbol": sym, "name": name, "signal_date": d.index[t],
                      "rs_rating": float(rs.reindex([d.index[t]]).iat[0]), "setup": s["note"]}
            if t == last:
                max_buy = s["level"] * (1 + C.VCP_MAX_GAP) if strat == "VCP" else s["level"] / (1 - C.BB_MAX_RISK)
                latest.append({**common, "close": round(float(d["Close"].iat[t]), 2),
                               "max_buy_price": round(float(max_buy), 2)})
                continue
            res = _simulate(strat, d, t, s["level"], mid)
            if res is None:
                continue
            e, entry, stop, target, j, px, reason = res
            free_after = j if reason != "OPEN" else last
            ret = px / entry - 1 - C.ROUND_TRIP_COST
            trades.append({**common, "entry_date": d.index[e], "entry": round(float(entry), 2),
                           "stop": round(float(stop), 2),
                           "target": None if np.isnan(target) else round(float(target), 2),
                           "exit_date": d.index[j], "exit": round(float(px), 2), "exit_reason": reason,
                           "days_held": int(j - e), "return_pct": round(float(ret) * 100, 2),
                           "result": "OPEN" if reason == "OPEN" else ("WIN" if ret > 0 else "LOSS")})
    return trades, latest
