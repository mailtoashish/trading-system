from abc import ABC, abstractmethod
import pandas as pd


class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies.

    Every strategy must implement generate_signals(), which takes
    a price DataFrame and returns a Series of signals:
        +1 = long (buy)
         0 = flat (hold / no position)
        -1 = short (sell)
    """

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        """
        Args:
            df: DataFrame with columns [date, open, high, low, close, volume, ...]
        Returns:
            pd.Series of signals indexed the same as df, values in {-1, 0, 1}
        """
        pass

    def validate(self, df: pd.DataFrame):
        required = ["date", "close"]
        for col in required:
            if col not in df.columns:
                raise ValueError(f"DataFrame missing required column: '{col}'")
