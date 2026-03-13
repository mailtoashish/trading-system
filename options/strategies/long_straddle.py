"""
Long Straddle Strategy
----------------------
Buys an ATM call and an ATM put with the same expiry.
Profits when the underlying makes a large move in either direction.

Entry conditions:
  - IV rank < 30 (low IV environment — expect expansion)
  - No existing straddle open for this symbol
  - Target: call and put both with delta ~0.50 (ATM), ~30 DTE
  - Buys 1 contract of each

Exit conditions (handled by OptionsTrader via OptionsState):
  - DTE ≤ 5  → close remaining legs
  - Optional: close one leg after a large directional move (not implemented here)
"""
import logging
from options.models import OptionSignal
from options.chain import select_contract, build_osi_symbol, atm_iv, iv_percentile
from options.strategies.base import OptionsStrategy

logger = logging.getLogger(__name__)

IV_RANK_THRESHOLD = 30.0   # only enter when IV is in the lower 30th percentile
CONTRACTS = 1


class LongStraddleStrategy(OptionsStrategy):
    def __init__(self, iv_rank_threshold: float = IV_RANK_THRESHOLD):
        super().__init__("LongStraddle")
        self.iv_rank_threshold = iv_rank_threshold

    def generate_signals(self, symbol, chain, account, equity_positions, current_option_positions):
        # Don't open another straddle if one is already on
        open_straddle = [p for p in current_option_positions if p["strategy"] == "LongStraddle"]
        if open_straddle:
            logger.debug(f"LongStraddle {symbol}: straddle already open, skipping")
            return []

        current_iv = atm_iv(chain)
        iv_rank = iv_percentile(current_iv, symbol)
        logger.debug(f"LongStraddle {symbol}: IV={current_iv:.2%} rank={iv_rank:.0f}")

        if iv_rank >= self.iv_rank_threshold:
            logger.debug(f"LongStraddle {symbol}: IV rank {iv_rank:.0f} too high (threshold {self.iv_rank_threshold}), skip")
            return []

        calls = chain["calls"]
        puts  = chain["puts"]
        if calls.empty or puts.empty:
            return []

        call_contract = select_contract(calls, 0.50)
        put_contract  = select_contract(puts,  -0.50)

        call_osi = build_osi_symbol(symbol, chain["expiry"], "call", call_contract["strike"])
        put_osi  = build_osi_symbol(symbol, chain["expiry"], "put",  put_contract["strike"])

        logger.info(
            f"LongStraddle {symbol}: BUY {CONTRACTS}x call {call_osi} + {CONTRACTS}x put {put_osi} "
            f"DTE={chain['dte']} IV_rank={iv_rank:.0f}"
        )
        return [
            OptionSignal(
                underlying=symbol,
                contract_symbol=call_osi,
                side="buy",
                qty=CONTRACTS,
                position_intent="buy_to_open",
                strategy_name=self.name,
                expiration_date=chain["expiry"],
                option_type="call",
                strike=float(call_contract["strike"]),
                delta=float(call_contract["delta"]),
                mid_price=float(call_contract.get("mid", 0)),
            ),
            OptionSignal(
                underlying=symbol,
                contract_symbol=put_osi,
                side="buy",
                qty=CONTRACTS,
                position_intent="buy_to_open",
                strategy_name=self.name,
                expiration_date=chain["expiry"],
                option_type="put",
                strike=float(put_contract["strike"]),
                delta=float(put_contract["delta"]),
                mid_price=float(put_contract.get("mid", 0)),
            ),
        ]
