"""
Iron Condor Strategy
--------------------
Sells an OTM put spread and an OTM call spread simultaneously.
Collects net premium; profits when the underlying stays range-bound.

Structure (4 legs):
  1. SELL OTM put  (short put,  delta ~-0.15)
  2. BUY  lower put (long put,   $5 further OTM  — defines max loss)
  3. SELL OTM call (short call, delta ~+0.15)
  4. BUY  higher call (long call, $5 further OTM — defines max loss)

Entry conditions:
  - IV rank > 70 (high IV environment — premium selling is rewarded)
  - No existing iron condor open for this symbol
  - ~30 DTE

Exit conditions (handled by OptionsTrader via OptionsState):
  - DTE ≤ 5  → close all four legs
  - Optional: close at 50 % max profit (not implemented here)
"""
import logging
from options.models import OptionSignal
from options.chain import select_contract, build_osi_symbol, atm_iv, iv_percentile
from options.strategies.base import OptionsStrategy

logger = logging.getLogger(__name__)

IV_RANK_THRESHOLD = 70.0   # only enter when IV is in the upper 30th percentile
WING_WIDTH = 5.0           # dollars between short and long strikes
CONTRACTS  = 1


class IronCondorStrategy(OptionsStrategy):
    def __init__(
        self,
        iv_rank_threshold: float = IV_RANK_THRESHOLD,
        wing_width: float = WING_WIDTH,
    ):
        super().__init__("IronCondor")
        self.iv_rank_threshold = iv_rank_threshold
        self.wing_width = wing_width

    def generate_signals(self, symbol, chain, account, equity_positions, current_option_positions):
        open_condor = [p for p in current_option_positions if p["strategy"] == "IronCondor"]
        if open_condor:
            logger.debug(f"IronCondor {symbol}: condor already open, skipping")
            return []

        current_iv = atm_iv(chain)
        iv_rank = iv_percentile(current_iv, symbol)
        logger.debug(f"IronCondor {symbol}: IV={current_iv:.2%} rank={iv_rank:.0f}")

        if iv_rank < self.iv_rank_threshold:
            logger.debug(f"IronCondor {symbol}: IV rank {iv_rank:.0f} too low (threshold {self.iv_rank_threshold}), skip")
            return []

        calls = chain["calls"]
        puts  = chain["puts"]
        if calls.empty or puts.empty:
            return []

        # --- Short legs ---
        short_call_row = select_contract(calls,  0.15)
        short_put_row  = select_contract(puts,  -0.15)

        # --- Long legs: wing_width away from short strikes ---
        long_call_strike = float(short_call_row["strike"]) + self.wing_width
        long_put_strike  = float(short_put_row["strike"])  - self.wing_width

        # Find closest available strikes in the chain
        long_call_row = calls.iloc[(calls["strike"] - long_call_strike).abs().argsort().iloc[0]]
        long_put_row  = puts.iloc[(puts["strike"]   - long_put_strike).abs().argsort().iloc[0]]

        sc_osi = build_osi_symbol(symbol, chain["expiry"], "call", short_call_row["strike"])
        lc_osi = build_osi_symbol(symbol, chain["expiry"], "call", long_call_row["strike"])
        sp_osi = build_osi_symbol(symbol, chain["expiry"], "put",  short_put_row["strike"])
        lp_osi = build_osi_symbol(symbol, chain["expiry"], "put",  long_put_row["strike"])

        logger.info(
            f"IronCondor {symbol}: "
            f"SELL call {sc_osi} / BUY call {lc_osi} | "
            f"SELL put {sp_osi} / BUY put {lp_osi} "
            f"DTE={chain['dte']} IV_rank={iv_rank:.0f}"
        )

        def _sig(osi, side, intent, opt_type, row):
            return OptionSignal(
                underlying=symbol,
                contract_symbol=osi,
                side=side,
                qty=CONTRACTS,
                position_intent=intent,
                strategy_name=self.name,
                expiration_date=chain["expiry"],
                option_type=opt_type,
                strike=float(row["strike"]),
                delta=float(row["delta"]),
                mid_price=float(row.get("mid", 0)),
            )

        return [
            _sig(sc_osi, "sell", "sell_to_open", "call", short_call_row),
            _sig(lc_osi, "buy",  "buy_to_open",  "call", long_call_row),
            _sig(sp_osi, "sell", "sell_to_open", "put",  short_put_row),
            _sig(lp_osi, "buy",  "buy_to_open",  "put",  long_put_row),
        ]
