import logging
import os
import time
from datetime import datetime
from execution.broker import AlpacaBroker
from execution.order_manager import OrderManager
from execution.risk import RiskManager
from backtest.position import PositionSizer
from live.state import TraderState
from live.scheduler import MarketScheduler
from strategy.mean_reversion import MeanReversionStrategy
from config.settings import WATCHLIST

# ------------------------------------------------------------------ #
#  Logging setup                                                       #
# ------------------------------------------------------------------ #
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(f"logs/trader_{datetime.now().strftime('%Y%m%d')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class LiveTrader:
    """
    Equity trading loop — supports paper and live modes.

    Flow each day:
        1. Wait until run time (3:45 PM ET)
        2. Fetch latest bars for all symbols
        3. Generate signals from strategy
        4. Compare signals to current positions
        5. Execute orders for any changes
        6. Log everything
        7. Sleep until next day
    """

    def __init__(self, symbols: list = WATCHLIST, live: bool = False):
        self.symbols = symbols
        self.live    = live
        self.broker  = AlpacaBroker(live=live)
        self.risk = RiskManager(
            max_position_pct=0.25,
            max_daily_loss_pct=0.03,
            max_open_positions=5
        )
        self.order_manager = OrderManager(self.broker, self.risk)
        self.sizer = PositionSizer(mode="percent", percent=0.20)
        self.strategy = MeanReversionStrategy(lookback=20, entry_z=1.5, exit_z=0.5)
        self.state = TraderState()
        self.scheduler = MarketScheduler()

    def run_once(self):
        logger.info("=" * 50)
        logger.info("Starting trading cycle")

        if not self.broker.is_market_open():
            logger.warning("Market is closed, skipping cycle")
            return

        account = self.broker.get_account()
        self.risk.set_start_of_day_equity(account["equity"])
        logger.info(f"Account equity: ${account['equity']:,.2f} | Cash: ${account['cash']:,.2f}")

        for symbol in self.symbols:
            try:
                self._process_symbol(symbol, account)
            except Exception as e:
                logger.error(f"Error processing {symbol}: {e}", exc_info=True)

        logger.info("Trading cycle complete")
        self._log_portfolio_snapshot()

    def _process_symbol(self, symbol: str, account: dict):
        logger.info(f"Processing {symbol}...")

        df = self.broker.get_recent_bars(symbol, days=60)
        if len(df) < 25:
            logger.warning(f"{symbol}: Not enough data ({len(df)} bars), skipping")
            return

        signals = self.strategy.generate_signals(df)
        new_signal = int(signals.iloc[-1])
        current_position = self.state.get_position(symbol)

        logger.info(f"{symbol}: signal={new_signal:+d} | current_position={current_position:+d}")

        if new_signal == current_position:
            logger.info(f"{symbol}: No change needed")
            return

        price = self.broker.get_latest_price(symbol)
        returns = df["close"].pct_change().dropna()
        shares = self.sizer.get_position_size(account["equity"], price, returns)

        if shares == 0:
            logger.warning(f"{symbol}: Position sizer returned 0 shares, skipping")
            return

        order = self.order_manager.execute_signal(
            symbol=symbol,
            new_signal=new_signal,
            current_position=current_position,
            shares_to_trade=shares
        )

        if order:
            self.state.set_position(symbol, new_signal)
            logger.info(f"{symbol}: Order placed → {order}")
        else:
            logger.info(f"{symbol}: No order placed (blocked or no change)")

    def _log_portfolio_snapshot(self):
        positions = self.broker.get_positions()
        account = self.broker.get_account()

        logger.info("-" * 50)
        logger.info(f"Portfolio Value: ${account['portfolio_value']:,.2f}")
        if positions:
            for sym, pos in positions.items():
                logger.info(
                    f"  {sym}: {pos['qty']} shares | "
                    f"entry=${pos['avg_entry_price']:.2f} | "
                    f"P&L=${pos['unrealized_pl']:+,.2f}"
                )
        else:
            logger.info("  No open positions")
        logger.info("-" * 50)

    def run_live(self):
        """Main loop: runs every market day at 3:45 PM ET."""
        mode = "LIVE" if self.live else "paper"
        logger.info(f"Equity trader ({mode} mode) started. Waiting for run time...")
        while True:
            self.scheduler.wait_until_run_time()
            self.run_once()
            logger.info("Sleeping for 23 hours before next cycle...")
            time.sleep(23 * 60 * 60)


PaperTrader = LiveTrader  # backward-compat alias


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Equity trader — paper or live")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Connect to the live Alpaca account instead of paper trading (real money)",
    )
    args = parser.parse_args()

    if args.live:
        print("=" * 60)
        print("  WARNING: --live flag detected")
        print("  This will place REAL orders with REAL money.")
        print("=" * 60)
        if input("  Type 'yes' to confirm: ").strip().lower() != "yes":
            print("Aborted.")
            sys.exit(0)

    trader = LiveTrader(symbols=["AAPL", "MSFT", "NVDA"], live=args.live)
    trader.run_live()
