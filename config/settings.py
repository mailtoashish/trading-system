import os
from dotenv import load_dotenv

load_dotenv()

# Paper trading credentials (safe default)
ALPACA_PAPER_API_KEY    = os.getenv("ALPACA_PAPER_API_KEY") or os.getenv("ALPACA_API_KEY")
ALPACA_PAPER_SECRET_KEY = os.getenv("ALPACA_PAPER_SECRET_KEY") or os.getenv("ALPACA_SECRET_KEY")

# Live trading credentials
ALPACA_LIVE_API_KEY    = os.getenv("ALPACA_LIVE_API_KEY")
ALPACA_LIVE_SECRET_KEY = os.getenv("ALPACA_LIVE_SECRET_KEY")

# Legacy aliases — keeps data/fetcher.py and other importers working
ALPACA_API_KEY    = ALPACA_PAPER_API_KEY
ALPACA_SECRET_KEY = ALPACA_PAPER_SECRET_KEY
ALPACA_BASE_URL   = "https://paper-api.alpaca.markets"

# Symbols to trade
WATCHLIST = ["AAPL", "MSFT", "NVDA", "SPY", "QQQ"]

# Data settings
BAR_TIMEFRAME = "1Day"   # 1Min, 5Min, 1Hour, 1Day
LOOKBACK_DAYS = 365 * 2  # 2 years of history
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "raw")

# Options settings
OPTIONS_SYMBOLS = ["AAPL", "MSFT", "NVDA", "SPY", "QQQ"]
OPTIONS_DTE_TARGET = 30    # target days-to-expiration when selecting contracts
OPTIONS_MIN_DTE = 5        # close / reject contracts with fewer DTE than this
OPTIONS_RISK_FREE_RATE = 0.05
