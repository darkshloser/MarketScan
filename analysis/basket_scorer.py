"""
Basket scorer — computes a 0–100 composite score for each sub-industry
using the data already provided by Finviz (no additional stock fetching needed
for Phase 1).

Score components:
  trend   (45%) → weighted average of 1W/1M/3M/6M/1Y performance
  change  (20%) → today's % change (immediate momentum)
  volume  (20%) → relative volume vs. historical average
  news    (15%) → 24h headline sentiment
"""

from config import TREND_WEIGHTS, SCORE_WEIGHTS
from analysis.news_scorer import news_score_to_modifier
from analysis.etf_confirmation import etf_confirmation_score


# ── Trend score ───────────────────────────────────────────────────────────────

def _trend_score(perf: dict) -> float:
    """
    Convert raw % returns over 5 windows into a 0–100 trend score.

    We first compute a weighted return (can be any float, positive or negative),
    then map it to 0–100 using a sigmoid-like normalisation centred at 0%.

    A sub-industry up +15% on the weighted avg → score near 80–85.
    A sub-industry flat (0%) → score near 50.
    A sub-industry down -15% → score near 15–20.
    """
    weights = TREND_WEIGHTS
    keys    = ['1W', '1M', '3M', '6M', '1Y']
    perf_keys = ['perf_1w', 'perf_1m', 'perf_3m', 'perf_6m', 'perf_1y']

    weighted_sum  = 0.0
    weight_used   = 0.0

    for k, pk in zip(keys, perf_keys):
        val = perf.get(pk)
        if val is not None:
            weighted_sum  += weights[k] * val
            weight_used   += weights[k]

    if weight_used == 0:
        return 50.0   # no data → neutral

    weighted_return = weighted_sum / weight_used

    # Normalise: clamp to [-30, +30] range, then scale to 0–100
    clamped = max(-30.0, min(30.0, weighted_return))
    score   = (clamped + 30.0) / 60.0 * 100.0
    return round(score, 2)


# ── Change score (today's momentum) ──────────────────────────────────────────

def _change_score(change: float | None) -> float:
    """
    Map today's % change to 0–100.
    Centred at 0%, clamped to [-8, +8] range.
    """
    if change is None:
        return 50.0
    clamped = max(-8.0, min(8.0, change))
    return round((clamped + 8.0) / 16.0 * 100.0, 2)


# ── Volume score ──────────────────────────────────────────────────────────────

def _volume_score(rel_volume: float | None) -> float:
    """
    Finviz Rel Volume: 1.0 = normal, >1 = above average, <1 = below average.
    We want high relative volume to boost the score.

    Map [0, 3.0] → [0, 100], capped at 100.
    """
    if rel_volume is None:
        return 50.0
    clamped = max(0.0, min(3.0, rel_volume))
    return round(clamped / 3.0 * 100.0, 2)


# ── Composite score ───────────────────────────────────────────────────────────

def compute_composite_score(
    subindustry: dict,
    news_sentiment: float = 0.0,        # -1.0 to +1.0
    etf_technicals: dict | None = None, # from data/yfinance_client.get_technicals_batch()
) -> float:
    """
    Compute the 0–100 composite score for one sub-industry.

    subindustry dict must contain:
      perf_1w, perf_1m, perf_3m, perf_6m, perf_1y,
      rel_volume, change

    news_sentiment is added separately after the news fetch phase.

    etf_technicals (Phase 1.5, optional) is the proxy ETF's technicals dict
    for this sub-industry, if one is mapped. It is inert by default —
    SCORE_WEIGHTS['etf'] is 0.00, so it does not affect the composite unless
    explicitly activated (same pattern as the 'breadth' placeholder). It's
    a supplementary confirmation signal, not a replacement for the Finviz
    basket score — see Phase 1.5 plan.
    """
    w = SCORE_WEIGHTS

    trend_s  = _trend_score(subindustry)
    change_s = _change_score(subindustry.get('change'))
    volume_s = _volume_score(subindustry.get('rel_volume'))
    news_s   = news_score_to_modifier(news_sentiment)      # 0–100
    etf_s    = etf_confirmation_score(etf_technicals)       # 0–100, neutral (50) if no ETF

    composite = (
        trend_s  * w['trend']  +
        change_s * w['change'] +
        volume_s * w['volume'] +
        news_s   * w['news']   +
        etf_s    * w.get('etf', 0.0)
    )
    return round(composite, 2)


# ── Rank all sub-industries ───────────────────────────────────────────────────

def score_and_rank(
    subindustries: list[dict],
    news_map: dict[str, float] | None = None,
    etf_technicals_map: dict[str, dict] | None = None,
) -> list[dict]:
    """
    Score and sort all sub-industries descending by composite score.

    news_map: optional dict of { sub_industry_name: sentiment_float }
              If provided, used for the news component.

    etf_technicals_map: optional dict of { sub_industry_name: technicals_dict }
              (Phase 1.5). Inert on ranking by default (ETF weight is 0.00) —
              stored on each entry so the renderer can display it, and ready
              to be activated later if the ETF weight is raised above 0.

    Returns the same list with 'score' and sub-scores added, sorted.
    """
    if news_map is None:
        news_map = {}
    if etf_technicals_map is None:
        etf_technicals_map = {}

    for s in subindustries:
        sentiment      = news_map.get(s['name'], 0.0)
        etf_technicals = etf_technicals_map.get(s['name'])

        s['score']           = compute_composite_score(s, sentiment, etf_technicals)
        s['score_trend']     = _trend_score(s)
        s['score_change']    = _change_score(s.get('change'))
        s['score_volume']    = _volume_score(s.get('rel_volume'))
        s['score_news']      = news_score_to_modifier(sentiment)
        s['news_sentiment']  = sentiment
        s['etf_technicals']  = etf_technicals
        s['score_etf']       = etf_confirmation_score(etf_technicals)

    return sorted(subindustries, key=lambda x: x['score'], reverse=True)
