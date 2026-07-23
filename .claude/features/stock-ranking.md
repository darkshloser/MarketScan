# Feature: Stock Ranking Within a Sub-Industry

**Code:** `data/finviz_scraper.py::get_stocks_for_subindustry()`, `analysis/stock_ranker.py`
**Config:** `config.py` — `TOP_STOCKS_PER_SECTOR` (default 10, was 5 pre-Phase-1.5)

## What it does

Once a sub-industry is in the top N, fetches its actual member stocks from Finviz's screener (filtered by that sub-industry's `screener_url`) and ranks them.

## Current ranking algorithm (Phase 1, unchanged through Phase 1.5)

`rank_stocks()` sorts by: today's % change (primary) + a flat +0.5 bonus if volume data is present (secondary tiebreak). **This is today's-momentum-only — there is no multi-day trend or moving-average awareness at the stock level.**

## Known gap (flagged, not yet built)

"Most bullish" stock selection arguably should account for more than a single day's move. This is the stock-level analog of the sub-industry-level breadth gap that Phase 2 Priority 1 addresses. Once `data/yfinance_client.py` (built in Phase 1.5) exists, extending stock ranking with 5-day/20-day trend for the already-bounded candidate pool (~10-25 stocks per top sub-industry) is a small follow-on, not new infrastructure — see `roadmap.md` Phase 2 Priority 1b.

## Known limitation: no pagination

Only the first screener page (~20-25 stocks) is fetched per sub-industry. Large sub-industries (e.g. Semiconductors, 50+ names) only surface top movers from that first page. Considered acceptable since only the top `TOP_STOCKS_PER_SECTOR` (10) are ever displayed anyway. Fix if ever needed: `&r=21`, `&r=41` pagination params on the screener URL.

## Data extraction notes

Ticker/price/change/volume are identified by *format*, not fixed column position (e.g., anything ending in `%` within a plausible range is treated as change; a decimal in [0.01, 100000] is treated as price) — this is the screener-page analog of ADR-005's content-based detection philosophy, applied to cell content instead of table-finding.
