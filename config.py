"""All tunable settings live here. Edit this file, not the code."""
from pathlib import Path

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
OUTPUT_DIR = ROOT / "output"

# ---- Input files (your uploads) -------------------------------------------
STOCK_LIST_CSV = DATA_DIR / "Equity_stocks.csv"
FUNDAMENTALS_CSV = DATA_DIR / "fundamentals_quarterly.csv"

# ---- Download -------------------------------------------------------------
HISTORY_DAYS = 800          # calendar days; RS rating needs ~252 bars + 6 months scan
MIN_BARS = 260              # skip stocks with less history (also needed for RS rating)
CHUNK_SIZE = 50             # tickers per Yahoo request
MAX_WORKERS = 6             # parallel download threads
RETRIES = 3
BENCHMARK = "^NSEI"         # Nifty 50 for the market filter

# ---- Universe filters -----------------------------------------------------
EXCLUDE_SUFFIX_REGEX = r"-(?:RE\d*|W\d*|BE|BZ|B|SM|ST)$"   # rights, warrants, trade-to-trade etc.
MIN_PRICE = 20.0            # Rs
MIN_AVG_TURNOVER = 5e7      # Rs 5 crore average daily turnover (20-day)

# ---- Scan window ----------------------------------------------------------
SCAN_MONTHS = 6             # Excel contains every signal of the last N months

# ---- Market filter --------------------------------------------------------
USE_MARKET_FILTER = True    # Nifty close must be above its 50 DMA
MARKET_MA_TYPE = "EMA"      # "EMA" or "SMA"
MARKET_MA_PERIOD = 9        # Nifty close must be above this average

# ---- RS rating (O'Neil/IBD style, computed from prices: 1-99) -------------
RS_WEIGHTS = {63: 0.4, 126: 0.2, 189: 0.2, 252: 0.2}

# ---- Strategy 1: RSI(2) dip in uptrend ------------------------------------
RSI2_MIN_RS = 50
RSI2_ENTRY_BELOW = 10
RSI2_EXIT_ABOVE = 70
RSI2_MAX_DIST_FROM_HIGH = 0.25    # within 25% of 52-week high
RSI2_STOP_PCT = 0.08              # disaster stop 8% below entry
RSI2_TIME_STOP_DAYS = 7           # exit after 7 trading days

# ---- Strategy 2: 20 EMA bounce --------------------------------------------
EMA_MIN_RS = 70
EMA_MAX_DIST_FROM_HIGH = 0.20
EMA_RISING_LOOKBACK = 5           # EMA20 today > EMA20 5 bars ago
EMA_TOUCH_TOLERANCE = 0.01        # low within 1% above EMA20 counts as touch
EMA_MAX_CLOSE_BELOW = 0.03        # no close more than 3% below EMA20 in the pullback
EMA_PULLBACK_BARS = 5
EMA_MIN_DEPTH, EMA_MAX_DEPTH = 0.03, 0.15   # pullback depth from 10-bar high
EMA_BULL_CLOSE_POS = 0.60         # close in the top 40% of the day's range
EMA_MAX_RISK_PCT = 0.08           # skip if stop is more than 8% away
EMA_TARGET_R = 1.5
EMA_TIME_STOP_DAYS = 10

# ---- Costs & sizing -------------------------------------------------------
ROUND_TRIP_COST = 0.0015          # 0.15% brokerage + slippage per round trip
CAPITAL = 100000
RISK_PER_TRADE = 0.01             # 1% of capital

# ---- Optional fundamental filter (from fundamentals_quarterly.csv) --------
USE_FUNDAMENTAL_FILTER = False    # True => latest quarter EPS growth > 0 and sales growth > 0
Q_LAG_DAYS = 45                   # results available 45 days after Q1-Q3 quarter end
ANNUAL_LAG_DAYS = 69              # 69 days after March quarter (Q4/annual)
