"""Synthetic prices so the whole pipeline can be tested offline: python main.py --demo"""
import numpy as np
import pandas as pd


def make_demo_prices(tickers, bars=560, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=bars)
    out = {}
    for t in tickers:
        drift = rng.normal(0.0009, 0.0006)
        vol = rng.uniform(0.012, 0.025)
        # trending random walk + short mean-reverting dips
        r = rng.normal(drift, vol, bars)
        r += -0.35 * np.roll(r, 1) * (rng.random(bars) < 0.5)
        close = rng.uniform(80, 900) * np.exp(np.cumsum(r))
        open_ = close * (1 + rng.normal(0, 0.004, bars))
        high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.006, bars)))
        low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.006, bars)))
        volume = rng.integers(300_000, 3_000_000, bars).astype(float)
        out[t] = pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume}, index=idx)
    return out
