import pandas as pd
import numpy as np
from strategy.base import BaseStrategy


class MeanReversionStrategy(BaseStrategy):
    """
    Z-Score Mean Reversion Strategy.

    Logic:
        - Compute rolling mean and std of close price over `lookback` window
        - Z-score = (price - rolling_mean) / rolling_std
        - Signal:
            z < -entry_z  →  +1 (price is unusually low, expect reversion up → BUY)
            z >  entry_z  →  -1 (price is unusually high, expect reversion down → SELL)
            |z| < exit_z  →   0 (price is near mean, exit or stay flat)
    """

    def __init__(self, lookback: int = 20, entry_z: float = 1.5, exit_z: float = 0.5):
        super().__init__("MeanReversion")
        self.lookback = lookback
        self.entry_z = entry_z
        self.exit_z = exit_z

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        self.validate(df)
        df = df.copy()

        rolling_mean = df["close"].rolling(self.lookback).mean()
        rolling_std = df["close"].rolling(self.lookback).std()
        df["zscore"] = (df["close"] - rolling_mean) / rolling_std

        signals = pd.Series(0, index=df.index)
        signals[df["zscore"] < -self.entry_z] = 1
        signals[df["zscore"] >  self.entry_z] = -1
        signals[df["zscore"].abs() < self.exit_z] = 0

        signals = self._hold_position(signals, df["zscore"])
        return signals

    def _hold_position(self, signals: pd.Series, zscore: pd.Series) -> pd.Series:
        """Holds a position once entered until the exit condition is met."""
        position = 0
        held = signals.copy()

        for i in range(len(signals)):
            z = zscore.iloc[i]
            sig = signals.iloc[i]

            if sig != 0:
                position = sig
            elif abs(z) < self.exit_z:
                position = 0

            held.iloc[i] = position

        return held
