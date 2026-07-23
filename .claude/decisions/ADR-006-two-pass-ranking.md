# ADR-006: Two-pass ranking — display initial score, then re-rank after news

**Status:** Accepted (Phase 1)

## Context

News fetching (ADR-003, ADR-004) takes real time even scoped down. The user shouldn't stare at a blank terminal waiting for it.

## Decision

`scan` computes and displays the sub-industry ranking twice: once immediately after Finviz scoring (news component defaults to neutral, 50/100), and again after news sentiment has been fetched and folded in.

## Rationale

Immediate value: the first table is accurate on 4 of 5 score components (trend, change, volume, and — since Phase 1.5 — ETF, all pre-computed with no network wait) while news is still being fetched in the background of the run. The second table is the authoritative final result.

## Consequences

- Any new score component follows the same pattern question: does it need a "pass 2" re-render, or can it be folded into pass 1? News needs it because it requires per-stock network calls after the initial ranking determines which stocks to check. ETF confirmation (Phase 1.5) was deliberately attached silently *without* a visible third render pass, since its weight is 0.00 and it cannot change the visible ranking — see ADR-007.
- `analysis/basket_scorer.score_and_rank()` is designed to be called multiple times against the same `subindustries` list, accumulating additional signals (`news_map`, `etf_technicals_map`) on each call without losing previously attached ones — callers must remember to pass forward everything already computed (see `main.py`'s final re-rank call, which passes both `news_map` and `etf_technicals_map`).
