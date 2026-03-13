import pandas as pd
import numpy as np
from backtest.position import PositionSizer
from strategy.base import BaseStrategy


class BacktestEngine:
    """
    Event-driven backtesting engine.

    Key design decisions:
        - Signals are generated on bar close (we see today's close)
        - Trades execute at NEXT bar's open (no look-ahead bias)
        - Commissions + slippage are applied on every fill
        - Tracks a full equity curve and trade log for analysis
    """

    def __init__(
        self,
        initial_capital: float = 100_000,
        commission: float = 0.001,
        slippage: float = 0.0005,
        sizer: PositionSizer = None
    ):
        self.initial_capital = initial_capital
        self.commission = commission
        self.slippage = slippage
        self.sizer = sizer or PositionSizer(mode="percent", percent=0.95)

    def run(self, df: pd.DataFrame, strategy: BaseStrategy) -> dict:
        df = df.copy().reset_index(drop=True)
        signals = strategy.generate_signals(df)

        cash = self.initial_capital
        shares = 0
        position = 0
        entry_price = 0.0
        entry_date = None

        equity_curve = []
        trades = []

        for i in range(len(df)):
            date = df["date"].iloc[i]
            close = df["close"].iloc[i]
            open_ = df["open"].iloc[i] if "open" in df.columns else close

            # For long positions shares is an asset; for short positions it's a liability.
            portfolio_value = cash + shares * close * position if position != 0 else cash
            equity_curve.append({"date": date, "value": portfolio_value})

            if i == 0:
                continue
            signal = signals.iloc[i - 1]

            if signal != position:
                # Close existing position
                if position != 0 and shares != 0:
                    fill_price = self._fill_price(open_, side="sell" if position == 1 else "buy")
                    proceeds = shares * fill_price
                    cost = proceeds * self.commission
                    cash += proceeds - cost if position == 1 else -(proceeds + cost)

                    pnl = (fill_price - entry_price) * shares * position
                    trades.append({
                        "entry_date":  entry_date,
                        "exit_date":   date,
                        "side":        "long" if position == 1 else "short",
                        "entry_price": entry_price,
                        "exit_price":  fill_price,
                        "shares":      shares,
                        "pnl":         pnl,
                        "return":      pnl / (entry_price * shares)
                    })
                    shares = 0

                # Open new position
                if signal != 0:
                    returns_so_far = df["close"].pct_change().iloc[:i]
                    shares = self.sizer.get_position_size(
                        portfolio_value=cash,
                        price=open_,
                        returns_series=returns_so_far
                    )

                    if shares > 0:
                        fill_price = self._fill_price(open_, side="buy" if signal == 1 else "sell")
                        cost = shares * fill_price * self.commission

                        if signal == 1:
                            cash -= shares * fill_price + cost
                        else:
                            cash += shares * fill_price - cost

                        entry_price = fill_price
                        entry_date = date

                position = signal

        # Close any open position at end
        if position != 0 and shares != 0:
            last_close = df["close"].iloc[-1]
            fill_price = self._fill_price(last_close, side="sell" if position == 1 else "buy")
            proceeds = shares * fill_price
            cost = proceeds * self.commission
            cash += proceeds - cost if position == 1 else -(proceeds + cost)

            pnl = (fill_price - entry_price) * shares * position
            trades.append({
                "entry_date":  entry_date,
                "exit_date":   df["date"].iloc[-1],
                "side":        "long" if position == 1 else "short",
                "entry_price": entry_price,
                "exit_price":  fill_price,
                "shares":      shares,
                "pnl":         pnl,
                "return":      pnl / (entry_price * shares)
            })

        equity_df = pd.DataFrame(equity_curve).set_index("date")["value"]
        trades_df = pd.DataFrame(trades) if trades else pd.DataFrame(
            columns=["entry_date", "exit_date", "side", "entry_price",
                     "exit_price", "shares", "pnl", "return"]
        )

        return {
            "equity_curve": equity_df,
            "trades":       trades_df,
            "signals":      signals,
        }

    def _fill_price(self, price: float, side: str) -> float:
        if side == "buy":
            return price * (1 + self.slippage)
        else:
            return price * (1 - self.slippage)
