import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np
from backtest.metrics import compute_all, max_drawdown


def plot_tearsheet(
    equity_curve: pd.Series,
    trades: pd.DataFrame,
    signals: pd.Series,
    price_series: pd.Series,
    strategy_name: str,
    symbol: str,
    initial_capital: float,
    save_path: str = None
):
    metrics = compute_all(equity_curve, trades, initial_capital)

    fig = plt.figure(figsize=(16, 14))
    fig.suptitle(f"{strategy_name} — {symbol}", fontsize=16, fontweight="bold")
    gs = gridspec.GridSpec(4, 2, figure=fig, hspace=0.45, wspace=0.3)

    # 1. Equity Curve
    ax1 = fig.add_subplot(gs[0, :])
    ax1.plot(equity_curve.index, equity_curve.values, color="steelblue", linewidth=1.5)
    ax1.axhline(initial_capital, color="gray", linestyle="--", linewidth=0.8)
    ax1.set_title("Portfolio Equity Curve")
    ax1.set_ylabel("Portfolio Value ($)")
    ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"${x:,.0f}"))

    if len(trades) > 0:
        for _, t in trades.iterrows():
            color = "green" if t["pnl"] > 0 else "red"
            if t["exit_date"] in equity_curve.index:
                ax1.axvline(t["exit_date"], color=color, alpha=0.15, linewidth=0.8)

    # 2. Drawdown
    ax2 = fig.add_subplot(gs[1, :])
    rolling_max = equity_curve.cummax()
    drawdown = (equity_curve - rolling_max) / rolling_max * 100
    ax2.fill_between(drawdown.index, drawdown.values, 0, color="crimson", alpha=0.4)
    ax2.set_title("Drawdown (%)")
    ax2.set_ylabel("Drawdown (%)")

    # 3. Price + Signals
    ax3 = fig.add_subplot(gs[2, :])
    ax3.plot(price_series.index, price_series.values, color="black", linewidth=1, label="Price")

    if len(trades) > 0:
        longs = trades[trades["side"] == "long"]
        shorts = trades[trades["side"] == "short"]
        for _, t in longs.iterrows():
            if t["entry_date"] in price_series.index:
                ax3.axvline(t["entry_date"], color="green", alpha=0.3, linewidth=0.8)
        for _, t in shorts.iterrows():
            if t["entry_date"] in price_series.index:
                ax3.axvline(t["entry_date"], color="red", alpha=0.3, linewidth=0.8)

    ax3.set_title("Price with Trade Entries (green=long, red=short)")
    ax3.set_ylabel("Price ($)")

    # 4. Monthly Returns
    ax4 = fig.add_subplot(gs[3, 0])
    monthly = equity_curve.resample("ME").last().pct_change().dropna() * 100
    ax4.bar(
        range(len(monthly)),
        monthly.values,
        color=["green" if r > 0 else "red" for r in monthly.values],
        alpha=0.7
    )
    ax4.axhline(0, color="black", linewidth=0.8)
    ax4.set_title("Monthly Returns (%)")
    ax4.set_xticks(range(len(monthly)))
    ax4.set_xticklabels(
        [d.strftime("%b %y") for d in monthly.index],
        rotation=45, fontsize=7
    )

    # 5. Trade P&L
    ax5 = fig.add_subplot(gs[3, 1])
    if len(trades) > 0:
        colors = ["green" if p > 0 else "red" for p in trades["pnl"]]
        ax5.bar(range(len(trades)), trades["pnl"].values, color=colors, alpha=0.7)
        ax5.axhline(0, color="black", linewidth=0.8)
        ax5.set_title("P&L per Trade ($)")
        ax5.set_xlabel("Trade #")
        ax5.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"${x:,.0f}"))
    else:
        ax5.text(0.5, 0.5, "No trades", ha="center", va="center")
        ax5.set_title("P&L per Trade")

    plt.tight_layout(rect=[0, 0, 1, 0.97])

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches="tight")
        print(f"Tearsheet saved to {save_path}")

    plt.show()

    print(f"\n{'='*40}")
    print(f"  BACKTEST RESULTS: {strategy_name} | {symbol}")
    print(f"{'='*40}")
    for k, v in metrics.items():
        print(f"  {k:<20} {v}")
    print(f"{'='*40}\n")

    return metrics
