"""
Black-Scholes option pricing and Greeks.

All functions use annualised inputs:
    S     — current underlying price
    K     — strike price
    T     — time to expiry in years  (days / 365)
    r     — continuous risk-free rate (e.g. 0.05 for 5 %)
    sigma — implied volatility (e.g. 0.25 for 25 %)
"""
import math
import numpy as np
from scipy.stats import norm


def bs_delta(S: float, K: float, T: float, r: float, sigma: float, option_type: str) -> float:
    """Black-Scholes delta.  Call delta ∈ (0, 1), put delta ∈ (-1, 0)."""
    if T <= 0 or sigma <= 0:
        if option_type == "call":
            return 1.0 if S > K else 0.0
        return -1.0 if S < K else 0.0
    d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    if option_type == "call":
        return float(norm.cdf(d1))
    return float(norm.cdf(d1) - 1)


def bs_price(S: float, K: float, T: float, r: float, sigma: float, option_type: str) -> float:
    """Black-Scholes theoretical option price."""
    if T <= 0:
        return max(S - K, 0.0) if option_type == "call" else max(K - S, 0.0)
    d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    if option_type == "call":
        return float(S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2))
    return float(K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1))


def bs_vega(S: float, K: float, T: float, r: float, sigma: float) -> float:
    """Vega: sensitivity of option price to a 1-unit change in sigma."""
    if T <= 0 or sigma <= 0:
        return 0.0
    d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    return float(S * norm.pdf(d1) * math.sqrt(T))


def implied_vol(
    market_price: float,
    S: float,
    K: float,
    T: float,
    r: float,
    option_type: str,
    max_iter: int = 100,
    tol: float = 1e-6,
) -> float:
    """Newton-Raphson implied volatility solver.  Returns 0.0 if it fails."""
    if T <= 0 or market_price <= 0:
        return 0.0
    intrinsic = max(S - K, 0.0) if option_type == "call" else max(K - S, 0.0)
    if market_price <= intrinsic:
        return 0.0

    sigma = 0.25  # initial guess
    for _ in range(max_iter):
        price = bs_price(S, K, T, r, sigma, option_type)
        vega = bs_vega(S, K, T, r, sigma)
        if vega == 0:
            break
        diff = price - market_price
        if abs(diff) < tol:
            break
        sigma -= diff / vega
        sigma = max(sigma, 1e-4)
    return sigma
