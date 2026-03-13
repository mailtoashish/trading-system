from data.pipeline import run_pipeline
from strategy.mean_reversion import MeanReversionStrategy
from strategy.momentum import MomentumStrategy
from strategy.combined import CombinedStrategy
from backtest.engine import BacktestEngine
from backtest.position import PositionSizer
from backtest.report import plot_tearsheet


def run(symbol: str, strategy, label: str, initial_capital: float = 100_000):
    data = run_pipeline(symbols=[symbol], use_cache=True)
    df = data[symbol]
    price_series = df.set_index("date")["close"]

    engine = BacktestEngine(
        initial_capital=initial_capital,
        commission=0.001,
        slippage=0.0005,
        sizer=PositionSizer(mode="percent", percent=0.95)
    )
    results = engine.run(df, strategy)

    metrics = plot_tearsheet(
        equity_curve=results["equity_curve"],
        trades=results["trades"],
        signals=results["signals"],
        price_series=price_series,
        strategy_name=label,
        symbol=symbol,
        initial_capital=initial_capital,
        save_path=f"backtest_{symbol}_{label.replace(' ', '_')}.png"
    )
    return results, metrics


if __name__ == "__main__":
    SYMBOL = "AAPL"
    CAPITAL = 100_000

    run(SYMBOL, MeanReversionStrategy(lookback=20, entry_z=1.5, exit_z=0.5),
        label="Mean Reversion", initial_capital=CAPITAL)

    run(SYMBOL, MomentumStrategy(fast_window=10, slow_window=50),
        label="Momentum", initial_capital=CAPITAL)

    run(SYMBOL, CombinedStrategy(mode="agree"),
        label="Combined", initial_capital=CAPITAL)
