"""Step 1 - Load and clean the stock list."""
import re
import pandas as pd
import config


def _num(x):
    """'10,62,207' -> 1062207.0 ; '36.57%' -> 36.57"""
    try:
        return float(str(x).replace(",", "").replace("%", "").strip())
    except ValueError:
        return float("nan")


def load_universe() -> pd.DataFrame:
    df = pd.read_csv(config.STOCK_LIST_CSV, encoding="utf-8-sig")
    df = df.rename(columns={"Stock Name": "name", "Symbol": "symbol", "close": "list_close", "volume": "list_volume"})
    df["symbol"] = df["symbol"].astype(str).str.strip().str.upper()
    df["list_close"] = df["list_close"].map(_num)
    df["list_volume"] = df["list_volume"].map(_num)
    n0 = len(df)

    df = df.drop_duplicates("symbol")
    df = df[~df["symbol"].str.contains(config.EXCLUDE_SUFFIX_REGEX, flags=re.I, regex=True)]
    etf = df["name"].astype(str).str.contains(config.ETF_NAME_REGEX, case=False, regex=True) | (
        (df["name"].astype(str).str.upper() == df["symbol"]) & df["symbol"].str.contains("NIFTY|GOLD|SILVER"))
    print(f"[universe] removed {int(etf.sum())} ETFs/funds")
    df = df[~etf]
    df = df[df["list_close"] >= config.MIN_PRICE]
    df = df[["symbol", "name", "list_close", "list_volume"]].reset_index(drop=True)
    df["ticker"] = df["symbol"] + ".NS"
    print(f"[universe] {n0} rows in file -> {len(df)} tradable symbols after cleaning")
    return df
