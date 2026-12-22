"""Step 4 - RS rating (1-99) computed from prices, percentile-ranked across the whole universe.
Neither uploaded CSV holds a price-strength column, so it is built here the O'Neil/IBD way:
weighted 3/6/9/12-month returns (40/20/20/20), ranked daily against every other stock."""
import pandas as pd
import config


def compute_rs_panel(prices: dict) -> pd.DataFrame:
    close = pd.DataFrame({t: d["Close"] for t, d in prices.items()}).sort_index()
    score = sum(w * close.pct_change(n, fill_method=None) for n, w in config.RS_WEIGHTS.items())
    rating = score.rank(axis=1, pct=True) * 98 + 1       # 1..99
    return rating.round(0)
