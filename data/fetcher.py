import pandas as pd
from datetime import datetime, timedelta
from config.settings import ALPACA_API_KEY, ALPACA_SECRET_KEY, WATCHLIST, LOOKBACK_DAYS


def fetch_bars_alpaca(symbols: list, days: int = LOOKBACK_DAYS) -> dict:
    """
    Fetch OHLCV bars using Alpaca API.
    Returns a dict of {symbol: DataFrame}
    """
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame

    client = StockHistoricalDataClient(ALPACA_API_KEY, ALPACA_SECRET_KEY)
    end = datetime.now()
    start = end - timedelta(days=days)

    request = StockBarsRequest(
        symbol_or_symbols=symbols,
        timeframe=TimeFrame.Day,
        start=start,
        end=end,
        adjustment="all"
    )

    bars = client.get_stock_bars(request)
    result = {}

    for symbol in symbols:
        df = bars[symbol].df.reset_index()
        df = df.rename(columns={"timestamp": "date"})
        df.columns = [c.lower() for c in df.columns]
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
        df = df.sort_values("date").reset_index(drop=True)
        result[symbol] = df
        print(f"Fetched {len(df)} bars for {symbol}")

    return result


def fetch_bars_yfinance(symbols: list, days: int = LOOKBACK_DAYS) -> dict:
    """Fallback fetcher using yfinance (no API key needed)."""
    import yfinance as yf
    end = datetime.now()
    start = end - timedelta(days=days)
    result = {}

    for symbol in symbols:
        df = yf.download(symbol, start=start, end=end, auto_adjust=True, progress=False)
        df = df.reset_index()
        # yfinance >= 0.2 may return a MultiIndex (price_type, ticker); flatten to just price_type
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0].lower() for col in df.columns]
        else:
            df.columns = [c.lower() for c in df.columns]
        df["date"] = pd.to_datetime(df["date"])
        result[symbol] = df
        print(f"Fetched {len(df)} bars for {symbol}")

    return result
