# Completed

## Phase 1 — Full pipeline (date not recorded — prior to this knowledge base)

Finviz scraping (groups + screener), composite scoring engine, 24h news fetch + keyword sentiment, Rich terminal renderer, 5-command CLI (`scan`/`sectors`/`stocks`/`news`/`refresh`). Full detail: `roadmap.md`.

## Phase 1.5 — Configurable top-N + ETF confirmation signal (2026-07-23)

**Trigger:** User clarified the intended workflow (rank sub-industries by related ETFs if reasonable → top 3 sub-industries → 10 most bullish stocks each, both counts configurable) and asked for a plan, then asked to implement it.

**Delivered:**
- `config.py`: `TOP_SECTORS_DISPLAY` 15→3, `TOP_STOCKS_PER_SECTOR` 5→10; added `SCORE_WEIGHTS['etf']=0.00` and ETF settings block
- `data/subindustry_etf_map.json` — new, 41 curated entries
- `data/yfinance_client.py` — new, batched yfinance fetch + 6h cache, built as shared infra for Phase 2 reuse
- `analysis/etf_confirmation.py` — new, SMA/RSI confirmation labeling
- `analysis/basket_scorer.py` — added inert `etf` term to `compute_composite_score()`, extended `score_and_rank()` to accept/carry `etf_technicals_map`
- `main.py` — new `_fetch_etf_confirmation_for_top()` helper, wired into `scan` (silent enrichment pass, carried through the news re-rank) and `stocks` (single-sub-industry lookup)
- `output/renderer.py` — new `_etf_confirmation_line()`, `render_stocks_table()` gained `etf_technicals` param

**Design decision:** ETF data supplements, never replaces, the Finviz basket ranking — see ADR-007. Confirmed with the user via explicit question before building (not assumed).

**Verification performed:**
- `py_compile` on all touched/new files
- Confirmed composite score and ranking order are bit-identical with/without ETF data attached (direct comparison test, not just code inspection)
- Unit-tested confirmation labeling logic (`✓`/`△`/`✕`/`—` cases) and RSI/SMA math against synthetic up-trend/down-trend/short-history/empty pandas data
- Full mocked end-to-end `scan` run via Click's `CliRunner` (exit code 0; correct rendering for confirmed, diverging, and unmapped ETF cases)
- CLI help text confirmed new defaults (`--top 3`, `--stocks-per 10`) show correctly
- Live yfinance network call attempted and failed *only* due to this sandbox's outbound network restrictions (same constraint Finviz has here) — the failure path itself was verified graceful (empty dict, no crash); real-network behavior needs its first live check on the user's actual machine

**Known gap explicitly carried forward, not fixed in this phase:** stock-level "most bullish" selection still uses today's-%-change only (see `features/stock-ranking.md`, Phase 2 Priority 1b in `roadmap.md`).

**Also delivered this session:** `.claude/` knowledge base (this structure) — created to reduce token cost and improve precision on future tasks about this project's features and history.
