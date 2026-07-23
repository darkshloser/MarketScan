from pathlib import Path

BASE_DIR  = Path(__file__).parent
CACHE_DIR = BASE_DIR / 'data_cache'
CACHE_DIR.mkdir(exist_ok=True)

# ── Trend score weights (must sum to 1.0) ───────────────────────────────────
# More recent windows carry more weight
TREND_WEIGHTS = {
    '1W': 0.30,
    '1M': 0.30,
    '3M': 0.20,
    '6M': 0.12,
    '1Y': 0.08,
}

# ── Composite score component weights (must sum to 1.0) ─────────────────────
SCORE_WEIGHTS = {
    'trend':   0.45,   # price performance across time windows
    'breadth': 0.00,   # % stocks above SMA20 (Phase 2 — set 0 for now)
    'volume':  0.20,   # relative volume surge
    'news':    0.15,   # 24h news sentiment
    'change':  0.20,   # today's % change momentum
    'etf':     0.00,   # sub-industry proxy ETF confirmation (Phase 1.5 — set 0 for now)
}

# ── Cache TTLs ───────────────────────────────────────────────────────────────
MAP_CACHE_DAYS    = 7    # how often to re-scrape the sub-industry map
PRICE_CACHE_HOURS = 6    # price data cache (not used in Phase 1)

# ── News ─────────────────────────────────────────────────────────────────────
NEWS_LOOKBACK_HOURS      = 24   # only headlines within last 24h
NEWS_MAX_STOCKS_PER_SECT = 3    # only fetch news for top N stocks per sector
NEWS_MIN_SCORE_TO_FETCH  = 35   # skip news fetch if sector scores below this

# ── Display ──────────────────────────────────────────────────────────────────
TOP_SECTORS_DISPLAY    = 3     # how many sub-industries to show in table
TOP_STOCKS_PER_SECTOR  = 10    # how many stocks to show per sector
MIN_STOCKS_IN_SECTOR   = 3     # ignore sub-industries with fewer stocks than this

# ── ETF confirmation signal (Phase 1.5) ──────────────────────────────────────
# Supplementary signal only — does not drive ranking while weight above is 0.00.
# Shows each top sub-industry's proxy ETF (if mapped) with SMA/RSI confirmation,
# both as a sanity check on the Finviz basket score and as a directly tradeable
# instrument (the user trades stocks/ETFs directly, no margin).
ETF_CONFIRMATION_WEIGHT = 0.00   # placeholder, like 'breadth' — inert until activated
ETF_SMA_SHORT   = 20             # short moving average window (days)
ETF_SMA_LONG    = 50             # long moving average window (days)
ETF_RSI_PERIOD  = 14             # RSI lookback window (days)
ETF_CACHE_HOURS = 6              # reuses the PRICE_CACHE_HOURS pattern
ETF_MAP_PATH    = BASE_DIR / 'data' / 'subindustry_etf_map.json'

# ── HTTP request settings ────────────────────────────────────────────────────
REQUEST_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
}
REQUEST_DELAY_MIN = 1.8   # seconds between requests (min)
REQUEST_DELAY_MAX = 3.5   # seconds between requests (max)
REQUEST_TIMEOUT   = 20    # seconds before giving up on a request
