import numpy as np
import pandas as pd
from data.fetcher import fetch_bars_yfinance
from data.storage import save_all, load_all
from config.settings import WATCHLIST


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add common technical features used in strategies."""
    df = df.copy()
    df["returns"] = df["close"].pct_change()
    df["log_returns"] = np.log(df["close"] / df["close"].shift(1))
    df["sma_20"] = df["close"].rolling(20).mean()
    df["sma_50"] = df["close"].rolling(50).mean()
    df["volatility_20"] = df["returns"].rolling(20).std()
    df["volume_sma_20"] = df["volume"].rolling(20).mean()
    return df.dropna().reset_index(drop=True)


def run_pipeline(symbols: list = WATCHLIST, use_cache: bool = False) -> dict:
    """
    Full pipeline: fetch -> clean -> add features -> save
    Set use_cache=True to skip fetching and load from disk.
    """
    if use_cache:
        print("Loading from cache...")
        raw_data = load_all(symbols)
    else:
        print("Fetching fresh data...")
        raw_data = fetch_bars_yfinance(symbols)
        save_all(raw_data)

    processed = {}
    for symbol, df in raw_data.items():
        processed[symbol] = add_features(df)
        print(f"{symbol}: {len(processed[symbol])} rows after feature engineering")

    return processed


if __name__ == "__main__":
    data = run_pipeline()
    for sym, df in data.items():
        print(f"\n{sym}:")
        print(df.tail(3))
