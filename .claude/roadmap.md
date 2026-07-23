# Roadmap

## Phase 1 — COMPLETE

- [x] Finviz sub-industry scraper (groups page + screener)
- [x] JSON cache manager (weekly auto-refresh for the sub-industry map)
- [x] Time-weighted composite scoring engine (trend/change/volume/news)
- [x] 24h news fetcher (Yahoo RSS + stockanalysis.com fallback)
- [x] Keyword-based news sentiment scorer
- [x] Stock ranker within sub-industries (today's % change + volume)
- [x] Rich terminal renderer (tables, panels, colors, progress spinners)
- [x] CLI with 5 commands: `scan`, `sectors`, `stocks`, `news`, `refresh`
- [x] Single-command full scan (`python main.py`)

## Phase 1.5 — COMPLETE (2026-07-23)

Triggered by the user clarifying the actual intended workflow: rank sub-industries → take the top N → select the M most bullish stocks in each, with N and M configurable, plus using ETFs as a confirmation/tradeable-instrument signal. Full design reasoning in `decisions/ADR-007-etf-supplement-not-replace.md`.

- [x] Config defaults changed: `TOP_SECTORS_DISPLAY` 15→3, `TOP_STOCKS_PER_SECTOR` 5→10 (still fully overridable via `--top`/`--stocks-per` — this was already wired, just needed different defaults)
- [x] `data/subindustry_etf_map.json` — hand-curated sub-industry → proxy ETF map (41 entries to start; extend opportunistically)
- [x] `data/yfinance_client.py` — shared, batched yfinance fetch layer with 6h cache (built generically so Phase 2's breadth signal can reuse it instead of duplicating fetch/cache logic)
- [x] `analysis/etf_confirmation.py` — SMA20/50 + RSI14 based confirmation labeling (`✓ Confirmed` / `△ Mixed` / `✕ Diverging` / `— No ETF`)
- [x] `SCORE_WEIGHTS['etf']` added at 0.00 (dormant, same pattern as `breadth`) — composite score and ranking order verified bit-identical with/without ETF data attached
- [x] Wired into `scan` and `stocks` commands; proxy ETF line rendered under each sub-industry's stock table, omitted cleanly when unmapped
- [x] Verified: unit tests on RSI/SMA math (synthetic up/down trend data), full mocked end-to-end `scan` via `CliRunner` (exit 0, correct output for confirmed/diverging/unmapped cases)

**Known gap carried forward, not yet built:** stock-level selection within a sub-industry still ranks by today's % change only, not multi-day trend (see `features/stock-ranking.md` and Phase 2 notes below). Flagged during Phase 1.5 but out of scope for it.

## Phase 2 — Planned

**Priority 1: Breadth signal (SMA20/SMA50 across sub-industry membership)**
- Activate `SCORE_WEIGHTS['breadth']` (currently 0.00)
- New `analysis/breadth_analyzer.py`: for each stock in a sub-industry's basket, fetch 60 days OHLCV, compute % above SMA20 and % above SMA50
- Formula: `breadth_score = (pct_above_sma20 × 0.6) + (pct_above_sma50 × 0.4)`
- Suggested rebalance: trend→0.35, breadth→0.15, change→0.15, volume→0.15, news→0.10 (etf stays 0.00 unless separately activated)
- **Build note:** reuse `data/yfinance_client.py` (built in Phase 1.5 specifically to be shared) rather than writing a second yfinance integration

**Priority 1b (follow-on, small once Priority 1 exists): Stock-level "most bullish" ranking**
- `analysis/stock_ranker.py` currently ranks only by today's % change + volume presence
- Extend to pull 5-day/20-day trend for the bounded candidate pool (already only ~10-25 stocks per top sub-industry) via `yfinance_client`
- Directly addresses the Phase 1.5 known gap above

**Priority 2: Watchlist command**
- `python main.py watchlist --file symbols.json`
- Load the user's personal curated ticker list (separate from, and much smaller than, full sub-industry membership — see `features/subindustry-ranking.md` for why these are different populations)
- Compute individual scores per symbol, map to Finviz sub-industry, cross-reference against the main scan's sub-industry rankings

**Priority 3: Export**
- `python main.py scan --export results.csv`
- Ranked sub-industries + top stocks to CSV

**Priority 4: Scheduling**
- `schedule` command to register a Windows Task Scheduler job
- Suggested run time: 30 min after US market close (21:00 CET / 16:00 EST)
- Log output to `logs/YYYY-MM-DD.txt`

## Phase 3 — Future considerations (unscoped)

- RSI divergence detection per stock (bearish divergence = possible institutional distribution signal)
- Wyckoff Distribution pattern flags
- Telegram bot integration — post top-3 sub-industries + top stocks to the user's AIFund channel/topic

Phase 1.5's ETF confirmation (SMA/RSI via yfinance) is a lightweight precursor to this — the yfinance technicals pipeline it established is the natural foundation Phase 3's divergence/pattern work would build on.
