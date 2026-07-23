# Feature: ETF Confirmation Signal (Phase 1.5)

**Code:** `data/yfinance_client.py`, `data/subindustry_etf_map.json`, `analysis/etf_confirmation.py`
**Config:** `config.py` — `ETF_CONFIRMATION_WEIGHT` (0.00), `ETF_SMA_SHORT` (20), `ETF_SMA_LONG` (50), `ETF_RSI_PERIOD` (14), `ETF_CACHE_HOURS` (6)
**Related:** ADR-007 (why this is supplementary, not primary)

## What it does

For each top-ranked sub-industry, looks up a hand-curated proxy ETF (if one exists), fetches its technicals, and displays a confirmation line under that sub-industry's stock table:

```
Proxy ETF: COPX  $45.10  +1.90% today  ✓ Confirmed  (RSI 58, SMA20/50)
```

**This never changes the ranking by default** — `SCORE_WEIGHTS['etf']` is 0.00. It's a sanity-check and tradeable-instrument reference layered on top of an already-computed ranking.

## Confirmation labels

- `✓ Confirmed` — ETF price above both SMA20 and SMA50, RSI in [45, 70] (healthy, not overbought)
- `△ Mixed` — above one MA but not the other, RSI outside the healthy band, or insufficient price history to fully judge
- `✕ Diverging` — price below both SMAs while the sub-industry's Finviz basket score is bullish — worth noticing, not a hard veto
- `— No ETF` — no mapping exists for this sub-industry, or the fetch failed; the confirmation line is omitted entirely (never rendered as an error or a misleading "0")

## Sub-industry → ETF map

`data/subindustry_etf_map.json`, ~41 entries as of Phase 1.5, deliberately incomplete (see ADR-001/ADR-007 for why most of the ~148 sub-industries don't have a clean dedicated ETF). Extend this file opportunistically as gaps are noticed in real usage — it's a plain JSON lookup, no code change needed to add an entry. Keys must match the sub-industry `name` exactly as scraped from Finviz.

## Fetching mechanics

`data/yfinance_client.get_technicals_batch()` fetches **all** requested tickers in a single `yf.download()` call (not one request per ticker) — genuinely more efficient than the Finviz/Yahoo-RSS scraping pattern, which is sequential by necessity. Results cached 6h per ticker via the existing `cache_manager` JSON cache. Any ticker that fails to fetch (bad symbol, network issue, insufficient history) is simply absent from the result dict — callers must treat "missing" the same as "no ETF," never as an error.

## Built as shared infrastructure

`yfinance_client.py` was deliberately written generically (not ETF-specific) so Phase 2's breadth signal work (SMA20/50 across sub-industry *member stocks*, not just the proxy ETF) can reuse the same batched-fetch-plus-cache pattern instead of duplicating it. If you're building Phase 2 Priority 1, start here.

## Verification note

Composite score and ranking order were verified bit-identical with and without ETF data attached (weight×0.0 arithmetic, tested directly — see `testing.md`). If you ever raise `ETF_CONFIRMATION_WEIGHT` above 0, re-run that verification and rebalance `SCORE_WEIGHTS` to sum to 1.0.
