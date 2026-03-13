"""
OptionsTrader
-------------
Daily live paper-trading loop for options strategies.

Flow each market day (fires at 3:45 PM ET, reuses live.scheduler):
  1. Fetch account info and current equity positions
  2. Check for option positions near expiry  → close them first
  3. For each symbol, fetch the option chain
  4. Run each enabled strategy → collect OptionSignal lists
  5. Run risk checks → submit orders via OptionsOrderManager
  6. Update OptionsState and log a portfolio snapshot

Usage
-----
    # Live loop (blocks):
    python3 -m options.trader

    # Dry-run (fetch + signals, no orders submitted):
    python3 -m options.trader --dry-run
"""
import argparse
import logging
import os
import sys
import time
from datetime import datetime

from options.broker import OptionsBroker
from options.chain import get_chain
from options.order_manager import OptionsOrderManager
from options.risk import OptionsRiskManager
from options.state import OptionsState
from options.strategies.covered_call import CoveredCallStrategy
from options.strategies.iron_condor import IronCondorStrategy
from options.strategies.long_straddle import LongStraddleStrategy
from options.strategies.protective_put import ProtectivePutStrategy
from config.settings import OPTIONS_SYMBOLS, OPTIONS_MIN_DTE
from live.scheduler import MarketScheduler

# ------------------------------------------------------------------ #
#  Logging                                                            #
# ------------------------------------------------------------------ #
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(f"logs/options_trader_{datetime.now().strftime('%Y%m%d')}.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class OptionsTrader:
    """
    Live paper-trading orchestrator for options strategies.

    Enabled strategies (all four by default):
      - CoveredCallStrategy   (requires existing equity position)
      - ProtectivePutStrategy (requires existing equity position)
      - LongStraddleStrategy  (triggers on low IV rank)
      - IronCondorStrategy    (triggers on high IV rank)
    """

    def __init__(self, symbols: list = OPTIONS_SYMBOLS, dry_run: bool = False, live: bool = False):
        self.symbols   = symbols
        self.dry_run   = dry_run
        self.live      = live
        # Broker requires Alpaca credentials; skip in dry-run so the module
        # works without a .env file (only yfinance chain fetching is needed).
        self.broker    = None if dry_run else OptionsBroker(live=live)
        self.risk      = OptionsRiskManager(min_dte=OPTIONS_MIN_DTE)
        self.state     = OptionsState()
        self.scheduler = MarketScheduler()
        self.order_mgr = (
            None if dry_run
            else OptionsOrderManager(self.broker, self.risk, self.state)
        )

        self.strategies = [
            CoveredCallStrategy(),
            ProtectivePutStrategy(),
            LongStraddleStrategy(),
            IronCondorStrategy(),
        ]

    # ------------------------------------------------------------------ #
    #  Single cycle                                                        #
    # ------------------------------------------------------------------ #

    def run_once(self):
        logger.info("=" * 55)
        logger.info(f"Options trading cycle  {'[DRY-RUN]' if self.dry_run else ''}")

        if self.dry_run:
            # Use placeholder account / positions — no broker needed
            account          = {"equity": 100_000, "cash": 50_000,
                                "buying_power": 50_000, "portfolio_value": 100_000}
            equity_positions = {}
            logger.info("[DRY-RUN] Using placeholder account ($100k equity, no equity positions)")
        else:
            if not self.broker.is_market_open():
                logger.warning("Market is closed — skipping cycle")
                return
            account          = self.broker.get_account()
            equity_positions = self.broker.get_positions()
            logger.info(
                f"Account equity: ${account['equity']:,.2f} | "
                f"Cash: ${account['cash']:,.2f}"
            )

        # 1. Close near-expiry positions first
        self._close_expiring()

        # 2. Process each symbol
        for symbol in self.symbols:
            try:
                self._process_symbol(symbol, account, equity_positions)
            except Exception as e:
                logger.error(f"Error processing {symbol}: {e}", exc_info=True)

        self._log_snapshot()
        if not self.dry_run:
            self.state.mark_last_run()
        logger.info("Options cycle complete")

    def _process_symbol(self, symbol: str, account: dict, equity_positions: dict):
        logger.info(f"--- {symbol} ---")

        chain = get_chain(symbol)
        logger.info(
            f"{symbol}: expiry={chain['expiry']} DTE={chain['dte']} spot=${chain['spot']:.2f}"
        )

        if chain["dte"] < OPTIONS_MIN_DTE:
            logger.warning(f"{symbol}: DTE={chain['dte']} below minimum, skipping")
            return

        current_opt_positions = self.state.get_positions(symbol)

        all_signals = []
        for strategy in self.strategies:
            try:
                sigs = strategy.generate_signals(
                    symbol=symbol,
                    chain=chain,
                    account=account,
                    equity_positions=equity_positions,
                    current_option_positions=current_opt_positions,
                )
                if sigs:
                    logger.info(
                        f"{symbol} [{strategy.name}]: {len(sigs)} signal(s) generated"
                    )
                all_signals.extend(sigs)
            except Exception as e:
                logger.error(f"{symbol} [{strategy.name}] error: {e}", exc_info=True)

        if not all_signals:
            logger.info(f"{symbol}: no signals this cycle")
            return

        if self.dry_run:
            for sig in all_signals:
                logger.info(
                    f"[DRY-RUN] Would submit: {sig.position_intent.upper()} "
                    f"{sig.qty}x {sig.contract_symbol} ({sig.strategy_name})"
                )
            return

        results = self.order_mgr.execute_signals(
            signals=all_signals,
            dte=chain["dte"],
            account=account,
        )
        for r in results:
            logger.info(f"{symbol}: order result → {r}")

    def _close_expiring(self):
        """Close all option positions within OPTIONS_MIN_DTE days of expiry."""
        expiring = self.state.get_expiring(within_dte=OPTIONS_MIN_DTE)
        if not expiring:
            return

        logger.info(f"Closing {len(expiring)} near-expiry option position(s)")
        for pos in expiring:
            underlying = pos["underlying"]
            logger.info(
                f"Closing {pos['contract_symbol']} "
                f"(DTE={pos['dte']}, strategy={pos['strategy']})"
            )
            if not self.dry_run:
                self.order_mgr.close_position(underlying, pos)
            else:
                logger.info(f"[DRY-RUN] Would close {pos['contract_symbol']}")

    def _log_snapshot(self):
        if self.dry_run:
            logger.info("[DRY-RUN] Skipping live snapshot (no broker connection)")
            return
        try:
            positions = self.broker.get_option_positions()
            account   = self.broker.get_account()
            logger.info("-" * 55)
            logger.info(f"Portfolio Value: ${account['portfolio_value']:,.2f}")
            if positions:
                logger.info(f"Open option positions ({len(positions)}):")
                for p in positions:
                    logger.info(
                        f"  {p['symbol']:30s} qty={p['qty']:>3}  "
                        f"P&L=${p['unrealized_pl']:+,.2f}"
                    )
            else:
                logger.info("No open option positions")
            logger.info("-" * 55)
        except Exception as e:
            logger.warning(f"Could not fetch snapshot: {e}")

    # ------------------------------------------------------------------ #
    #  Main loop                                                           #
    # ------------------------------------------------------------------ #

    def run_live(self):
        mode = "LIVE" if self.live else "paper"
        logger.info(f"Options trader ({mode} mode) started — waiting for run time (3:45 PM ET)…")
        while True:
            self.scheduler.wait_until_run_time()
            self.run_once()
            logger.info("Sleeping 23 hours until next cycle…")
            time.sleep(23 * 60 * 60)


# ------------------------------------------------------------------ #
#  Entry-point                                                         #
# ------------------------------------------------------------------ #
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Options trader — paper, dry-run, or live")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch chains and log signals without submitting any orders",
    )
    mode_group.add_argument(
        "--live",
        action="store_true",
        help="Connect to the live Alpaca account instead of paper trading (real money)",
    )
    args = parser.parse_args()

    if args.live:
        print("=" * 60)
        print("  WARNING: --live flag detected")
        print("  This will place REAL options orders with REAL money.")
        print("=" * 60)
        if input("  Type 'yes' to confirm: ").strip().lower() != "yes":
            print("Aborted.")
            sys.exit(0)

    trader = OptionsTrader(
        symbols=["AAPL", "MSFT", "NVDA"],
        dry_run=args.dry_run,
        live=args.live,
    )

    if args.dry_run:
        # Run once immediately when in dry-run mode
        trader.run_once()
    else:
        trader.run_live()
