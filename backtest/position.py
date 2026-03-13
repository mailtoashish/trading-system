import pandas as pd
import numpy as np


class PositionSizer:
    """
    Determines what fraction of portfolio to allocate per trade.

    Three modes:
        'fixed'      — always allocate a fixed dollar amount per trade
        'percent'    — allocate a fixed % of current portfolio value
        'volatility' — scale position size inversely to recent volatility
    """

    def __init__(
        self,
        mode: str = "percent",
        percent: float = 0.95,
        fixed_amount: float = 10000,
        vol_target: float = 0.01,
        vol_lookback: int = 20
    ):
        assert mode in ("fixed", "percent", "volatility")
        self.mode = mode
        self.percent = percent
        self.fixed_amount = fixed_amount
        self.vol_target = vol_target
        self.vol_lookback = vol_lookback

    def get_position_size(
        self,
        portfolio_value: float,
        price: float,
        returns_series: pd.Series
    ) -> int:
        """Returns number of shares to buy/sell."""
        if self.mode == "fixed":
            dollars = self.fixed_amount

        elif self.mode == "percent":
            dollars = portfolio_value * self.percent

        elif self.mode == "volatility":
            recent_vol = returns_series.iloc[-self.vol_lookback:].std()
            if recent_vol == 0 or np.isnan(recent_vol):
                return 0
            dollars = (self.vol_target * portfolio_value) / recent_vol

        shares = int(dollars / price)
        return max(shares, 0)
