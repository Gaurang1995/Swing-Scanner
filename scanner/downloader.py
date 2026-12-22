"""Step 2 - Parallel price download (Yahoo Finance) with tqdm progress and daily cache."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
import pickle
import time

import pandas as pd
from tqdm import tqdm

import config

FIELDS = ["Open", "High", "Low", "Close", "Volume"]


def _split(raw: pd.DataFrame, tickers: list) -> dict:
    """Turn a yfinance multi-ticker frame into {ticker: OHLCV frame}."""
    out = {}
    if raw is None or raw.empty:
        return out
    if not isinstance(raw.columns, pd.MultiIndex):          # single-ticker shape
        raw = pd.concat({tickers[0]: raw}, axis=1)
    for t in tickers:
        if t not in raw.columns.get_level_values(0):
            continue
        d = raw[t][FIELDS].dropna(subset=["Close"])
        d = d[d["Volume"].notna()]
        if len(d):
            out[t] = d
    return out


def _fetch_chunk(tickers, start, end):
    import yfinance as yf
    last_err = None
    for attempt in range(config.RETRIES):
        try:
            raw = yf.download(tickers, start=start, end=end, interval="1d", auto_adjust=True,
                              group_by="ticker", threads=False, progress=False)
            got = _split(raw, tickers)
            if got:
                return got
        except Exception as e:                                # network / rate limit
            last_err = e
        time.sleep(1.5 * (attempt + 1))
    return {}


def download_prices(tickers: list, use_cache: bool = False) -> dict:
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = config.CACHE_DIR / f"prices_{date.today():%Y%m%d}.pkl"
    if use_cache and cache.exists():
        print(f"[download] using cache {cache.name}")
        return pickle.loads(cache.read_bytes())

    start = (date.today() - timedelta(days=config.HISTORY_DAYS)).isoformat()
    end = (date.today() + timedelta(days=1)).isoformat()
    chunks = [tickers[i:i + config.CHUNK_SIZE] for i in range(0, len(tickers), config.CHUNK_SIZE)]

    prices = {}
    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as pool, \
            tqdm(total=len(tickers), desc="Downloading", unit="stk") as bar:
        futures = {pool.submit(_fetch_chunk, c, start, end): c for c in chunks}
        for fut in as_completed(futures):
            prices.update(fut.result())
            bar.update(len(futures[fut]))

    missing = len(tickers) - len(prices)
    print(f"[download] got {len(prices)} / {len(tickers)} symbols ({missing} missing/delisted)")
    cache.write_bytes(pickle.dumps(prices))
    return prices
