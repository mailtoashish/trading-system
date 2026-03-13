import pandas as pd
from strategy.base import BaseStrategy
from strategy.mean_reversion import MeanReversionStrategy
from strategy.momentum import MomentumStrategy


class CombinedStrategy(BaseStrategy):
    """
    Combines Mean Reversion and Momentum signals.

    Two modes:
        'agree'    — only trade when both strategies agree on direction.
        'weighted' — weighted average of both signals.
    """

    def __init__(
        self,
        mode: str = "agree",
        mr_weight: float = 0.5,
        mom_weight: float = 0.5,
        mr_params: dict = None,
        mom_params: dict = None
    ):
        super().__init__("Combined")
        assert mode in ("agree", "weighted"), "mode must be 'agree' or 'weighted'"
        self.mode = mode
        self.mr_weight = mr_weight
        self.mom_weight = mom_weight
        self.mr_strategy = MeanReversionStrategy(**(mr_params or {}))
        self.mom_strategy = MomentumStrategy(**(mom_params or {}))

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        mr_signals = self.mr_strategy.generate_signals(df)
        mom_signals = self.mom_strategy.generate_signals(df)

        if self.mode == "agree":
            combined = pd.Series(0, index=df.index)
            combined[(mr_signals == 1) & (mom_signals == 1)] = 1
            combined[(mr_signals == -1) & (mom_signals == -1)] = -1
            return combined

        elif self.mode == "weighted":
            blended = (self.mr_weight * mr_signals) + (self.mom_weight * mom_signals)
            combined = pd.Series(0, index=df.index)
            combined[blended >= 0.5] = 1
            combined[blended <= -0.5] = -1
            return combined
