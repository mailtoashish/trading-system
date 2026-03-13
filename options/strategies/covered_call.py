"""
Covered Call Strategy
---------------------
Sells an OTM call against an existing long equity position to generate income.

Entry conditions:
  - Must hold ≥ 100 shares of the underlying (1 contract per 100 shares)
  - No existing covered-call position already open for this symbol
  - Target: call with delta ~0.25–0.30, ~30 DTE

Exit conditions (handled by OptionsTrader via OptionsState):
  - DTE ≤ 5  → close to avoid gamma risk near expiry
  - Let expire worthless if OTM (no action required)
"""
import logging
from options.models import OptionSignal
from options.chain import select_contract, build_osi_symbol
from options.strategies.base import OptionsStrategy

logger = logging.getLogger(__name__)

TARGET_DELTA = 0.28   # short call delta target


class CoveredCallStrategy(OptionsStrategy):
    def __init__(self, target_delta: float = TARGET_DELTA):
        super().__init__("CoveredCall")
        self.target_delta = target_delta

    def generate_signals(self, symbol, chain, account, equity_positions, current_option_positions):
        # Need an existing long equity position
        eq_pos = equity_positions.get(symbol, {})
        shares = int(eq_pos.get("qty", 0))
        if shares < 100:
            logger.debug(f"CoveredCall {symbol}: need ≥100 shares, have {shares}")
            return []

        # Don't stack another covered call if one is already open
        open_cc = [p for p in current_option_positions
                   if p["strategy"] == "CoveredCall" and p["option_type"] == "call"]
        if open_cc:
            logger.debug(f"CoveredCall {symbol}: call already open, skipping")
            return []

        calls = chain["calls"]
        if calls.empty:
            return []

        contract = select_contract(calls, self.target_delta)
        osi = build_osi_symbol(symbol, chain["expiry"], "call", contract["strike"])
        contracts_to_sell = shares // 100

        logger.info(
            f"CoveredCall {symbol}: SELL {contracts_to_sell}x {osi} "
            f"strike={contract['strike']} delta={contract['delta']:.2f} "
            f"DTE={chain['dte']} mid={contract.get('mid', 0):.2f}"
        )
        return [
            OptionSignal(
                underlying=symbol,
                contract_symbol=osi,
                side="sell",
                qty=contracts_to_sell,
                position_intent="sell_to_open",
                strategy_name=self.name,
                expiration_date=chain["expiry"],
                option_type="call",
                strike=float(contract["strike"]),
                delta=float(contract["delta"]),
                mid_price=float(contract.get("mid", 0)),
            )
        ]
