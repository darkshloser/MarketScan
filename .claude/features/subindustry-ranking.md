# Feature: Sub-Industry Ranking

**Code:** `data/finviz_scraper.py::get_subindustry_data()`, `analysis/basket_scorer.py`
**Config:** `config.py` — `TREND_WEIGHTS`, `SCORE_WEIGHTS`, `MIN_STOCKS_IN_SECTOR`
**Related:** ADR-001, ADR-002, ADR-006

## What it does

Ranks all ~148 GICS sub-industries by a 0-100 composite score, descending. This is the top of the top-down funnel — everything else (stock picks, news, ETF confirmation) only happens for whichever sub-industries land at the top of this ranking.

## Composite score formula

```
composite = trend×0.45 + change×0.20 + volume×0.20 + news×0.15 + etf×0.00
```

(`breadth` also exists in `SCORE_WEIGHTS` at 0.00 — Phase 2, not yet implemented. `etf` — Phase 1.5, implemented but dormant, see ADR-007.)

### Trend score (45%)
Weighted average of 1W/1M/3M/6M/1Y % performance, weights favor recency (1W 0.30, 1M 0.30, 3M 0.20, 6M 0.12, 1Y 0.08). Missing windows are excluded and remaining weights re-normalized — a missing data point never zeroes the score. Clamped to [-30%, +30%], mapped linearly to [0,100]. 0% return → score 50 (neutral).

### Change score (20%)
Today's % change for the basket. Clamped to [-8%, +8%], mapped to [0,100]. 0% → 50.

### Volume score (20%)
Finviz relative volume (1.0 = normal). Clamped to [0, 3.0], mapped to [0,100] — **note: normal volume (1.0×) scores ~33, not 50**, by design (rewards above-average volume as a confirmation signal, not a neutral baseline). If you ever need to change this, it's a deliberate normalization choice, not a bug — see the note in `config.py`/`basket_scorer.py`.

### News score (15%)
See `features/news-sentiment.md`. Defaults to neutral (50) until the news-fetch pass completes.

### ETF score (0%, dormant)
See `features/etf-confirmation.md`. Present in every score computation, contributes exactly 0 while the weight is 0.00.

## Data source

Finviz groups page, one HTTP request for the entire ~148-sub-industry basket. See ADR-002 for why this isn't computed from individual stock histories.

## Important nuance: sub-industry basket ≠ user's personal watchlist

The sub-industry ranking covers the **entire market** — every stock Finviz has classified into each of the ~148 sub-industries (potentially thousands of tickers total). This is unrelated to and much larger than the user's personal `symbols.json` watchlist (162 hand-picked tickers), which is a Phase 2 feature (see `roadmap.md` Priority 2) for cross-referencing the user's own shortlist against these rankings — not a replacement for market-wide coverage.

## Known limitation

If Finviz changes its HTML structure enough to break table detection (ADR-005's mitigation notwithstanding), `get_subindustry_data()` raises `RuntimeError`. There is no automatic fallback data source for this step — it's the single point of failure for the entire scan.
