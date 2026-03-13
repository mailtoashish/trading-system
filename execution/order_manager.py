import logging
from execution.broker import AlpacaBroker
from execution.risk import RiskManager

logger = logging.getLogger(__name__)


class OrderManager:
    """
    Translates strategy signals into broker orders.

    Signal transitions handled:
        0 → +1  :  buy (go long)
        0 → -1  :  sell short
       +1 →  0  :  close long
       -1 →  0  :  close short
       +1 → -1  :  close long then sell short
       -1 → +1  :  close short then buy long
    """

    def __init__(self, broker: AlpacaBroker, risk: RiskManager):
        self.broker = broker
        self.risk = risk

    def execute_signal(
        self,
        symbol: str,
        new_signal: int,
        current_position: int,
        shares_to_trade: int
    ) -> dict:
        if new_signal == current_position:
            return None

        account = self.broker.get_account()
        positions = self.broker.get_positions()
        price = self.broker.get_latest_price(symbol)

        # Close existing position first
        if current_position != 0 and symbol in positions:
            logger.info(f"Closing {current_position} position in {symbol}")
            self.broker.close_position(symbol)

        # Open new position
        if new_signal != 0:
            side = "buy" if new_signal == 1 else "sell"

            passed, reason = self.risk.check_all(
                symbol=symbol,
                qty=shares_to_trade,
                price=price,
                account=account,
                positions=positions,
                side=side
            )

            if not passed:
                logger.warning(f"Order blocked by risk manager: {reason}")
                return None

            return self.broker.place_market_order(symbol, shares_to_trade, side)

        return None
