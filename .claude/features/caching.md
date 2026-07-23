# Feature: Caching

**Code:** `data/cache_manager.py`
**Config:** `config.py` — `CACHE_DIR` (`data_cache/`), `MAP_CACHE_DAYS` (7), `ETF_CACHE_HOURS` (6)

## What's cached and what isn't

| Data | Cached? | TTL | Why |
|---|---|---|---|
| Sub-industry map (Finviz groups page) | Yes | 7 days | Structural data, changes rarely — see below |
| ETF technicals (SMA/RSI, Phase 1.5) | Yes | 6 hours | Moves slowly enough intraday that staleness is immaterial, avoids re-hitting Yahoo on repeat same-day runs |
| Per-sub-industry stock list (Finviz screener) | No | — | Fetched per scan, but only for top N sub-industries — a small, bounded, already-fast operation |
| News headlines | **Never** | — | Freshness is the entire point — see ADR-003. Do not add caching here without revisiting that decision. |

## Mechanism

Simple JSON files in `data_cache/`, one file per cache key, each wrapping the data with a `saved_at` timestamp. `load_cache(key, max_age_hours)` returns `None` if missing or stale — callers treat `None` as "must re-fetch," never as an error. `_cache_path()` sanitizes keys (replaces `/`, `\`, spaces) so any string is safe as a cache key — this is what let Phase 1.5 add per-ticker ETF caching (`yf_technicals_{ticker}`) without touching `cache_manager.py` at all.

## Force-refresh

`python main.py refresh` clears the sub-industry map cache and re-scrapes immediately. Use after a market structure change or if Finviz data looks stale. Individual commands also accept `--refresh` to bypass cache for that run only.

## Known limitation

If Finviz rate-limits during the (uncached) stock-fetch phase for 15+ sub-industries in sequence, you'll see HTTP 429s — see `coding-standards.md` for the anti-blocking measures already in place and the documented workaround (raise request delays or lower `--top`).
