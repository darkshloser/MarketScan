# Feature: CLI Commands

**Code:** `main.py` (Click group)

## Commands

| Command | Purpose | Notes |
|---|---|---|
| *(no args)* | Same as `scan` | `cli()`'s `invoke_without_command` handler |
| `scan` | Full pipeline: rank sectors → fetch stocks → ETF confirmation → fetch news → re-rank → display everything | The default, documented flow in `architecture.md` |
| `sectors` | Ranked sub-industry table + summary only | No stocks, no news, no ETF fetch — fastest command, cache-hit runs in seconds |
| `stocks --sector "<name>"` | Drill into one sub-industry (case-insensitive substring match) — stocks + ETF confirmation + news | Since Phase 1.5, also shows the proxy ETF line if one is mapped |
| `news --top N` | 24h news only for top N sectors | Independent of the main scan's stock-fetch step |
| `refresh` | Force-rebuild the sub-industry map, bypassing cache | Normally unnecessary — map auto-refreshes weekly |

## Current defaults (post Phase 1.5)

`--top 3` (was 15), `--stocks-per 10` (was 5) — changed to match the user's actual "top 3 sub-industries, 10 stocks each" workflow. Both remain fully overridable per invocation:

```powershell
python main.py scan --top 20 --stocks-per 8   # e.g. a broader one-off scan
```

## Adding a new command

Per the project's extensibility rule (see `coding-standards.md`): a new command is just a new `@cli.command()` function in `main.py` that wires existing (or new) `data/` → `analysis/` → `output/renderer.py` functions together. Don't put scraping or scoring logic directly in the command function.
