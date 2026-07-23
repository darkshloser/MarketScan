# ADR-003: Never cache news — always fetch fresh

**Status:** Accepted (Phase 1). **Do not "fix" this by adding a cache without revisiting this ADR.**

## Context

`data_cache/` is used for the sub-industry map (7-day TTL) and, since Phase 1.5, ETF technicals (6h TTL). News fetching is the one data source deliberately excluded from this pattern.

## Decision

News headlines are fetched fresh on every run, with zero caching, regardless of how many times `scan` or `news` is invoked in a day.

## Rationale

The entire value of the news component is its recency. A 2-hour-old cached headline could be missing the exact catalyst (FDA approval, earnings miss, guidance cut) that should be moving today's sub-industry score. Trading off a few extra HTTP requests for guaranteed freshness is the correct tradeoff here — unlike the sub-industry map (structural data, changes rarely) or ETF technicals (SMA/RSI move slowly enough that 6h staleness is immaterial).

## Consequences

- News fetching is the slowest, most request-heavy part of a `scan` run — mitigated by ADR-004 (scope limiting), not by caching.
- If a future feature wants to reduce news request volume, the fix must not be "cache it" — it must be tightening the eligibility criteria (`NEWS_MIN_SCORE_TO_FETCH`, `NEWS_MAX_STOCKS_PER_SECT`) or the top-N scope.
