import pandas as pd
import numpy as np


def sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.05, periods_per_year: int = 252) -> float:
    rf_per_period = risk_free_rate / periods_per_year
    excess = returns - rf_per_period
    if excess.std() == 0:
        return 0.0
    return float((excess.mean() / excess.std()) * np.sqrt(periods_per_year))


def sortino_ratio(returns: pd.Series, risk_free_rate: float = 0.05, periods_per_year: int = 252) -> float:
    rf_per_period = risk_free_rate / periods_per_year
    excess = returns - rf_per_period
    downside = excess[excess < 0].std()
    if downside == 0:
        return 0.0
    return float((excess.mean() / downside) * np.sqrt(periods_per_year))


def max_drawdown(equity_curve: pd.Series) -> float:
    rolling_max = equity_curve.cummax()
    drawdown = (equity_curve - rolling_max) / rolling_max
    return float(drawdown.min())


def calmar_ratio(equity_curve: pd.Series, periods_per_year: int = 252) -> float:
    returns = equity_curve.pct_change().dropna()
    annual_return = (1 + returns.mean()) ** periods_per_year - 1
    mdd = abs(max_drawdown(equity_curve))
    if mdd == 0:
        return 0.0
    return float(annual_return / mdd)


def win_rate(trades: pd.DataFrame) -> float:
    if len(trades) == 0:
        return 0.0
    return float((trades["pnl"] > 0).mean())


def profit_factor(trades: pd.DataFrame) -> float:
    gross_profit = trades[trades["pnl"] > 0]["pnl"].sum()
    gross_loss = abs(trades[trades["pnl"] < 0]["pnl"].sum())
    if gross_loss == 0:
        return float("inf")
    return float(gross_profit / gross_loss)


def compute_all(equity_curve: pd.Series, trades: pd.DataFrame, initial_capital: float) -> dict:
    returns = equity_curve.pct_change().dropna()
    total_return = (equity_curve.iloc[-1] / initial_capital) - 1
    n_years = len(returns) / 252
    cagr = (1 + total_return) ** (1 / n_years) - 1 if n_years > 0 else 0

    return {
        "Total Return":  f"{total_return:.2%}",
        "CAGR":          f"{cagr:.2%}",
        "Sharpe Ratio":  f"{sharpe_ratio(returns):.3f}",
        "Sortino Ratio": f"{sortino_ratio(returns):.3f}",
        "Max Drawdown":  f"{max_drawdown(equity_curve):.2%}",
        "Calmar Ratio":  f"{calmar_ratio(equity_curve):.3f}",
        "Win Rate":      f"{win_rate(trades):.2%}" if len(trades) > 0 else "N/A",
        "Profit Factor": f"{profit_factor(trades):.3f}" if len(trades) > 0 else "N/A",
        "Total Trades":  len(trades),
        "Final Value":   f"${equity_curve.iloc[-1]:,.2f}",
    }
