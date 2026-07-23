# ADR-007: ETF data supplements sub-industry scoring; it does not replace it

**Status:** Accepted (Phase 1.5, 2026-07-23)

## Context

The user's stated workflow: find the most bullish sub-industries "by related ETFs if this is a good approach," then pick the most bullish stocks within the top few. This raised a real design fork: should sub-industry ranking be driven by proxy ETF price action instead of (or alongside) the existing Finviz basket aggregation (ADR-002)?

Three options were considered and put to the user directly:
1. Supplement — keep Finviz basket as the primary/sole ranking driver, add ETF technicals as a display-only confirmation signal and tradeable-instrument reference.
2. Replace where possible — use ETF price history as the scoring source for the subset of sub-industries that have a clean dedicated ETF, fall back to Finviz basket for the rest.
3. Fully separate feature — a standalone `etf` command with no integration into scoring at all.

## Decision

Option 1 (Supplement). The Finviz basket score remains the sole driver of the composite ranking. ETF technicals (SMA20/50, RSI14) are fetched only for already-top-ranked sub-industries and shown as a confirmation badge (`✓ Confirmed` / `△ Mixed` / `✕ Diverging` / `— No ETF`) plus a directly tradeable ticker reference. `SCORE_WEIGHTS['etf']` exists and is wired into `compute_composite_score()`, but defaults to `0.00` — present, functional, inert.

## Rationale

- **Coverage.** Of ~148 sub-industries, only ~40-60 have a clean, liquid, single-focus ETF (this is the direct consequence of ADR-001's granularity choice — the finer the classification, the fewer dedicated ETFs exist). Making ETFs the primary source would silently degrade ranking quality for the majority of sub-industries that lack one.
- **Concentration risk.** This is the same concern that shaped ADR-002 against ETF proxies originally — a handful of large holdings can dominate an ETF's price action in ways a true basket aggregate doesn't reflect.
- **Genuine value ETFs still add:** the user trades stocks/ETFs directly, no margin. A confirmed proxy ETF is itself a candidate trade, and a divergence between "Finviz basket says bullish" and "proxy ETF below its own SMAs" is a legitimate, low-cost sanity check worth surfacing — just not worth trusting blindly as the ranking driver.

## Consequences

- Composite score and ranking order are **bit-identical** with or without ETF data attached, by construction (`etf_score × 0.0 = 0.0`) — verified in testing (`testing.md`), not just asserted.
- `data/subindustry_etf_map.json` is a hand-curated, intentionally incomplete lookup — a missing entry is expected behavior, not a bug, and must render as an omitted line, never an error or a "0" placeholder that could be misread as a bearish signal.
- If a future decision activates `ETF_CONFIRMATION_WEIGHT` above 0, `SCORE_WEIGHTS` must be rebalanced to keep summing to 1.0 (same rule as the dormant `breadth` weight) — that would be a new ADR, not a silent config edit, since it changes what "the ranking" means.
- `data/yfinance_client.py` was deliberately built as shared infrastructure (batched fetch, generic caching) rather than ETF-specific, so Phase 2's breadth signal (ADR-pending) can reuse it instead of duplicating rate-limit/cache logic.
