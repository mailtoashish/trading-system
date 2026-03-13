"""
OptionsRiskManager
------------------
Pre-trade risk checks specific to options orders.

Checks (run before every order submission):
  1. min_dte        — reject contracts too close to expiry (gamma risk)
  2. max_contracts  — cap total open contracts per symbol
  3. max_premium    — cap total premium spend as % of portfolio
"""
import logging
from options.models import OptionSignal

logger = logging.getLogger(__name__)


class OptionsRiskManager:
    def __init__(
        self,
        min_dte: int = 5,
        max_contracts_per_symbol: int = 10,
        max_option_portfolio_pct: float = 0.20,
    ):
        self.min_dte = min_dte
        self.max_contracts_per_symbol = max_contracts_per_symbol
        self.max_option_portfolio_pct = max_option_portfolio_pct

    def check_all(
        self,
        signal: OptionSignal,
        dte: int,
        account: dict,
        current_option_positions: list,
    ) -> tuple:
        """
        Returns (True, "OK") if all checks pass, else (False, reason_string).
        """
        checks = [
            self._check_dte(dte),
            self._check_max_contracts(signal, current_option_positions),
            self._check_premium_budget(signal, account),
        ]
        for passed, reason in checks:
            if not passed:
                logger.warning(f"Options risk FAILED [{signal.strategy_name} {signal.underlying}]: {reason}")
                return False, reason
        return True, "OK"

    # ------------------------------------------------------------------ #

    def _check_dte(self, dte: int) -> tuple:
        if dte < self.min_dte:
            return False, f"DTE {dte} < minimum {self.min_dte}"
        return True, "OK"

    def _check_max_contracts(self, signal: OptionSignal, current_positions: list) -> tuple:
        existing_qty = sum(p["qty"] for p in current_positions)
        if existing_qty + signal.qty > self.max_contracts_per_symbol:
            return (
                False,
                f"Contract limit: {existing_qty} open + {signal.qty} new > {self.max_contracts_per_symbol}",
            )
        return True, "OK"

    def _check_premium_budget(self, signal: OptionSignal, account: dict) -> tuple:
        """For buy-to-open orders, check that the premium doesn't exceed the budget."""
        if signal.position_intent not in ("buy_to_open",):
            return True, "OK"          # selling options collects premium, no cash outlay check needed
        premium_cost = signal.qty * 100 * signal.mid_price
        portfolio_value = account.get("equity", account.get("portfolio_value", 1))
        pct = premium_cost / portfolio_value if portfolio_value > 0 else 0
        if pct > self.max_option_portfolio_pct:
            return (
                False,
                f"Premium cost ${premium_cost:,.0f} ({pct:.1%}) > limit {self.max_option_portfolio_pct:.0%}",
            )
        return True, "OK"
