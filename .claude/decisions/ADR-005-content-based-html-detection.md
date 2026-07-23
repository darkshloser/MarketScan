# ADR-005: Find Finviz tables by content (links), not by CSS class names

**Status:** Accepted (Phase 1)

## Context

Finviz periodically restyles its site, which can change CSS class names without changing the underlying data structure or links.

## Decision

`_find_groups_table()` and `_find_screener_table()` in `data/finviz_scraper.py` locate the correct `<table>` by searching for functional links inside it — `screener.ashx...ind_` links for the groups page, `quote.ashx?t=` links for the screener page — rather than matching a CSS class name.

## Rationale

The functional HTML elements (links that make the page actually work — navigating to a filtered screener, navigating to a quote page) are far less likely to change than cosmetic class names, because changing them would break Finviz's own site navigation, not just our scraper.

## Consequences

- Column *positions* are still detected dynamically from the header row text (e.g., `col('Perf Week')`), not hardcoded indices — this is the companion mitigation; a structure change only breaks table-*finding*, not column parsing, and vice versa.
- If Finviz ever removes these link patterns entirely (not just restyles), `get_subindustry_data()` raises `RuntimeError: Could not locate the sub-industry table on Finviz` — a deliberate loud failure rather than silently returning wrong data. See `features/caching.md` known limitations.
