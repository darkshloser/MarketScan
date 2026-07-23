# MarketScan — Project Knowledge Base

> Entry point for any agent working on this project. This file is deliberately short — it orients and points elsewhere. Don't duplicate detail here; add it to the relevant file below and link it.

## What this is

A Windows/PowerShell CLI tool (`python main.py`) that scans ~148 GICS sub-industries daily, ranks them by trend strength, and surfaces the best-performing stocks within the top-ranked ones — plus last-24h news and, since Phase 1.5, a proxy-ETF confirmation signal. Single user, runs locally, no database, no API keys.

**Core philosophy:** capital rotates at the sector level before individual stocks move. Top-down: rank sub-industries first, then drill into stocks within the strongest ones. The user trades stocks/ETFs directly (no margin, no overnight leverage), prefers range/mean-reversion setups.

## Where to look

| Question | File |
|---|---|
| How is the codebase organized? What talks to what? | `architecture.md` |
| What's built, what's planned, what's next? | `roadmap.md` |
| Why was X built this way instead of the obvious alternative? | `decisions/ADR-*.md` |
| How does feature X actually work (algorithm, config, edge cases)? | `features/*.md` |
| What's queued up to build next? What was just finished? | `tasks/backlog.md`, `tasks/current-sprint.md`, `tasks/completed.md` |
| What conventions does this code follow? | `coding-standards.md` |
| How do I verify a change didn't break anything? | `testing.md` |
| How does the user actually run this day to day? | `deployment.md` |

## Fast facts (things every task needs)

- **Entry point:** `main.py` (Click CLI group). No-args invocation = `scan` command.
- **Config is centralized** in `config.py` — weights, thresholds, cache TTLs, HTTP settings, ETF settings. Never hardcode a number that belongs there.
- **Layering is strict:** `data/` = HTTP/scraping only, `analysis/` = scoring only (no requests), `output/renderer.py` = all terminal display (nowhere else). Adding a feature almost always means one function in each of these three layers, wired together in `main.py`.
- **Composite score** = `trend×0.45 + change×0.20 + volume×0.20 + news×0.15 + etf×0.00`. All five components are always computed; weights of 0.00 (`breadth`, `etf`) are deliberately dormant placeholders, not missing features — see `decisions/ADR-007-etf-supplement-not-replace.md` and `roadmap.md`.
- **Two data-freshness rules that must never change without a deliberate decision:** the sub-industry map caches for 7 days; news is *never* cached (see `decisions/ADR-003-no-news-caching.md`).
- **Current defaults:** top 3 sub-industries, top 10 stocks per sub-industry (both CLI-overridable via `--top`/`--stocks-per`). Changed from 15/5 in Phase 1.5 to match actual usage.
- **Runs on the user's Windows machine**, not in a sandboxed dev environment — Finviz and Yahoo Finance network access only works there. Don't assume live-network test results from a sandbox reflect real behavior; see `testing.md`.

## Project history in one paragraph

Phase 1 (complete) built the full pipeline: Finviz scraping, composite scoring, news sentiment, Rich terminal rendering, 5-command CLI. Phase 1.5 (complete, 2026-07-23) added a supplementary sub-industry ETF confirmation signal (SMA20/50 + RSI via yfinance, batched and cached) shown alongside top stock picks, plus changed the default top-N/top-M to match the user's actual top-3-sectors/10-stocks workflow — both fully additive, composite scoring untouched. Phase 2 (planned) adds a breadth signal, a personal watchlist command, CSV export, and Windows Task Scheduler integration. Full detail in `roadmap.md`.
