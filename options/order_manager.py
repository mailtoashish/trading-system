"""
OptionsOrderManager
-------------------
Translates OptionSignal lists into broker submissions.

Single-leg strategies (CoveredCall, ProtectivePut) → place_option_order()
Multi-leg strategies  (LongStraddle, IronCondor)   → place_multileg_order()

Grouping logic: signals sharing the same (underlying, strategy_name, expiry)
are bundled into a single multi-leg submission.
"""
import logging
from collections import defaultdict
from typing import Optional

from options.broker import OptionsBroker
from options.risk import OptionsRiskManager
from options.state import OptionsState
from options.models import OptionSignal

logger = logging.getLogger(__name__)

# Strategies whose signals must be bundled into one multi-leg order
MULTILEG_STRATEGIES = {"LongStraddle", "IronCondor"}


class OptionsOrderManager:
    def __init__(
        self,
        broker: OptionsBroker,
        risk: OptionsRiskManager,
        state: OptionsState,
    ):
        self.broker = broker
        self.risk = risk
        self.state = state

    def execute_signals(
        self,
        signals: list,          # list[OptionSignal]
        dte: int,
        account: dict,
    ) -> list:
        """
        Process a list of OptionSignal objects.
        Returns a list of order result dicts (one per submitted order).
        """
        if not signals:
            return []

        # Group by (underlying, strategy_name, expiry) for multi-leg bundling
        groups = defaultdict(list)
        for sig in signals:
            key = (sig.underlying, sig.strategy_name, sig.expiration_date)
            groups[key].append(sig)

        results = []
        for (underlying, strategy_name, expiry), group in groups.items():
            current_positions = self.state.get_positions(underlying)

            if strategy_name in MULTILEG_STRATEGIES:
                result = self._submit_multileg(group, dte, account, current_positions)
            else:
                # Single-leg (list will have exactly one element)
                result = self._submit_single(group[0], dte, account, current_positions)

            if result:
                results.append(result)

        return results

    # ------------------------------------------------------------------ #
    #  Internal helpers                                                    #
    # ------------------------------------------------------------------ #

    def _submit_single(
        self, signal: OptionSignal, dte: int, account: dict, current_positions: list
    ) -> Optional[dict]:
        passed, reason = self.risk.check_all(signal, dte, account, current_positions)
        if not passed:
            logger.warning(f"Single-leg blocked [{signal.strategy_name}]: {reason}")
            return None

        result = self.broker.place_option_order(
            contract_symbol=signal.contract_symbol,
            qty=signal.qty,
            side=signal.side,
            position_intent=signal.position_intent,
        )
        self._record_open(signal)
        return result

    def _submit_multileg(
        self, signals: list, dte: int, account: dict, current_positions: list
    ) -> Optional[dict]:
        # Risk-check each leg individually before bundling
        for sig in signals:
            passed, reason = self.risk.check_all(sig, dte, account, current_positions)
            if not passed:
                logger.warning(
                    f"Multi-leg blocked [{sig.strategy_name} {sig.underlying}]: {reason}"
                )
                return None

        legs = [
            {
                "contract_symbol": sig.contract_symbol,
                "qty":             sig.qty,
                "side":            sig.side,
                "position_intent": sig.position_intent,
            }
            for sig in signals
        ]
        result = self.broker.place_multileg_order(legs)
        for sig in signals:
            self._record_open(sig)
        return result

    def _record_open(self, signal: OptionSignal):
        from datetime import date
        self.state.add_position(
            signal.underlying,
            {
                "contract_symbol": signal.contract_symbol,
                "strategy":        signal.strategy_name,
                "option_type":     signal.option_type,
                "side":            signal.side,
                "qty":             signal.qty,
                "strike":          signal.strike,
                "entry_date":      date.today().isoformat(),
                "expiration_date": signal.expiration_date,
            },
        )

    # ------------------------------------------------------------------ #
    #  Close helpers (called by OptionsTrader for expiry management)      #
    # ------------------------------------------------------------------ #

    def close_position(self, underlying: str, position: dict) -> Optional[dict]:
        """Close a single recorded position (e.g. near-expiry cleanup)."""
        contract_symbol = position["contract_symbol"]
        qty = position["qty"]
        # Determine close side: if we sold to open we buy to close, and vice versa
        close_side   = "buy"  if position["side"] == "sell" else "sell"
        close_intent = "buy_to_close" if close_side == "buy" else "sell_to_close"

        try:
            result = self.broker.place_option_order(
                contract_symbol=contract_symbol,
                qty=qty,
                side=close_side,
                position_intent=close_intent,
            )
            self.state.remove_position(underlying, contract_symbol)
            logger.info(f"Closed option {contract_symbol} for {underlying}")
            return result
        except Exception as e:
            logger.error(f"Failed to close {contract_symbol}: {e}")
            return None
