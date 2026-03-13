from abc import ABC, abstractmethod
import pandas as pd
from options.models import OptionSignal


class OptionsStrategy(ABC):
    """
    Abstract base class for all options strategies.

    generate_signals() returns a (possibly empty) list of OptionSignal objects.
    For single-leg strategies (covered call, protective put) the list has one
    entry per symbol.  For multi-leg strategies (straddle, iron condor) it
    returns 2 or 4 entries that share the same (underlying, strategy_name,
    expiration_date) — the OptionsOrderManager groups them automatically.
    """

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def generate_signals(
        self,
        symbol: str,
        chain: dict,
        account: dict,
        equity_positions: dict,
        current_option_positions: list,
    ) -> list:
        """
        Parameters
        ----------
        symbol               : underlying ticker
        chain                : output of options.chain.get_chain()
        account              : broker account dict  {equity, cash, buying_power, ...}
        equity_positions     : broker equity positions  {symbol: {qty, ...}, ...}
        current_option_positions : list of open option position dicts from OptionsState

        Returns
        -------
        list[OptionSignal]  — empty list means "no action"
        """
        pass
