# Automated Trading System

A modular algorithmic trading system built in Python, covering data ingestion, strategy logic, backtesting, paper trading via Alpaca, and options trading.

## Project Structure

```
trading-system/
├── config/
│   └── settings.py              # API keys, watchlist, data config
├── data/
│   ├── fetcher.py               # Fetch OHLCV data (Alpaca or yfinance)
│   ├── storage.py               # Save/load Parquet files
│   └── pipeline.py              # Orchestrate fetch + feature engineering
├── strategy/
│   ├── base.py                  # Abstract base class
│   ├── mean_reversion.py        # Z-score mean reversion
│   ├── momentum.py              # Dual MA crossover
│   ├── combined.py              # Agreement/weighted combiner
│   └── test_signals.py          # Visual signal sanity check
├── backtest/
│   ├── engine.py                # Core simulation loop
│   ├── metrics.py               # Sharpe, Sortino, drawdown, etc.
│   ├── position.py              # Position sizing
│   ├── report.py                # Tearsheet visualization
│   └── run_backtest.py          # Run all strategies
├── execution/
│   ├── broker.py                # Alpaca API wrapper
│   ├── risk.py                  # Pre-trade risk checks
│   └── order_manager.py         # Signal → order translation
├── live/
│   ├── trader.py                # Main paper trading loop
│   ├── scheduler.py             # Market hours timing
│   ├── state.py                 # State persistence across restarts
│   └── dashboard.py             # CLI portfolio monitor
├── options/
│   ├── broker.py                # Options-specific Alpaca wrapper
│   ├── chain.py                 # Option chain fetching
│   ├── greeks.py                # Greeks calculation
│   ├── models.py                # OptionSignal and data models
│   ├── order_manager.py         # Signal → options order translation
│   ├── risk.py                  # Options pre-trade risk checks
│   ├── state.py                 # Options state persistence
│   ├── trader.py                # Daily options paper trading loop
│   └── strategies/
│       ├── base.py              # Abstract base class
│       ├── covered_call.py      # Covered call strategy
│       ├── iron_condor.py       # Iron condor strategy
│       ├── long_straddle.py     # Long straddle strategy
│       └── protective_put.py    # Protective put strategy
├── logs/                        # Trade logs (auto-created)
├── data/raw/                    # Cached Parquet files (auto-created)
├── .env.example                 # API key template
├── requirements.txt
└── README.md
```

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API keys
```bash
cp .env.example .env
# Edit .env and add your Alpaca paper trading keys
# Get keys at: https://app.alpaca.markets (free)
```

### 3. Fetch historical data
```bash
python data/pipeline.py
```

### 4. Visualize signals
```bash
python strategy/test_signals.py
```

### 5. Run backtests
```bash
python backtest/run_backtest.py
```

### 6. Start paper trading (default — no real money)
```bash
# Terminal 1: Start the equity trader (fires at 3:45 PM ET each day)
python live/trader.py

# Terminal 2: Watch the dashboard
python live/dashboard.py
```

### 7. Start options paper trading
```bash
# Live loop (fires at 3:45 PM ET each day)
python -m options.trader

# Dry-run (fetch + signals, no orders submitted)
python -m options.trader --dry-run
```

### 8. Switch to live execution (real money — use with care)

1. Add your live Alpaca credentials to `.env`:
   ```
   ALPACA_LIVE_API_KEY=your_live_key
   ALPACA_LIVE_SECRET_KEY=your_live_secret
   ```

2. Run the equity trader in live mode:
   ```bash
   python live/trader.py --live
   ```

3. Run the options trader in live mode:
   ```bash
   python -m options.trader --live
   ```

4. Watch the live dashboard:
   ```bash
   python live/dashboard.py --live
   ```

All three commands prompt `Type 'yes' to confirm` before connecting to the live account.
Paper mode remains the default — omitting `--live` always uses paper credentials.

## Strategies

### Equity Strategies

| Strategy | Logic | Key Parameters |
|----------|-------|----------------|
| Mean Reversion | Z-score buy/sell when price deviates from rolling mean | `lookback=20`, `entry_z=1.5`, `exit_z=0.5` |
| Momentum | MA crossover (fast > slow = long) | `fast_window=10`, `slow_window=50` |
| Combined | Only trade when both strategies agree | `mode="agree"` or `"weighted"` |

### Options Strategies

| Strategy | Logic |
|----------|-------|
| Covered Call | Sell OTM calls against existing long equity positions |
| Protective Put | Buy OTM puts to hedge downside on long equity positions |
| Long Straddle | Buy ATM call + put to profit from large moves in either direction |
| Iron Condor | Sell OTM call spread + OTM put spread to profit from low volatility |

## Risk Controls

### Equity
- Max position size: 25% of portfolio per symbol
- Daily loss limit: 3% drawdown halts trading for the day
- Max open positions: 5 simultaneous
- All orders require pre-trade risk approval

### Options
- Minimum DTE: 5 days (avoids gamma risk near expiry)
- Max contracts per symbol: 10
- Max options premium: 20% of total portfolio value
- All signals require pre-trade risk approval

## Roadmap

- [x] Step 1: Data Pipeline
- [x] Step 2: Strategy Logic
- [x] Step 3: Backtesting Engine
- [x] Step 4: Paper Trading (Equity)
- [x] Step 5: Options Trading
- [x] Step 6: Live Execution
