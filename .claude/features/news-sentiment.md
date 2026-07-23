# Feature: 24h News Fetching & Sentiment

**Code:** `data/news_fetcher.py`, `analysis/news_scorer.py`
**Config:** `config.py` — `NEWS_LOOKBACK_HOURS` (24), `NEWS_MAX_STOCKS_PER_SECT` (3), `NEWS_MIN_SCORE_TO_FETCH` (35)
**Related:** ADR-003 (never cached), ADR-004 (scope limiting), ADR-006 (two-pass ranking)

## What it does

For each top-ranked sub-industry that scores ≥35, fetches last-24h headlines for its top 3 stocks (by `stock_ranker`), scores headline sentiment via keyword matching, and folds the result into the composite score's news component (15% weight).

## Fetch strategy

1. **Primary:** Yahoo Finance RSS (`feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}`). XML, RFC 822 timestamps, parsed with `dateutil`.
2. **Fallback:** stockanalysis.com news page, only tried if Yahoo returns empty for that ticker. HTML, relative timestamps ("2 hours ago") parsed manually.
3. Anything published before `now - 24h` is discarded at parse time. The 24h boundary itself is inclusive (exactly-24h-old headlines are kept, not discarded).
4. Headlines across tickers within one sub-industry are deduplicated by title (first 80 chars, lowercased).

## Sentiment scoring

Keyword-based, not ML. Each headline scores +1 (any bullish keyword present, e.g. "beats," "fda approval," "upgrade"), -1 (any bearish keyword, e.g. "misses," "downgrade," "lawsuit"), or 0. Aggregate = mean of per-headline scores, range [-1, +1]. No headlines → sentiment 0.0 (neutral), which maps to news_score 50 — mathematically safe, doesn't skew composite.

Display labels: `●●●` (≥0.5, strongly bullish) → `●●○` (≥0.15) → `●○○` (≥-0.15, neutral) → `○○○` (≥-0.5) → `✕✕✕` (<-0.5, strongly bearish).

## Why this stays uncached (ADR-003) and scope-limited (ADR-004)

Don't "fix" perceived slowness here by adding a cache — freshness is the entire point. If request volume ever becomes a problem, tighten `NEWS_MIN_SCORE_TO_FETCH` / `NEWS_MAX_STOCKS_PER_SECT` / the `--top` scope instead.

## Known limitation

Yahoo RSS is inconsistent for some tickers (especially international ADRs) — handled by the stockanalysis.com fallback; if both fail, defaults to neutral rather than erroring the whole scan.
