"""
OptionsBroker
-------------
Extends AlpacaBroker with options-specific API calls:
  - Fetch option contracts from Alpaca
  - Submit single-leg and multi-leg options orders
  - Query open option positions
  - Close individual option positions
"""
import logging
from execution.broker import AlpacaBroker

logger = logging.getLogger(__name__)

# Map our intent strings → alpaca-py PositionIntent enum values
_INTENT_MAP = {
    "buy_to_open":   "buy_to_open",
    "buy_to_close":  "buy_to_close",
    "sell_to_open":  "sell_to_open",
    "sell_to_close": "sell_to_close",
}


class OptionsBroker(AlpacaBroker):
    """Adds options order execution on top of the existing AlpacaBroker."""

    def __init__(self, live: bool = False):
        super().__init__(live=live)

    # ------------------------------------------------------------------ #
    #  Chain lookup                                                        #
    # ------------------------------------------------------------------ #

    def get_option_contracts(
        self,
        underlying_symbol: str,
        expiration_date: str = None,
        option_type: str = None,
    ) -> list:
        """
        Fetch option contracts from Alpaca for a given underlying.

        Parameters
        ----------
        underlying_symbol : e.g. "AAPL"
        expiration_date   : "2026-03-20"  (optional)
        option_type       : "call" | "put"  (optional)
        """
        from alpaca.trading.requests import GetOptionContractsRequest
        from alpaca.trading.enums import ContractType

        params = {"underlying_symbols": [underlying_symbol]}
        if expiration_date:
            params["expiration_date"] = expiration_date
        if option_type:
            params["type"] = ContractType.CALL if option_type == "call" else ContractType.PUT

        req = GetOptionContractsRequest(**params)
        response = self.trading.get_option_contracts(req)
        return response.option_contracts if response else []

    # ------------------------------------------------------------------ #
    #  Order submission                                                    #
    # ------------------------------------------------------------------ #

    def place_option_order(
        self,
        contract_symbol: str,
        qty: int,
        side: str,
        position_intent: str,
    ) -> dict:
        """Submit a single-leg options market order (day order)."""
        from alpaca.trading.requests import MarketOrderRequest
        from alpaca.trading.enums import OrderSide, TimeInForce, PositionIntent

        intent_enum = PositionIntent(position_intent)
        order_side  = OrderSide.BUY if side == "buy" else OrderSide.SELL

        req = MarketOrderRequest(
            symbol=contract_symbol,
            qty=qty,
            side=order_side,
            time_in_force=TimeInForce.DAY,
            position_intent=intent_enum,
        )
        order = self.trading.submit_order(req)
        logger.info(
            f"Option order: {position_intent.upper()} {qty}x {contract_symbol} | id={order.id}"
        )
        return {
            "id":              str(order.id),
            "contract_symbol": contract_symbol,
            "qty":             qty,
            "side":            side,
            "position_intent": position_intent,
            "status":          order.status.value,
        }

    def place_multileg_order(self, legs: list) -> dict:
        """
        Submit a multi-leg options order (straddle, iron condor, spread).

        Each element of *legs* must be a dict with:
            contract_symbol, qty, side, position_intent
        """
        from alpaca.trading.requests import MarketOrderRequest, OptionLegRequest
        from alpaca.trading.enums import OrderSide, TimeInForce, PositionIntent

        leg_requests = [
            OptionLegRequest(
                symbol=leg["contract_symbol"],
                ratio_qty=leg["qty"],
                side=OrderSide.BUY if leg["side"] == "buy" else OrderSide.SELL,
                position_intent=PositionIntent(leg["position_intent"]),
            )
            for leg in legs
        ]

        # For multi-leg the top-level qty=1; actual sizing lives in ratio_qty
        req = MarketOrderRequest(
            qty=1,
            side=OrderSide.BUY,
            time_in_force=TimeInForce.DAY,
            legs=leg_requests,
        )
        order = self.trading.submit_order(req)
        logger.info(f"Multi-leg option order: {len(legs)} legs | id={order.id}")
        return {
            "id":     str(order.id),
            "legs":   len(legs),
            "status": order.status.value,
        }

    # ------------------------------------------------------------------ #
    #  Position queries                                                    #
    # ------------------------------------------------------------------ #

    def get_option_positions(self) -> list:
        """
        Return all open options positions.
        Options contracts have OSI symbols longer than 6 characters,
        which distinguishes them from equity tickers.
        """
        all_positions = self.trading.get_all_positions()
        return [
            {
                "symbol":          p.symbol,
                "qty":             int(float(p.qty)),
                "avg_entry_price": float(p.avg_entry_price),
                "market_value":    float(p.market_value),
                "unrealized_pl":   float(p.unrealized_pl),
                "side":            p.side.value,
            }
            for p in all_positions
            if len(p.symbol) > 6
        ]

    def close_option_position(self, contract_symbol: str, qty: int = None):
        """Close an existing option position (full or partial)."""
        if qty:
            self.trading.close_position(contract_symbol, qty=qty)
        else:
            self.trading.close_position(contract_symbol)
        logger.info(f"Closed option position: {contract_symbol}")
