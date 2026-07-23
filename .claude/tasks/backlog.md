# Backlog

Not yet started. Ordered roughly by priority — see `roadmap.md` for full rationale on each.

## Phase 2

1. **Breadth signal** (`analysis/breadth_analyzer.py`) — % of sub-industry member stocks above SMA20/SMA50, activates `SCORE_WEIGHTS['breadth']`. Reuse `data/yfinance_client.py`, don't rebuild it.
2. **Stock-level trend-aware ranking** — extend `analysis/stock_ranker.py` beyond today's-%-change-only. Small follow-on once (1) exists.
3. **Watchlist command** — `python main.py watchlist --file symbols.json`. Cross-references the user's personal ticker list against sub-industry rankings. Distinct from, not a replacement for, the main scan's full-market coverage.
4. **CSV export** — `python main.py scan --export results.csv`.
5. **Windows Task Scheduler integration** — `schedule` command, suggested 30 min post-market-close run.

## Phase 3 (unscoped, further out)

- RSI divergence detection per stock
- Wyckoff Distribution pattern flags
- Telegram bot → AIFund channel

## Open questions to resolve before building

- Watchlist command: exact format/location expectations for `symbols.json` beyond "162 symbols, Energy/Biotech/Copper/EV" — confirm with user before building rather than assuming.
- Breadth signal weight rebalance (trend→0.35, breadth→0.15, change→0.15, volume→0.15, news→0.10) is a *suggestion* from the original spec — confirm before activating, since it changes what "the ranking" means (same principle as ADR-007's closing note on the ETF weight).
