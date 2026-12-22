"""Step 3 - Indicators."""
import numpy as np
import pandas as pd


def rsi_wilder(close: pd.Series, n: int = 2) -> pd.Series:
    d = close.diff()
    up, dn = d.clip(lower=0), (-d).clip(lower=0)
    au = up.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    ad = dn.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = au / ad.replace(0, np.nan)
    rsi = 100 - 100 / (1 + rs)
    return rsi.where(ad != 0, 100.0).where(au.notna())


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    c = d["Close"]
    d["SMA5"] = c.rolling(5).mean()
    d["SMA50"] = c.rolling(50).mean()
    d["SMA200"] = c.rolling(200).mean()
    d["EMA20"] = c.ewm(span=20, adjust=False).mean()
    d["RSI2"] = rsi_wilder(c, 2)
    d["HH252"] = d["High"].rolling(252, min_periods=200).max()
    d["TURN20"] = (c * d["Volume"]).rolling(20).mean()
    d["VOL20"] = d["Volume"].rolling(20).mean()
    return d
