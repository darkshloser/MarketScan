# Deployment / Running

There is no "deployment" in the server sense — this is a single-user local CLI tool.

## Requirements

- Python 3.12+
- Windows 10/11, run from PowerShell or CMD
- Internet access (Finviz + Yahoo Finance + yfinance) — only available on the user's actual machine, not in any sandboxed dev environment (see `testing.md`)
- No API keys, no database — all data from public web sources, local JSON cache only

## Install

```powershell
cd MarketScan
pip install -r requirements.txt
```

`requirements.txt` includes `yfinance`, `requests`, `beautifulsoup4`, `rich`, `click`, `pandas`, `numpy`, `python-dateutil`, `lxml` — unchanged additions needed for Phase 1.5 (yfinance/pandas were already listed in Phase 1).

## Run

```powershell
python main.py                                  # full scan, default (top 3 sectors, 10 stocks each)
python main.py sectors                           # fast, ranking only
python main.py stocks -s "Solar"                 # drill into one sub-industry
python main.py news --top 5                      # news only
python main.py refresh                            # force-rebuild the sub-industry map
python main.py scan --top 20 --stocks-per 8      # override defaults for one run
```

## First-run behavior

First run scrapes and caches the sub-industry map (~5-10s). Runs within the next 7 days load it instantly from `data_cache/subindustry_map.json`. ETF technicals cache similarly but on a 6-hour TTL.

## Known operational limitation: Finviz rate limiting

Fetching stocks for 15+ sub-industries in one run can trigger HTTP 429s on Finviz's free tier. If this happens: raise `REQUEST_DELAY_MIN`/`MAX` in `config.py`, or reduce `--top`. Not expected to be an issue at the current default (`--top 3`).

## Phase 2 (planned): Windows Task Scheduler integration

Not yet built. Planned: a `schedule` command to register a Task Scheduler job, suggested to run 30 minutes after US market close (21:00 CET / 16:00 EST), logging to `logs/YYYY-MM-DD.txt`. See `roadmap.md` Phase 2 Priority 4.
