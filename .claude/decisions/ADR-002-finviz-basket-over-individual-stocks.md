# ADR-002: Use Finviz's pre-computed basket performance instead of computing from individual stocks

**Status:** Accepted (Phase 1)

## Context

To score a sub-industry's trend, we need aggregated performance across its member stocks. Two options: (a) fetch every member stock's price history via yfinance and compute the aggregate ourselves, or (b) use Finviz's groups page, which already pre-computes 1W/1M/3M/6M/1Y performance per sub-industry basket.

## Decision

Use Finviz's pre-computed basket figures directly. Do not fetch individual stock histories to score sub-industries.

## Rationale

- One HTTP request covers all ~148 sub-industries, vs. 148 × 5 windows = 740 individual yfinance calls per run.
- Finviz's computation is based on the true basket composition of each sub-industry.
- Individual stock data is still fetched, but only on-demand for the stock tables of already-top-ranked sub-industries — a much smaller, bounded set.

## Consequences

- The project has zero control over Finviz's internal weighting methodology (equal-weighted vs. cap-weighted — not publicly documented). Accepted as a tradeoff for coverage and request efficiency.
- Directly informed ADR-007's later decision: ETF proxies were considered as an alternative aggregation source and rejected as *primary* for related reasons (single-holding concentration risk) — but kept as a *supplementary* signal.
- If Finviz changes its HTML structure, this is the data source most exposed — see ADR-005 for the mitigation (content-based table detection).
