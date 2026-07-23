# Coding Standards

Derived from the project's non-functional requirements and the patterns actually used across the codebase (Phase 1 + Phase 1.5). Follow these when adding or modifying anything.

## Layering (strict — see architecture.md)

- `data/` — HTTP/scraping/parsing only. Never import `rich` or do scoring math here.
- `analysis/` — pure functions on dicts, no `requests`, no `rich`.
- `output/renderer.py` — the *only* file that calls `console.print` for actual data output. `main.py` may print simple one-line status/step messages, nothing more.
- `config.py` — every weight, threshold, TTL, and HTTP setting. No magic numbers elsewhere.

## Configuration

- All `SCORE_WEIGHTS` values must sum to 1.0 — enforced by convention/documentation, not by a code check (a validator is a reasonable Phase 2+ addition if this ever gets violated by mistake).
- New scoring signals should default their weight to `0.00` when first introduced (see `breadth`, `etf`) — land the plumbing and verify it's inert before activating it. Don't ship a new signal already influencing rankings.
- Paths always via `pathlib.Path`, never hardcoded Unix-style strings — this runs on Windows.

## Error handling

- Individual stock/news/ETF fetch failures must **never** abort the whole scan — log a warning (`console.print(f"[dim]  ! ...[/]")`) and continue with partial data.
- Missing data fields get neutral defaults (score 50, not 0 and not a crash) — a missing signal should never look like a strongly bearish one.
- A genuinely fatal condition (can't locate the Finviz table at all) raises loudly (`RuntimeError`) rather than silently returning empty/wrong data — see ADR-005.

## Adding a new signal (the established pattern)

Look at how `etf` was added in Phase 1.5 as the template:
1. Add the weight to `SCORE_WEIGHTS` in `config.py`, defaulted to `0.00`.
2. Write a pure scoring function in `analysis/` that accepts optional/`None` input gracefully and returns `[0,100]`.
3. Wire it into `compute_composite_score()` and `score_and_rank()` (accept an optional `*_map` parameter, mirroring `news_map`/`etf_technicals_map`).
4. Fetch the underlying data in `data/`, called from `main.py`, scoped to top-N only if it involves network requests.
5. Display it in `output/renderer.py`, gracefully omitted when absent — never rendered as an error or a misleading zero.
6. Verify old rankings are unaffected before considering the feature "landed" (see `testing.md`).

## Rate limiting / anti-blocking (Finviz + Yahoo RSS scraping)

- Every scraping HTTP request goes through a human-like random delay (`REQUEST_DELAY_MIN`/`MAX`, 1.8-3.5s) — never remove this to "speed things up."
- Browser-like headers (`REQUEST_HEADERS` in `config.py`) on every request.
- Scope reduction (top-N sectors, top-3-stocks-for-news) is the primary defense against rate limiting, not caching — see ADR-004.
- yfinance calls are the exception: batch them (`yf.download(tickers, ...)` with a list) instead of looping per-ticker — see `data/yfinance_client.py`. This is a genuinely better pattern than the scraping code's sequential-with-delays approach, available because yfinance exposes real batch endpoints and Finviz/Yahoo-RSS don't.

## Style notes observed in the existing code

- Docstrings on every public function, explaining *why* not just *what* where the reasoning isn't obvious (see `basket_scorer.py`'s `_trend_score`).
- Type hints on function signatures (`dict | None`, `list[dict]`, etc.) throughout — keep using them.
- Small, single-purpose helper functions over large ones (e.g., `_pct_colour`, `_score_colour`, `_fmt_pct` in `renderer.py` rather than one giant formatter).
