"""
Option chain fetching and contract selection.

Uses yfinance to pull the chain (free, includes IV and sometimes delta),
then applies Black-Scholes to fill in any missing delta values.
"""
import math
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta

from options.greeks import bs_delta
from config.settings import OPTIONS_DTE_TARGET, OPTIONS_RISK_FREE_RATE


def get_chain(symbol: str, expiry_target_dte: int = OPTIONS_DTE_TARGET) -> dict:
    """
    Fetch the option chain for *symbol*, selecting the expiry closest to
    *expiry_target_dte* calendar days from today.

    Returns
    -------
    {
        "calls": DataFrame,
        "puts":  DataFrame,
        "expiry": "2026-03-20",
        "dte":   28,
        "spot":  196.50,
    }
    Each DataFrame has columns:
        strike, bid, ask, mid, impliedVolatility, openInterest, volume, delta
    """
    ticker = yf.Ticker(symbol)
    expirations = ticker.options
    if not expirations:
        raise ValueError(f"No options available for {symbol}")

    today = datetime.now().date()
    target_date = today + timedelta(days=expiry_target_dte)
    best_expiry = min(
        expirations,
        key=lambda e: abs((datetime.strptime(e, "%Y-%m-%d").date() - target_date).days),
    )
    dte = (datetime.strptime(best_expiry, "%Y-%m-%d").date() - today).days

    chain = ticker.option_chain(best_expiry)

    # Prefer fast_info for speed; fall back to info dict
    try:
        spot = ticker.fast_info["lastPrice"]
    except Exception:
        spot = ticker.info.get("regularMarketPrice", 0.0)

    calls = _clean_chain(chain.calls, spot, dte, "call")
    puts  = _clean_chain(chain.puts,  spot, dte, "put")

    return {"calls": calls, "puts": puts, "expiry": best_expiry, "dte": dte, "spot": spot}


def _clean_chain(df: pd.DataFrame, spot: float, dte: int, option_type: str) -> pd.DataFrame:
    df = df.copy()
    T = max(dte, 1) / 365.0
    r = OPTIONS_RISK_FREE_RATE

    df["mid"] = (df["bid"] + df["ask"]) / 2
    # Fall back to lastPrice where bid/ask spread is zero
    df["mid"] = df["mid"].where(df["mid"] > 0, df["lastPrice"])

    # Compute delta via BS when not provided by yfinance
    deltas = []
    for _, row in df.iterrows():
        iv = row.get("impliedVolatility", 0.0) or 0.0
        if iv > 0 and spot > 0:
            d = bs_delta(spot, row["strike"], T, r, iv, option_type)
        else:
            d = 0.0
        deltas.append(round(d, 4))
    df["delta"] = deltas

    keep = ["strike", "bid", "ask", "mid", "impliedVolatility", "openInterest", "volume", "delta"]
    existing = [c for c in keep if c in df.columns]
    return df[existing].reset_index(drop=True)


def select_contract(chain_df: pd.DataFrame, target_delta: float) -> pd.Series:
    """Return the row whose |delta| is closest to |target_delta|."""
    idx = (chain_df["delta"] - target_delta).abs().idxmin()
    return chain_df.loc[idx]


def build_osi_symbol(underlying: str, expiry: str, option_type: str, strike: float) -> str:
    """
    Construct an OSI-format option symbol, e.g.
        underlying="AAPL", expiry="2026-03-20", type="call", strike=200.0
        → "AAPL  260320C00200000"
    The root is left-padded to 6 characters with spaces.
    Strike is encoded as integer thousandths (200.0 → "00200000").
    """
    dt = datetime.strptime(expiry, "%Y-%m-%d")
    date_str = dt.strftime("%y%m%d")
    type_char = "C" if option_type == "call" else "P"
    strike_int = int(round(strike * 1000))
    strike_str = f"{strike_int:08d}"
    root = underlying.ljust(6)
    return f"{root}{date_str}{type_char}{strike_str}"


def atm_iv(chain: dict) -> float:
    """Return the implied volatility of the ATM call (nearest to spot)."""
    calls = chain["calls"]
    spot  = chain["spot"]
    if calls.empty or spot == 0:
        return 0.25
    idx = (calls["strike"] - spot).abs().idxmin()
    return float(calls.loc[idx, "impliedVolatility"] or 0.25)


def iv_percentile(iv_current: float, symbol: str, lookback_days: int = 252) -> float:
    """
    Approximate IV rank using the 52-week high/low of ATM IV.

    yfinance doesn't supply a historical IV series, so we proxy it with
    the 52-week range of the underlying's 20-day realised volatility.
    Returns a value in [0, 100].
    """
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="1y")
        if hist.empty:
            return 50.0
        rv = hist["Close"].pct_change().rolling(20).std() * math.sqrt(252)
        rv = rv.dropna()
        low, high = rv.min(), rv.max()
        if high == low:
            return 50.0
        return float((iv_current - low) / (high - low) * 100)
    except Exception:
        return 50.0
