"""
Shared yfinance access layer (Phase 1.5).

Single place for all yfinance/technical-indicator access, so both the ETF
confirmation signal (this phase) and the future breadth signal (Phase 2
Priority 1 — SMA20/50 across sub-industry member stocks) reuse the same
batched fetch + cache logic instead of each reimplementing it.

Rate-limiting note: unlike the Finviz/Yahoo-RSS scraping code (which is
necessarily sequential, one HTTP request per page, hence the human-like
1.8-3.5s delays — see NFR-03 / L3 in the project context doc), yfinance
exposes a genuine batch endpoint. We fetch ALL requested tickers in a
single yf.download() call rather than looping per-ticker, and cache each
ticker's technicals for ETF_CACHE_HOURS so re-running `scan` more than
once in a day doesn't re-hit Yahoo for the same data.
"""

import pandas as pd
import yfinance as yf

from config import ETF_SMA_SHORT, ETF_SMA_LONG, ETF_RSI_PERIOD, ETF_CACHE_HOURS, ETF_MAP_PATH
from data.cache_manager import load_cache, save_cache

_TECHNICALS_CACHE_PREFIX = 'yf_technicals_'


# ── Sub-industry -> ETF map ───────────────────────────────────────────────────

def load_etf_map() -> dict[str, str]:
    """
    Load the hand-curated sub-industry -> ETF ticker map.
    Keys starting with '_' (e.g. '_comment') are metadata, not sub-industries,
    and are skipped. Returns {} if the file is missing or malformed — the
    ETF confirmation feature degrades gracefully (no ETF shown) rather than
    crashing the scan.
    """
    import json

    try:
        with open(ETF_MAP_PATH, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        return {k: v for k, v in raw.items() if not k.startswith('_')}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def get_etf_for_subindustry(name: str, etf_map: dict[str, str] | None = None) -> str | None:
    """Look up the proxy ETF ticker for a sub-industry name, or None if unmapped."""
    if etf_map is None:
        etf_map = load_etf_map()
    return etf_map.get(name)


# ── Technicals (SMA / RSI) ────────────────────────────────────────────────────

def _compute_rsi(closes: pd.Series, period: int = 14) -> float | None:
    """Standard Wilder-style RSI over the last `period` days."""
    if len(closes) < period + 1:
        return None
    delta = closes.diff().dropna()
    gain  = delta.clip(lower=0)
    loss  = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period).mean().iloc[-1]
    avg_loss = loss.rolling(window=period).mean().iloc[-1]
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 2)


def _technicals_from_history(hist: pd.DataFrame) -> dict | None:
    """Given a single-ticker OHLCV DataFrame, compute the technicals dict."""
    if hist is None or hist.empty or 'Close' not in hist:
        return None

    closes = hist['Close'].dropna()
    if closes.empty:
        return None

    price = float(closes.iloc[-1])
    sma_short = float(closes.rolling(window=ETF_SMA_SHORT).mean().iloc[-1]) \
        if len(closes) >= ETF_SMA_SHORT else None
    sma_long = float(closes.rolling(window=ETF_SMA_LONG).mean().iloc[-1]) \
        if len(closes) >= ETF_SMA_LONG else None
    rsi = _compute_rsi(closes, ETF_RSI_PERIOD)

    change_pct = None
    if len(closes) >= 2:
        prev = float(closes.iloc[-2])
        if prev:
            change_pct = round((price - prev) / prev * 100.0, 2)

    avg_volume = None
    if 'Volume' in hist and not hist['Volume'].dropna().empty:
        avg_volume = float(hist['Volume'].dropna().tail(20).mean())

    return {
        'price':      round(price, 2),
        'change_pct': change_pct,
        'sma_short':  round(sma_short, 2) if sma_short is not None else None,
        'sma_long':   round(sma_long, 2) if sma_long is not None else None,
        'rsi':        rsi,
        'avg_volume': round(avg_volume, 0) if avg_volume is not None else None,
    }


def get_technicals_batch(tickers: list[str], period: str = '3mo') -> dict[str, dict]:
    """
    Fetch technicals (price, today's % change, SMA20, SMA50, RSI14, avg volume)
    for multiple tickers in ONE batched request, using per-ticker cache first.

    Returns { ticker: technicals_dict }. Tickers that fail to fetch or have
    insufficient history are simply omitted from the result — callers should
    treat a missing key the same as "no ETF mapped" (graceful fallback).
    """
    tickers = list(dict.fromkeys(t for t in tickers if t))  # dedupe, preserve order
    if not tickers:
        return {}

    results: dict[str, dict] = {}
    to_fetch: list[str] = []

    for t in tickers:
        cached = load_cache(f"{_TECHNICALS_CACHE_PREFIX}{t}", max_age_hours=ETF_CACHE_HOURS)
        if cached is not None:
            results[t] = cached
        else:
            to_fetch.append(t)

    if to_fetch:
        try:
            data = yf.download(
                to_fetch,
                period=period,
                group_by='ticker',
                threads=True,
                progress=False,
                auto_adjust=True,
            )
        except Exception:
            data = None

        if data is not None and not data.empty:
            for t in to_fetch:
                try:
                    hist = data[t] if len(to_fetch) > 1 else data
                    tech = _technicals_from_history(hist)
                except (KeyError, TypeError):
                    tech = None

                if tech is not None:
                    results[t] = tech
                    save_cache(f"{_TECHNICALS_CACHE_PREFIX}{t}", tech)

    return results
