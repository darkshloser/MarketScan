# Architecture

## Component diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         main.py (CLI)                           │
│  click group → scan / sectors / stocks / news / refresh         │
└──────────┬─────────────────┬──────────────────┬────────────────┘
           │                 │                  │
           ▼                 ▼                  ▼
┌──────────────────┐ ┌──────────────┐ ┌────────────────────────┐
│  data/            │ │  analysis/   │ │  output/               │
│                    │ │              │ │                        │
│ finviz_scraper.py  │ │ basket_      │ │ renderer.py            │
│ news_fetcher.py    │ │  scorer.py   │ │ (Rich tables, panels,  │
│ cache_manager.py   │ │ news_scorer  │ │  colors, progress)     │
│ yfinance_client.py │ │ stock_ranker │ │                        │
│                     │ │ etf_         │ │                        │
│                     │ │  confirmation│ │                        │
└──────────────────┘ └──────────────┘ └────────────────────────┘
           │
           ▼
┌──────────────────┐
│  config.py       │
│  (all settings)  │
└──────────────────┘
           │
           ▼
┌──────────────────┐
│  data_cache/     │
│  (JSON files)    │
└──────────────────┘
```

## Layering rule (do not violate)

- **`data/`** — HTTP requests and HTML/XML/RSS parsing only. No scoring logic, no display logic.
- **`analysis/`** — pure functions that take dicts and return scores/rankings. No `requests` calls, no `rich` imports.
- **`output/renderer.py`** — the *only* place terminal output happens. `main.py` never calls `console.print` directly for data (only occasionally for simple step/status lines); it calls `render_*` functions.
- **`config.py`** — every weight, threshold, cache TTL, and HTTP setting lives here. No magic numbers scattered in other files.
- **`main.py`** — orchestration only: wires the CLI options to the data/analysis/output layers in the right order. Business logic does not belong here.

This separation is what makes each `features/*.md` file mostly self-contained — a feature's algorithm, its data source, and its display are each in exactly one predictable file.

## File structure

```
MarketScan/
│
├── main.py                       ← CLI entry point (click group, 5 commands)
├── config.py                     ← All settings, weights, thresholds
├── requirements.txt
│
├── data/
│   ├── cache_manager.py          ← JSON file cache (save/load/clear), used by map cache + ETF technicals cache
│   ├── finviz_scraper.py         ← Finviz groups page + per-sub-industry screener scraping
│   ├── news_fetcher.py           ← Yahoo RSS + stockanalysis.com fallback (24h only, never cached)
│   ├── yfinance_client.py        ← Batched yfinance fetch + cache (Phase 1.5; shared by ETF confirmation and, later, Phase 2 breadth)
│   └── subindustry_etf_map.json  ← Hand-curated sub-industry → proxy ETF ticker map (Phase 1.5)
│
├── analysis/
│   ├── basket_scorer.py          ← Composite score computation + ranking (trend/change/volume/news/etf)
│   ├── news_scorer.py            ← Keyword-based headline sentiment
│   ├── stock_ranker.py           ← Rank stocks within a sub-industry (today's % change + volume)
│   └── etf_confirmation.py       ← ETF confirmation labeling (Phase 1.5, supplementary only)
│
├── output/
│   └── renderer.py               ← All terminal output (Rich library) — tables, panels, colors, progress
│
├── data_cache/                   ← Auto-created; JSON cache files (sub-industry map, ETF technicals)
│
└── .claude/                      ← This knowledge base
```

## Data flow — `scan` command (the primary path)

```
START
  │
  ├─ Load sub-industry map (cache_manager: 7-day TTL, or scrape Finviz groups page fresh)
  │
  ├─ Score all ~148 sub-industries → basket_scorer.score_and_rank() → sorted list
  │    (trend 45% + change 20% + volume 20% + news 15% [defaulted to 0 pre-fetch] + etf 0%)
  │
  ├─ Display initial ranked table
  │
  ├─ ETF confirmation (Phase 1.5, supplementary):
  │    for each of the top N sub-industries, look up its proxy ETF (subindustry_etf_map.json),
  │    batch-fetch SMA20/50 + RSI via yfinance_client.get_technicals_batch() (ONE request for
  │    all top-N tickers), attach to each ranked entry. Inert on score/order — see ADR-007.
  │
  ├─ For each of top N sub-industries: Finviz screener → member stocks → stock_ranker.rank_stocks()
  │
  ├─ For each of top N sub-industries scoring ≥ NEWS_MIN_SCORE_TO_FETCH:
  │    Yahoo Finance RSS (fallback: stockanalysis.com) → 24h headlines for top 3 stocks
  │    → news_scorer.score_headlines() → sentiment float
  │
  ├─ Re-rank all sub-industries with news sentiment (and ETF technicals carried through)
  │
  ├─ Display updated ranked table
  │
  ├─ For each top sub-industry: stocks table + proxy ETF confirmation line + news panel
  │
  └─ Display summary footer (top 5 at a glance)
END
```

## Data sources

| Source | Used for | Cached? |
|---|---|---|
| Finviz groups page (`groups.ashx?g=subindustry`) | Sub-industry basket performance (1W/1M/3M/6M/1Y/today/rel-vol) | 7 days |
| Finviz screener (`screener.ashx&v=111`, per sub-industry) | Member stock list: ticker, price, today's %, volume | Not cached (fetched per scan for top N only) |
| Yahoo Finance RSS (`feeds.finance.yahoo.com/rss/2.0/headline`) | 24h news headlines, primary source | Never cached |
| stockanalysis.com news page | 24h news headlines, fallback if Yahoo RSS empty | Never cached |
| yfinance (`yf.download`, batched) | Proxy ETF technicals: price, SMA20, SMA50, RSI14 | 6 hours |

See `features/*.md` for the detailed algorithm behind each of these.
