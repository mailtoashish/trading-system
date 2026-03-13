"""
Protective Put Strategy
-----------------------
Buys an OTM put to hedge a long equity position against downside risk.

Entry conditions:
  - Must hold ≥ 100 shares of the underlying (1 contract per 100 shares)
  - No existing protective-put position already open for this symbol
  - Target: put with delta ~-0.25 to -0.30, ~30 DTE

Exit conditions (handled by OptionsTrader via OptionsState):
  - DTE ≤ 5  → close to recoup any remaining time value
"""
import logging
from options.models import OptionSignal
from options.chain import select_contract, build_osi_symbol
from options.strategies.base import OptionsStrategy

logger = logging.getLogger(__name__)

TARGET_DELTA = -0.28   # protective put delta target (negative for puts)


class ProtectivePutStrategy(OptionsStrategy):
    def __init__(self, target_delta: float = TARGET_DELTA):
        super().__init__("ProtectivePut")
        self.target_delta = target_delta

    def generate_signals(self, symbol, chain, account, equity_positions, current_option_positions):
        eq_pos = equity_positions.get(symbol, {})
        shares = int(eq_pos.get("qty", 0))
        if shares < 100:
            logger.debug(f"ProtectivePut {symbol}: need ≥100 shares, have {shares}")
            return []

        open_pp = [p for p in current_option_positions
                   if p["strategy"] == "ProtectivePut" and p["option_type"] == "put"]
        if open_pp:
            logger.debug(f"ProtectivePut {symbol}: put already open, skipping")
            return []

        puts = chain["puts"]
        if puts.empty:
            return []

        contract = select_contract(puts, self.target_delta)
        osi = build_osi_symbol(symbol, chain["expiry"], "put", contract["strike"])
        contracts_to_buy = shares // 100

        logger.info(
            f"ProtectivePut {symbol}: BUY {contracts_to_buy}x {osi} "
            f"strike={contract['strike']} delta={contract['delta']:.2f} "
            f"DTE={chain['dte']} mid={contract.get('mid', 0):.2f}"
        )
        return [
            OptionSignal(
                underlying=symbol,
                contract_symbol=osi,
                side="buy",
                qty=contracts_to_buy,
                position_intent="buy_to_open",
                strategy_name=self.name,
                expiration_date=chain["expiry"],
                option_type="put",
                strike=float(contract["strike"]),
                delta=float(contract["delta"]),
                mid_price=float(contract.get("mid", 0)),
            )
        ]
