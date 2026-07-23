# ADR-001: Operate at GICS sub-industry level, not broad sector level

**Status:** Accepted (Phase 1)

## Context

GICS classifies the market at 4 levels: 11 Sectors → 25 Industry Groups → 74 Industries → ~163 Sub-Industries. The obvious, simpler choice is to rank the 11 broad sectors (Energy, Technology, Healthcare, ...). Finviz exposes ~148 sub-industries through its groups screener.

## Decision

Rank at the **sub-industry** level (~148 baskets), not the 11-sector level.

## Rationale

Within "Energy," solar could be surging +20% while oil drilling is flat. At 11 sectors, that capital rotation is invisible — the sector-level average blends opposite moves into noise. At ~148 sub-industries, you can see exactly where money is flowing, which is where the actionable stock-selection signal actually lives. This is the foundational choice the rest of the project's granularity depends on (stock ranking, news fetching, and later the ETF confirmation signal all operate per sub-industry, not per sector).

## Consequences

- Every downstream feature (stock ranker, news fetcher, ETF map) is keyed by sub-industry name, not sector.
- The sub-industry → ETF map (Phase 1.5) has coverage gaps precisely *because* many sub-industries are too narrow to have a dedicated liquid ETF — an accepted tradeoff, see ADR-007.
- `MIN_STOCKS_IN_SECTOR` (default 3) filters out sub-industries too small to be statistically meaningful baskets.
