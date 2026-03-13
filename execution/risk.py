import logging
logger = logging.getLogger(__name__)


class RiskManager:
    """
    Pre-trade risk checks. Every order must pass all checks before execution.

    Guards against:
        - Overconcentration in a single position
        - Trading when account is down too much (daily loss limit)
        - Placing orders that are too large relative to account
        - Too many open positions at once
    """

    def __init__(
        self,
        max_position_pct: float = 0.25,
        max_daily_loss_pct: float = 0.03,
        max_order_value_pct: float = 0.50,
        max_open_positions: int = 5
    ):
        self.max_position_pct = max_position_pct
        self.max_daily_loss_pct = max_daily_loss_pct
        self.max_order_value_pct = max_order_value_pct
        self.max_open_positions = max_open_positions
        self._start_of_day_equity = None

    def set_start_of_day_equity(self, equity: float):
        self._start_of_day_equity = equity

    def check_all(self, symbol, qty, price, account, positions, side) -> tuple:
        checks = [
            self._check_daily_loss(account),
            self._check_position_concentration(symbol, qty, price, account, positions, side),
            self._check_order_size(qty, price, account),
            self._check_max_positions(positions, symbol, side),
        ]
        for passed, reason in checks:
            if not passed:
                logger.warning(f"Risk check FAILED for {symbol}: {reason}")
                return False, reason
        return True, "OK"

    def _check_daily_loss(self, account) -> tuple:
        if self._start_of_day_equity is None:
            return True, "OK"
        loss_pct = (account["equity"] - self._start_of_day_equity) / self._start_of_day_equity
        if loss_pct < -self.max_daily_loss_pct:
            return False, f"Daily loss limit hit: {loss_pct:.2%}"
        return True, "OK"

    def _check_position_concentration(self, symbol, qty, price, account, positions, side) -> tuple:
        if side == "sell":
            return True, "OK"
        current_val = positions.get(symbol, {}).get("market_value", 0)
        new_val = current_val + qty * price
        pct = new_val / account["equity"]
        if pct > self.max_position_pct:
            return False, f"Position too large: {pct:.2%} > {self.max_position_pct:.2%}"
        return True, "OK"

    def _check_order_size(self, qty, price, account) -> tuple:
        order_value = qty * price
        pct = order_value / account["equity"]
        if pct > self.max_order_value_pct:
            return False, f"Order too large: ${order_value:,.0f} ({pct:.2%} of portfolio)"
        return True, "OK"

    def _check_max_positions(self, positions, symbol, side) -> tuple:
        if side == "sell":
            return True, "OK"
        open_count = len([s for s in positions if s != symbol])
        if open_count >= self.max_open_positions:
            return False, f"Too many open positions: {open_count}"
        return True, "OK"
