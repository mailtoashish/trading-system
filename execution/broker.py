import logging
import pandas as pd
from datetime import datetime, timedelta
from config.settings import (
    ALPACA_PAPER_API_KEY, ALPACA_PAPER_SECRET_KEY,
    ALPACA_LIVE_API_KEY,  ALPACA_LIVE_SECRET_KEY,
)

logger = logging.getLogger(__name__)


class AlpacaBroker:
    """
    Wrapper around Alpaca's trading and data APIs.
    All broker communication goes through this class.
    """

    def __init__(self, live: bool = False):
        from alpaca.trading.client import TradingClient
        from alpaca.data.historical import StockHistoricalDataClient

        self.live = live

        if live:
            api_key    = ALPACA_LIVE_API_KEY
            secret_key = ALPACA_LIVE_SECRET_KEY
            if not api_key or not secret_key:
                raise EnvironmentError(
                    "Live trading requires ALPACA_LIVE_API_KEY and "
                    "ALPACA_LIVE_SECRET_KEY to be set in .env"
                )
        else:
            api_key    = ALPACA_PAPER_API_KEY
            secret_key = ALPACA_PAPER_SECRET_KEY

        self.trading = TradingClient(api_key, secret_key, paper=not live)
        self.data    = StockHistoricalDataClient(api_key, secret_key)
        mode = "LIVE" if live else "paper"
        logger.info(f"Connected to Alpaca {mode} trading account")

    # ------------------------------------------------------------------ #
    #  Account Info                                                        #
    # ------------------------------------------------------------------ #

    def get_account(self) -> dict:
        acc = self.trading.get_account()
        return {
            "equity":          float(acc.equity),
            "cash":            float(acc.cash),
            "buying_power":    float(acc.buying_power),
            "portfolio_value": float(acc.portfolio_value),
        }

    def get_positions(self) -> dict:
        positions = self.trading.get_all_positions()
        return {
            p.symbol: {
                "qty":             int(p.qty),
                "avg_entry_price": float(p.avg_entry_price),
                "market_value":    float(p.market_value),
                "unrealized_pl":   float(p.unrealized_pl),
                "side":            p.side.value
            }
            for p in positions
        }

    # ------------------------------------------------------------------ #
    #  Market Data                                                         #
    # ------------------------------------------------------------------ #

    def get_latest_price(self, symbol: str) -> float:
        from alpaca.data.requests import StockLatestBarRequest
        req = StockLatestBarRequest(symbol_or_symbols=symbol)
        bar = self.data.get_stock_latest_bar(req)
        return float(bar[symbol].close)

    def get_recent_bars(self, symbol: str, days: int = 60) -> pd.DataFrame:
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame

        end = datetime.now()
        start = end - timedelta(days=days + 10)
        req = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame.Day,
            start=start,
            end=end,
            adjustment="all"
        )
        bars = self.data.get_stock_bars(req)
        df = bars[symbol].df.reset_index()
        df.columns = [c.lower() for c in df.columns]
        df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.tz_localize(None)
        df = df.rename(columns={"timestamp": "date"})
        return df.sort_values("date").reset_index(drop=True)

    def is_market_open(self) -> bool:
        clock = self.trading.get_clock()
        return clock.is_open

    # ------------------------------------------------------------------ #
    #  Order Execution                                                     #
    # ------------------------------------------------------------------ #

    def place_market_order(self, symbol: str, qty: int, side: str) -> dict:
        from alpaca.trading.requests import MarketOrderRequest
        from alpaca.trading.enums import OrderSide, TimeInForce

        order_side = OrderSide.BUY if side == "buy" else OrderSide.SELL
        req = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=order_side,
            time_in_force=TimeInForce.DAY
        )
        order = self.trading.submit_order(req)
        logger.info(f"Order submitted: {side.upper()} {qty} {symbol} | id={order.id}")
        return {
            "id":     str(order.id),
            "symbol": symbol,
            "qty":    qty,
            "side":   side,
            "status": order.status.value
        }

    def cancel_all_orders(self):
        self.trading.cancel_orders()
        logger.info("All open orders cancelled")

    def close_position(self, symbol: str):
        self.trading.close_position(symbol)
        logger.info(f"Closed position: {symbol}")

    def close_all_positions(self):
        self.trading.close_all_positions(cancel_orders=True)
        logger.info("All positions closed")

    def get_open_orders(self) -> list:
        from alpaca.trading.requests import GetOrdersRequest
        from alpaca.trading.enums import QueryOrderStatus
        req = GetOrdersRequest(status=QueryOrderStatus.OPEN)
        orders = self.trading.get_orders(req)
        return [{"id": str(o.id), "symbol": o.symbol,
                 "qty": int(o.qty), "side": o.side.value} for o in orders]
