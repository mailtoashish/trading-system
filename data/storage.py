import os
import pandas as pd
from config.settings import DATA_DIR

os.makedirs(DATA_DIR, exist_ok=True)


def save_bars(symbol: str, df: pd.DataFrame):
    path = f"{DATA_DIR}/{symbol}.parquet"
    df.to_parquet(path, index=False)
    print(f"Saved {symbol} to {path}")


def load_bars(symbol: str) -> pd.DataFrame:
    path = f"{DATA_DIR}/{symbol}.parquet"
    if not os.path.exists(path):
        raise FileNotFoundError(f"No data found for {symbol} at {path}")
    return pd.read_parquet(path)


def save_all(data: dict):
    for symbol, df in data.items():
        save_bars(symbol, df)


def load_all(symbols: list) -> dict:
    return {symbol: load_bars(symbol) for symbol in symbols}
