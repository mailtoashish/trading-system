from datetime import datetime, time
import pytz
import time as time_module
import logging

logger = logging.getLogger(__name__)
ET = pytz.timezone("America/New_York")


class MarketScheduler:
    """
    Controls when the trading loop runs.

    Strategy: run once per day at 3:45 PM ET (15 min before close).
    This gives end-of-day prices for signal generation while
    still having time to fill orders before close.
    """

    MARKET_OPEN  = time(9, 30)
    MARKET_CLOSE = time(16, 0)
    RUN_TIME     = time(15, 45)

    def is_market_hours(self) -> bool:
        now = datetime.now(ET).time()
        return self.MARKET_OPEN <= now <= self.MARKET_CLOSE

    def is_run_time(self, window_seconds: int = 60) -> bool:
        now = datetime.now(ET)
        run_dt = now.replace(
            hour=self.RUN_TIME.hour,
            minute=self.RUN_TIME.minute,
            second=0, microsecond=0
        )
        delta = abs((now - run_dt).total_seconds())
        return delta <= window_seconds

    def wait_until_run_time(self):
        while not self.is_run_time():
            now = datetime.now(ET)
            logger.info(f"Waiting... ET: {now.strftime('%H:%M:%S')}")
            time_module.sleep(30)
