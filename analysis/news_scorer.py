"""
News sentiment scorer.

Takes a list of headline dicts (from news_fetcher) and returns a normalized
sentiment score: -1.0 (very bearish) to +1.0 (very bullish).

Also exposes the raw keyword lists for transparency.
"""

BULLISH_KEYWORDS = [
    # Revenue / growth
    'record', 'record revenue', 'record earnings', 'beats', 'beat estimates',
    'beat expectations', 'surpasses', 'raises guidance', 'raises outlook',
    'raises forecast', 'increases guidance',
    # Technical / price action
    'breakout', 'surge', 'soars', 'jumps', 'rallies', 'hits high',
    '52-week high', 'all-time high', 'new high',
    # Corporate actions
    'contract', 'deal', 'partnership', 'merger', 'acquisition', 'buyback',
    'dividend increase', 'share repurchase',
    # Regulatory / approval
    'fda approval', 'fda approved', 'approved', 'cleared', 'green light',
    # Sentiment
    'upgrade', 'upgraded', 'buy rating', 'outperform', 'overweight',
    'strong buy', 'positive outlook', 'bullish',
    # Sector-specific
    'new order', 'strong demand', 'expansion', 'capacity expansion',
    'construction begins', 'goes online', 'production milestone',
]

BEARISH_KEYWORDS = [
    # Misses
    'misses', 'miss estimates', 'disappoints', 'below expectations',
    'cuts guidance', 'lowers guidance', 'reduces outlook', 'warns',
    # Technical / price action
    'plunges', 'crashes', 'tumbles', 'falls sharply', 'new low',
    '52-week low', 'all-time low', 'sell-off',
    # Corporate distress
    'bankruptcy', 'default', 'debt restructuring', 'going concern',
    'layoffs', 'job cuts', 'restructuring', 'plant closure',
    # Regulatory / legal
    'recall', 'investigation', 'fraud', 'lawsuit', 'sec probe',
    'doj investigation', 'fine', 'penalty', 'violation',
    # Sentiment
    'downgrade', 'downgraded', 'sell rating', 'underperform', 'underweight',
    'bearish', 'negative outlook', 'reduce',
    # Sector-specific
    'supply shortage', 'demand weakness', 'pricing pressure', 'margin squeeze',
    'delayed', 'cancellation', 'terminated contract',
]


def score_headlines(headlines: list[dict]) -> float:
    """
    Score a list of headline dicts by keyword matching.

    Returns float in [-1.0, +1.0].
      +1.0 = all headlines strongly bullish
       0.0 = neutral / no signal
      -1.0 = all headlines strongly bearish

    Each headline can score +1 (bullish), -1 (bearish), or 0 (neutral).
    Final score = sum / len(headlines), clamped to [-1, +1].
    """
    if not headlines:
        return 0.0

    total = 0.0
    for item in headlines:
        title = item.get('title', '').lower()
        score = 0

        for kw in BULLISH_KEYWORDS:
            if kw in title:
                score += 1
                break   # count max once per headline per direction

        for kw in BEARISH_KEYWORDS:
            if kw in title:
                score -= 1
                break

        total += max(-1, min(1, score))

    raw = total / len(headlines)
    return round(max(-1.0, min(1.0, raw)), 4)


def news_score_to_label(score: float) -> str:
    """Human-readable label for a sentiment score."""
    if score >= 0.5:
        return '●●●'
    elif score >= 0.15:
        return '●●○'
    elif score >= -0.15:
        return '●○○'
    elif score >= -0.5:
        return '○○○'
    else:
        return '✕✕✕'


def news_score_to_modifier(score: float) -> float:
    """
    Convert sentiment score [-1, +1] to a 0–100 component score
    for inclusion in the composite sub-industry score.

    Neutral (0.0) maps to 50.0 so it doesn't drag down or inflate.
    """
    return round((score + 1.0) / 2.0 * 100.0, 2)
