import pandas as pd
import numpy as np
from strategy.base import BaseStrategy


class MomentumStrategy(BaseStrategy):
    """
    Dual Moving Average Crossover Strategy.

    Logic:
        - Compute fast SMA (short window) and slow SMA (long window)
        - Signal:
            fast > slow  →  +1 (uptrend, BUY)
            fast < slow  →  -1 (downtrend, SELL)

    Optional: ROC filter to avoid trading in low-momentum environments.
    """

    def __init__(
        self,
        fast_window: int = 10,
        slow_window: int = 50,
        roc_window: int = 20,
        roc_threshold: float = 0.0,
        use_roc_filter: bool = False
    ):
        super().__init__("Momentum")
        self.fast_window = fast_window
        self.slow_window = slow_window
        self.roc_window = roc_window
        self.roc_threshold = roc_threshold
        self.use_roc_filter = use_roc_filter

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        self.validate(df)
        df = df.copy()

        df["sma_fast"] = df["close"].rolling(self.fast_window).mean()
        df["sma_slow"] = df["close"].rolling(self.slow_window).mean()

        signals = pd.Series(0, index=df.index)
        signals[df["sma_fast"] > df["sma_slow"]] = 1
        signals[df["sma_fast"] < df["sma_slow"]] = -1

        if self.use_roc_filter:
            df["roc"] = df["close"].pct_change(self.roc_window)
            weak_momentum = df["roc"].abs() < self.roc_threshold
            signals[weak_momentum] = 0

        signals[df["sma_slow"].isna()] = 0
        return signals
