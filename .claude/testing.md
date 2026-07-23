# Testing

There is no formal `pytest` suite in this repo (Phase 1 shipped with informal verification: "imports, scoring engine, CLI help" per the original phase checklist). Phase 1.5 followed the same informal-but-rigorous approach — this file documents that approach so it's repeatable, not ad hoc.

## The verification pattern used in Phase 1.5 (repeat this for future changes)

1. **Syntax check everything touched:** `python -m py_compile <files>` — cheap, catches typos/import errors immediately.
2. **Unit-test pure logic with synthetic data**, independent of network access. Example: `analysis/etf_confirmation.py`'s labeling was tested with hand-built technicals dicts covering each label case (`✓`/`△`/`✕`/`—`); `data/yfinance_client.py`'s SMA/RSI math was tested against synthetic pandas DataFrames representing a clean uptrend and downtrend, confirming RSI moved the expected direction (>50 for uptrend, <50 for downtrend) and that short/empty history degrades to `None` instead of crashing.
3. **Verify inert-by-default signals are actually inert.** Any time a new `SCORE_WEIGHTS` entry ships at `0.00`, directly compare composite scores and ranking order computed with vs. without the new signal's data attached. They must be bit-identical, not just "close." This was done for the ETF signal by calling `score_and_rank()` twice (once with `etf_technicals_map`, once without) on the same synthetic sub-industry data and asserting equal scores and equal order.
4. **End-to-end smoke test via mocking, using the real CLI.** Use `click.testing.CliRunner` and `unittest.mock.patch` on the network-touching functions (`get_subindustry_data`, `get_stocks_for_subindustry`, `get_technicals_batch`, `get_news_for_subindustry`), invoke the actual `cli` object exactly as a user would (`runner.invoke(cli, ['scan', '--top', '3', ...])`), and check `exit_code == 0` plus spot-check the rendered output for each meaningfully different case (e.g., ETF confirmed / diverging / unmapped).
5. **CLI wiring sanity check:** `python main.py --help`, `python main.py scan --help`, etc. — confirms imports resolve and Click options (including new defaults) are correct, without needing any network access at all.

## Important environment caveat

**This project only has real network access (Finviz, Yahoo Finance, yfinance) on the user's actual Windows machine.** If you're verifying changes from a sandboxed dev/agent environment, live network calls will likely fail — that's expected, not a bug. What you *can* and *should* still verify from a sandbox:
- The failure path itself is graceful (no crash, empty result, sensible fallback) — this is testable by observing what actually happens when a live call fails in the sandbox.
- All the pure-logic and mocked-integration tests above, which need zero real network access.

What you *cannot* verify from a sandbox: that Finviz's actual current HTML still matches the scraper's assumptions, that Yahoo RSS/yfinance return the expected live data shape, or real-world rate-limiting behavior. Flag this explicitly rather than claiming full verification when only the mocked path was exercised.

## If a formal test suite is ever added

Natural first candidates, given what's easiest to test in isolation: `analysis/basket_scorer.py` (pure functions, deterministic), `analysis/news_scorer.py` (keyword matching, deterministic), `analysis/etf_confirmation.py` (pure functions, deterministic), `data/yfinance_client.py::_technicals_from_history` and `_compute_rsi` (pure, given a DataFrame). The `data/*_scraper.py` and `*_fetcher.py` modules would need recorded HTML/XML fixtures to test without live network — not yet built.
