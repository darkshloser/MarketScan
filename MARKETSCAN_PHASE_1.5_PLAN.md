# MarketScan — Phase 1.5 Plan: Configurable Top-N + ETF Confirmation Signal

> Companion to `marketscan_context.md`. This document specifies the changes needed to support: (1) a fully configurable "top N sub-industries → top M stocks" workflow, and (2) a supplementary sub-industry ETF confirmation signal. Written after confirming the design direction with the user: **ETF data supplements the existing Finviz basket score — it does not replace it.**

---

## 1. Where this sits relative to Phase 1 / 2 / 3

**The core workflow the user described is already Phase 1.** `scan` already does: rank all sub-industries by composite score → take the top N → fetch and rank stocks within each → display. That is a top-down funnel from sub-industry to stock, exactly as described. Nothing architectural needs to change to get that shape.

**Two real gaps exist:**

| Gap | Currently | Needed |
|---|---|---|
| Configurable top-N sectors / top-M stocks | Already parameterized (`--top`, `--stocks-per` CLI flags, backed by `TOP_SECTORS_DISPLAY=15`, `TOP_STOCKS_PER_SECTOR=5` in `config.py`) | Just change the **defaults** to match the user's stated workflow (3 sectors, 10 stocks). No code change — config-only. |
| ETF-based confirmation at the sub-industry level | Not implemented. Sub-industry scoring is 100% Finviz basket data (Decision 1 in the context doc explicitly rejected ETF proxies as the *primary* signal, due to single-holding concentration risk) | New, additive signal — see below |

**Relationship to Phase 2:** This plan reuses and extends **Phase 2 Priority 1 (breadth signal)**, which already proposed pulling `yfinance` data into the project for SMA20/50 breadth. Rather than building two separate yfinance integrations (one for breadth, one for ETF confirmation), this plan proposes one shared `yfinance` client used by both, so Phase 2's breadth work and this ETF work don't duplicate caching/rate-limit logic.

**Relationship to Phase 3:** Phase 3 already lists RSI divergence and Wyckoff pattern detection as future technical-analysis additions. The ETF confirmation signal here (SMA position + RSI) is a lightweight, immediately-buildable precursor to that — it establishes the yfinance technicals pipeline that Phase 3 would deepen later.

**Bottom line: yes, changes are needed, but they're additive.** Nothing in Phase 1 gets removed or restructured. The composite scoring formula, Finviz scraping, caching, and CLI are untouched.

---

## 2. Design: why "supplement," not "replace"

The context doc's Decision 1 already argued against ETF proxies as the primary sub-industry signal: single-ETF price action can be dominated by 1-2 large holdings, whereas Finviz's basket aggregation reflects the true membership. That reasoning still holds. Two additional practical issues with using ETFs as the *primary* source:

- **Coverage gap.** Of the ~148 GICS sub-industries, only a minority (roughly 40-60, depending how strict you are about "single sub-industry, liquid, dedicated fund") have a clean 1:1 ETF. Most sub-industries either have no dedicated ETF or only a broad sector/industry-group ETF that blends multiple sub-industries — which defeats the entire reason the project operates at sub-industry granularity (Decision 6).
- **Maintenance burden.** A sub-industry→ETF mapping table needs manual curation and periodic upkeep (new ETFs launch, some close/merge).

What ETFs *are* genuinely good for, and why they're worth adding:

- **A directly tradeable instrument.** The user trades stocks/ETFs directly, no margin. If a top-ranked sub-industry has a liquid ETF, that ETF is itself a candidate trade — simpler than picking individual names, and naturally diversified within the theme.
- **An independent confirmation check.** If the Finviz basket score says a sub-industry is strong, but its proxy ETF is trading below its own SMA20/50, that's a useful divergence flag (weak breadth or scraping noise) rather than a reason to distrust the basket score outright.

So: **Finviz basket score stays the sole driver of ranking (unchanged composite formula, weight 0.00 reserved for the new signal by default, matching the existing `breadth` placeholder pattern)**. The ETF signal is displayed alongside the top results as a confirmation badge and a tradeable-instrument reference, with an opt-in weight if the user later wants it to influence ranking.

---

## 3. Config changes (`config.py`)

```python
# ── Top-N workflow defaults ──────────────────────────────────────────────────
# Already CLI-overridable via --top / --stocks-per; these are just the defaults.
TOP_SECTORS_DISPLAY    = 3     # was 15 — matches the "top 3 sub-industries" workflow
TOP_STOCKS_PER_SECTOR  = 10    # was 5  — matches the "10 symbols per sub-industry" workflow

# ── ETF confirmation signal (new, Phase 1.5) ─────────────────────────────────
ETF_CONFIRMATION_WEIGHT = 0.00   # placeholder, like `breadth` — does not affect
                                  # composite score until explicitly activated
ETF_SMA_SHORT   = 20
ETF_SMA_LONG    = 50
ETF_RSI_PERIOD  = 14
ETF_CACHE_HOURS = 6              # reuses the existing (currently-unused) PRICE_CACHE_HOURS pattern
ETF_MAP_PATH    = CACHE_DIR.parent / 'data' / 'subindustry_etf_map.json'
```

No existing keys change meaning; `SCORE_WEIGHTS` formula is untouched unless the user later sets `ETF_CONFIRMATION_WEIGHT` above 0 and rebalances the others (same pattern already documented for `breadth`).

---

## 4. New files

### `data/subindustry_etf_map.json` (new, hand-curated, extensible)

A simple lookup, not auto-generated — sub-industries without an entry just show no ETF (graceful, not an error):

```json
{
  "Solar Energy": "TAN",
  "Copper": "COPX",
  "Biotechnology": "XBI",
  "Semiconductors": "SOXX",
  "Oil & Gas Exploration & Production": "XOP",
  "Gold": "GDX",
  "Silver": "SIL",
  "Uranium": "URA",
  "Lithium & Battery Technology": "LIT",
  "Regional Banks": "KRE",
  "Homebuilding": "ITB",
  "Cybersecurity": "CIBR"
}
```

Start with ~30-40 entries covering the sub-industries most likely to appear in the user's top-N (energy, materials, biotech, tech themes — informed by whatever shows up in practice over the first few weeks of runs), expand opportunistically. This is a data file, not code — no scraping needed, no maintenance burden beyond occasional additions.

### `data/yfinance_client.py` (new, shared by this plan AND Phase 2's breadth work)

Single place for all yfinance access, so both the ETF confirmation signal and the future breadth signal (Phase 2 Priority 1) share one cache and one rate-limit strategy instead of duplicating it:

```python
"""
Shared yfinance access layer. Batches requests and caches results
so both ETF confirmation (Phase 1.5) and breadth scoring (Phase 2)
reuse the same fetch/cache logic instead of duplicating it.
"""

import yfinance as yf
from data.cache_manager import load_cache, save_cache
from config import ETF_CACHE_HOURS

def get_technicals_batch(tickers: list[str], period: str = "3mo") -> dict[str, dict]:
    """
    Fetch OHLCV for multiple tickers in ONE request (yf.download supports
    batch fetching natively) instead of one request per ticker — this
    matters for the same rate-limiting reasons the Finviz/Yahoo RSS code
    already cares about (see NFR-03 / L3 in the context doc).
    Returns { ticker: { sma20, sma50, rsi14, price, change_pct, avg_volume } }
    Cached ETF_CACHE_HOURS (6h) per ticker to avoid re-fetching on repeat runs same day.
    """
    ...
```

Key point for rate limiting: **one batched `yf.download(tickers, ...)` call for all top-N ETFs**, not N sequential calls. This is actually a step *better* than the current Finviz/Yahoo pattern (which is necessarily sequential with 1.8-3.5s delays because it's HTML scraping) — yfinance's batch endpoint avoids that entirely. Still cache for 6h so re-running `scan` a few times in a day doesn't re-hit Yahoo unnecessarily.

### `analysis/etf_confirmation.py` (new)

```python
"""
Computes a confirmation label for a sub-industry's proxy ETF.
Does NOT feed into the composite score unless ETF_CONFIRMATION_WEIGHT > 0.
"""

def confirmation_label(technicals: dict | None) -> str:
    """
    Returns one of:
      '— No ETF'      (no mapping exists for this sub-industry)
      '✓ Confirmed'   (price above SMA20 and SMA50, RSI 45-70)
      '△ Mixed'       (above one MA but not both, or RSI extended)
      '✕ Diverging'   (price below both MAs while basket score is bullish)
    """
    ...

def etf_confirmation_score(technicals: dict | None) -> float:
    """[0,100] version for the optional weighted-in case. Neutral (50) if no ETF."""
    ...
```

---

## 5. Changes to existing files

- **`main.py` (`scan` command):** After computing `ranked` and selecting the top N, look up each top sub-industry's ETF via the map, batch-fetch technicals for all mapped ETFs in one `get_technicals_batch()` call, attach `etf_ticker` / `etf_label` to each ranked entry before rendering.
- **`output/renderer.py` (`render_stocks_table` or a new small panel):** Add a one-line ETF reference under each sub-industry's stock table, e.g. `Proxy ETF: TAN  $52.30  +2.1% today  ✓ Confirmed (above SMA20/50, RSI 61)`. If no ETF mapped, line is omitted entirely — no empty/awkward placeholder.
- **`analysis/basket_scorer.py`:** One optional line added to `compute_composite_score()` — `+ etf_s * w['etf']` — inert while `ETF_CONFIRMATION_WEIGHT` is 0.00, exactly mirroring how `breadth` is already wired in as a dormant weight.

---

## 6. Open item worth flagging (not required, but related)

The user's phrasing was "10 symbols which are most bullish" for stock selection within a sub-industry. Right now `stock_ranker.rank_stocks()` (Known Limitation L5) ranks purely by **today's % change** + a small volume bonus — it has no multi-day trend awareness at the stock level. That's a reasonable proxy for "bullish today" but not necessarily "bullish trend." This is really the stock-level analog of the same gap Phase 2's breadth work fixes at the sub-industry level. Not part of this plan's scope, but flagging it: once `yfinance_client.py` exists for ETF confirmation, extending it to also pull 5-day/20-day trend for the ~10-25 candidate stocks per top sub-industry (already a small, bounded set) becomes a small follow-on rather than new infrastructure.

---

## 7. Suggested build order

1. Config default change (`TOP_SECTORS_DISPLAY=3`, `TOP_STOCKS_PER_SECTOR=10`) — trivial, ships immediately, zero risk.
2. `data/subindustry_etf_map.json` with an initial ~30 entries.
3. `data/yfinance_client.py` — batched fetch + cache, built generically enough for Phase 2 breadth work to reuse later.
4. `analysis/etf_confirmation.py` — labeling logic.
5. Wire into `main.py` `scan` + `output/renderer.py` display only (composite score untouched — verify by diffing ranking output before/after to confirm order is identical).
6. Manual verification: run against 2-3 sub-industries known to have mapped ETFs (Solar→TAN, Copper→COPX, Biotech→XBI) and 2-3 without a mapping, confirm graceful fallback and no crashes.
7. (Optional, later) Activate `ETF_CONFIRMATION_WEIGHT` and rebalance `SCORE_WEIGHTS` only if, after observing it in practice, the user wants the ETF signal to actually move rankings rather than just annotate them.

Steps 1-2 can ship same day. Steps 3-6 are the real engineering work, roughly comparable in size to Phase 2 Priority 1 (breadth) since they share the same yfinance integration — worth sequencing together if both are being built.
