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
HISTORY_DAYS = 1400         # calendar days; RS rating needs ~252 bars + 6 months scan
MIN_BARS = 260              # skip stocks with less history (also needed for RS rating)
CHUNK_SIZE = 50             # tickers per Yahoo request
MAX_WORKERS = 6             # parallel download threads
RETRIES = 3
BENCHMARK = "^NSEI"         # Nifty 50 for the market filter

# ---- Universe filters -----------------------------------------------------
EXCLUDE_SUFFIX_REGEX = r"-(?:RE\d*|W\d*|BE|BZ|B|SM|ST)$"   # rights, warrants, trade-to-trade etc.
ETF_NAME_REGEX = r"\bETF|\bBeES\b|Exchange Traded Fund|Liquid Rate"   # funds are not stocks
MIN_PRICE = 20.0            # Rs
MIN_AVG_TURNOVER = 5e7      # Rs 5 crore average daily turnover (20-day)

# ---- Scan window ----------------------------------------------------------
SCAN_MONTHS = 24            # Excel contains every signal of the last N months

# ---- Market filter --------------------------------------------------------
USE_MARKET_FILTER = True    # Nifty close must be above its 50 DMA
MARKET_MA_TYPE = "SMA"      # "EMA" or "SMA"
MARKET_MA_PERIOD = 50       # Nifty close must be above this average

# ---- RS rating (O'Neil/IBD style, computed from prices: 1-99) -------------
RS_WEIGHTS = {63: 0.4, 126: 0.2, 189: 0.2, 252: 0.2}

# ---- Strategy 1: RSI(2) dip in uptrend ------------------------------------
RSI2_MIN_RS = 50
RSI2_ENTRY_BELOW = 5 
RSI2_EXIT_ABOVE = 70
RSI2_MAX_DIST_FROM_HIGH = 0.25    # within 25% of 52-week high
RSI2_STOP_PCT = 0.08              # disaster stop 8% below entry
RSI2_TIME_STOP_DAYS = 7           # exit after 7 trading days

# ---- Costs & sizing -------------------------------------------------------
ROUND_TRIP_COST = 0.0015          # 0.15% brokerage + slippage per round trip
CAPITAL = 100000
RISK_PER_TRADE = 0.01             # 1% of capital

# ---- Portfolio test sheet -------------------------------------------------
PORTFOLIO_CAPITAL = 100000
PORTFOLIO_PER_TRADE = 20000       # max 5 positions
PORTFOLIO_START = "2026-07-01"
PORTFOLIO_END = "2026-12-31"

# ---- Optional fundamental filter (from fundamentals_quarterly.csv) --------
USE_FUNDAMENTAL_FILTER = False    # True => latest quarter EPS growth > 0 and sales growth > 0
Q_LAG_DAYS = 45                   # results available 45 days after Q1-Q3 quarter end
ANNUAL_LAG_DAYS = 69              # 69 days after March quarter (Q4/annual)

# ---- Side-by-side test (sheet "Compare") -----------------------------------
COMPARE_STOPS = [0.05, 0.06, 0.08]
COMPARE_RSI = [5, 10]
