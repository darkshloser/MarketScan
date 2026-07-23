# ADR-004: Limit news fetching to top N sectors, top 3 stocks per sector

**Status:** Accepted (Phase 1)

## Context

Scanning all ~148 sub-industries × 5 stocks each for news would be 740 requests per run — combined with ADR-003 (never cached, always fresh), this would be repeated on every single invocation.

## Decision

Fetch news only for sub-industries scoring at or above `NEWS_MIN_SCORE_TO_FETCH` (default 35) that also fall within the top-N sub-industries being displayed, and only for the top `NEWS_MAX_STOCKS_PER_SECT` (default 3) stocks within each.

## Rationale

Yahoo Finance would rate-limit or block a sustained ~740-request burst. Limiting to top-N sectors × 3 stocks (≈9-45 requests depending on current `--top`) is safe and still covers every sub-industry the user would realistically act on — nobody trades their 80th-ranked sub-industry.

## Consequences

- This is a **request-volume control**, distinct from and complementary to the general anti-blocking measures in `coding-standards.md` (delays, browser-like headers) — those slow down each request, this reduces the *count* of requests.
- If `--top` is raised substantially (e.g., to 20+), news request volume rises proportionally — no hard ceiling is enforced beyond the per-sector 3-stock cap. Worth remembering if a future change makes `--top` default much larger again.
