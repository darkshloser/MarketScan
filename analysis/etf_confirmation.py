"""
ETF confirmation scorer (Phase 1.5).

Given a sub-industry's proxy ETF technicals (from data/yfinance_client.py),
produces a confirmation label and an optional [0,100] score.

This is a SUPPLEMENTARY signal only. It does not drive the composite ranking
score unless config.ETF_CONFIRMATION_WEIGHT is explicitly raised above 0.00 —
the Finviz basket score (trend/change/volume/news) remains the primary driver,
per the Phase 1.5 plan's "supplement, not replace" decision. No display
formatting lives here — that belongs in output/renderer.py (NFR-05).
"""

CONFIRMED  = '✓ Confirmed'
MIXED      = '△ Mixed'
DIVERGING  = '✕ Diverging'
NO_ETF     = '— No ETF'

_LABEL_TO_SCORE = {
    CONFIRMED: 85.0,
    MIXED:     55.0,
    DIVERGING: 20.0,
    NO_ETF:    50.0,   # neutral — absence of a mapped ETF must not skew composite
}


def confirmation_label(technicals: dict | None) -> str:
    """
    Classify a sub-industry's proxy ETF technicals:

      '— No ETF'      no mapping exists, or the fetch failed
      '✓ Confirmed'   price above SMA(short) and SMA(long), RSI in 45-70 (healthy, not overbought)
      '△ Mixed'       above one MA but not both, RSI extended, or insufficient history to fully judge
      '✕ Diverging'   price below both SMAs while the sub-industry basket score is bullish —
                       a flag worth noticing, not a hard veto
    """
    if not technicals:
        return NO_ETF

    price     = technicals.get('price')
    sma_short = technicals.get('sma_short')
    sma_long  = technicals.get('sma_long')
    rsi       = technicals.get('rsi')

    if price is None or sma_short is None or sma_long is None:
        return MIXED   # not enough history to fully confirm either way

    above_short = price > sma_short
    above_long  = price > sma_long
    rsi_healthy = rsi is None or (45.0 <= rsi <= 70.0)

    if above_short and above_long and rsi_healthy:
        return CONFIRMED
    if not above_short and not above_long:
        return DIVERGING
    return MIXED


def etf_confirmation_score(technicals: dict | None) -> float:
    """[0,100] version for the optional weighted-in case (ETF_CONFIRMATION_WEIGHT > 0)."""
    return _LABEL_TO_SCORE[confirmation_label(technicals)]
