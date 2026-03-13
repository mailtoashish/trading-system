from dataclasses import dataclass


@dataclass
class OptionSignal:
    """
    A single options order instruction produced by a strategy.

    For multi-leg strategies (straddle, iron condor) the strategy returns a
    list of OptionSignal objects that share the same (underlying, strategy_name,
    expiration_date).  The OptionsOrderManager groups them into one multi-leg
    submission automatically.
    """
    underlying: str          # e.g. "AAPL"
    contract_symbol: str     # OSI symbol  e.g. "AAPL260320C00200000"
    side: str                # "buy" | "sell"
    qty: int                 # number of contracts
    position_intent: str     # "buy_to_open" | "sell_to_open" |
                             # "buy_to_close" | "sell_to_close"
    strategy_name: str       # "CoveredCall" | "ProtectivePut" |
                             # "LongStraddle" | "IronCondor"
    expiration_date: str     # "2026-03-20"
    option_type: str         # "call" | "put"
    strike: float            # 200.0
    delta: float = 0.0       # estimated delta at time of signal
    mid_price: float = 0.0   # mid-market premium per share (×100 per contract)
