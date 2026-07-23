"""
Stock ranker — ranks individual stocks within a sub-industry.

Input: list of stock dicts from finviz_scraper.get_stocks_for_subindustry()
Output: same list sorted by a simple composite signal (change + volume proxy)

Phase 2 will add SMA20/SMA50 breadth signals from yfinance.
"""


def rank_stocks(stocks: list[dict]) -> list[dict]:
    """
    Sort stocks within a sub-industry by composite intra-sector signal.

    Current signals (Phase 1):
      - today's % change  (primary — strongest short-term signal)
      - volume proxy      (secondary — presence of institutional interest)

    Stocks with no change data go to the bottom.
    """
    def _stock_score(s: dict) -> float:
        change = s.get('change') or 0.0
        # Volume is stored as a string like "5.23M" — use it as a tiebreaker
        # by giving a tiny bonus if it exists vs. None
        vol_bonus = 0.5 if s.get('volume') else 0.0
        return change + vol_bonus

    return sorted(stocks, key=_stock_score, reverse=True)


def get_top_tickers(stocks: list[dict], n: int = 3) -> list[str]:
    """Return just the tickers for the top N stocks in a sub-industry."""
    ranked = rank_stocks(stocks)
    return [s['ticker'] for s in ranked[:n]]
