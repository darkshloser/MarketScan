"""
marketscan — Sub-Industry Trend Scanner
=======================================

Usage:
  python marketscan.py                          # full scan (default)
  python marketscan.py scan                     # same as above
  python marketscan.py sectors                  # only ranked sub-industry table
  python marketscan.py stocks --sector "Solar"  # drill into one sub-industry
  python marketscan.py news                     # only 24h news for top sectors
  python marketscan.py refresh                  # force-rebuild the sub-industry map
"""

import sys
import click
from rich.console  import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

# ── project imports ────────────────────────────────────────────────────────
from config import (
    MAP_CACHE_DAYS, TOP_SECTORS_DISPLAY, TOP_STOCKS_PER_SECTOR,
    NEWS_MIN_SCORE_TO_FETCH, NEWS_MAX_STOCKS_PER_SECT,
)
from data.cache_manager   import load_cache, save_cache, clear_cache
from data.finviz_scraper  import get_subindustry_data, get_stocks_for_subindustry
from data.news_fetcher    import get_news_for_subindustry
from data.yfinance_client import load_etf_map, get_etf_for_subindustry, get_technicals_batch
from analysis.basket_scorer import score_and_rank
from analysis.news_scorer   import score_headlines
from analysis.stock_ranker  import rank_stocks, get_top_tickers
from output.renderer import (
    console,
    render_header,
    render_subindustry_table,
    render_stocks_table,
    render_news_section,
    render_summary,
)

MAP_CACHE_KEY  = 'subindustry_map'
MAP_MAX_AGE_H  = MAP_CACHE_DAYS * 24


# ── Shared helpers ─────────────────────────────────────────────────────────

def _load_subindustry_map(force_refresh: bool = False) -> list[dict]:
    """Load sub-industry data from cache, or re-scrape if stale/missing."""
    if not force_refresh:
        cached = load_cache(MAP_CACHE_KEY, max_age_hours=MAP_MAX_AGE_H)
        if cached:
            return cached

    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        transient=True,
        console=console,
    ) as progress:
        progress.add_task("Fetching sub-industry map from Finviz…", total=None)
        data = get_subindustry_data()

    if not data:
        console.print("[red]ERROR:[/] Could not fetch sub-industry data from Finviz.")
        sys.exit(1)

    save_cache(MAP_CACHE_KEY, data)
    console.print(
        f"[dim]  ✓ Sub-industry map loaded: {len(data)} sectors[/]"
    )
    return data


def _fetch_stocks_for_top(ranked: list[dict], top_n: int) -> dict[str, list]:
    """Fetch stock lists for the top N ranked sub-industries."""
    stock_map = {}
    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        BarColumn(bar_width=20),
        transient=True,
        console=console,
    ) as progress:
        task = progress.add_task("Fetching stocks for top sectors…", total=top_n)
        for s in ranked[:top_n]:
            progress.update(task, description=f"Fetching stocks: {s['name']}")
            try:
                stocks = get_stocks_for_subindustry(s['screener_url'])
                stock_map[s['name']] = rank_stocks(stocks)
            except Exception as e:
                console.print(f"[dim]  ! Could not fetch stocks for {s['name']}: {e}[/]")
                stock_map[s['name']] = []
            progress.advance(task)
    return stock_map


def _fetch_etf_confirmation_for_top(
    ranked: list[dict], etf_map: dict[str, str], top_n: int
) -> dict[str, dict]:
    """
    For the top N ranked sub-industries, look up each one's proxy ETF (if any)
    and batch-fetch technicals in a single request (Phase 1.5). This is a
    supplementary, display-only signal — see analysis/etf_confirmation.py.
    Sub-industries with no mapped ETF, or whose ETF fetch fails, are simply
    absent from the returned dict (graceful — not an error).
    """
    name_to_ticker = {}
    for s in ranked[:top_n]:
        ticker = get_etf_for_subindustry(s['name'], etf_map)
        if ticker:
            name_to_ticker[s['name']] = ticker

    if not name_to_ticker:
        return {}

    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        transient=True,
        console=console,
    ) as progress:
        progress.add_task("Checking proxy ETF confirmation…", total=None)
        technicals_by_ticker = get_technicals_batch(list(set(name_to_ticker.values())))

    result = {}
    for name, ticker in name_to_ticker.items():
        tech = technicals_by_ticker.get(ticker)
        if tech is not None:
            tech = dict(tech)
            tech['ticker'] = ticker
            result[name] = tech
    return result


def _fetch_news_for_top(ranked: list[dict], stock_map: dict, top_n: int) -> tuple[dict, dict]:
    """
    Fetch 24h news for top N sectors that score above the threshold.
    Returns (news_map dict, sentiment_map dict).
    """
    news_map      = {}   # name → list of headline dicts
    sentiment_map = {}   # name → float sentiment

    eligible = [
        s for s in ranked[:top_n]
        if s.get('score', 0) >= NEWS_MIN_SCORE_TO_FETCH
    ]

    if not eligible:
        return news_map, sentiment_map

    with Progress(
        SpinnerColumn(),
        TextColumn("[cyan]{task.description}"),
        transient=True,
        console=console,
    ) as progress:
        task = progress.add_task("Fetching 24h news…", total=len(eligible))
        for s in eligible:
            progress.update(task, description=f"News: {s['name']}")
            tickers = get_top_tickers(
                stock_map.get(s['name'], []),
                n=NEWS_MAX_STOCKS_PER_SECT,
            )
            if not tickers:
                progress.advance(task)
                continue
            try:
                headlines = get_news_for_subindustry(tickers)
                sentiment = score_headlines(headlines)
                news_map[s['name']]      = headlines
                sentiment_map[s['name']] = sentiment
            except Exception:
                pass
            progress.advance(task)

    return news_map, sentiment_map


# ── CLI group ──────────────────────────────────────────────────────────────

@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """MarketScan — daily sub-industry trend scanner.

    Run with no arguments for the full scan (sectors + stocks + news).
    """
    if ctx.invoked_subcommand is None:
        ctx.invoke(scan)


# ── COMMAND: scan (default — runs everything sequentially) ─────────────────

@cli.command()
@click.option('--top', default=TOP_SECTORS_DISPLAY, show_default=True,
              help='Number of top sub-industries to display.')
@click.option('--stocks-per', default=TOP_STOCKS_PER_SECTOR, show_default=True,
              help='Number of stocks to show per sub-industry.')
@click.option('--refresh', is_flag=True, default=False,
              help='Force-refresh the sub-industry map even if cached.')
def scan(top, stocks_per, refresh):
    """Full scan: ranked sectors → best stocks → 24h news. (DEFAULT)"""

    render_header()

    # ── Step 1: load sub-industry map ────────────────────────────────────
    console.print("[bold white]Step 1/4[/] Loading sub-industry data…")
    subindustries = _load_subindustry_map(force_refresh=refresh)

    # ── Step 2: initial score & rank (without news yet) ──────────────────
    console.print("[bold white]Step 2/4[/] Scoring all sub-industries…")
    ranked = score_and_rank(subindustries)

    # Add vol arrows before rendering
    for s in ranked:
        rv = s.get('rel_volume')
        if rv is None:            s['vol_arrows'] = '—'
        elif rv >= 2.0:           s['vol_arrows'] = '↑↑↑'
        elif rv >= 1.4:           s['vol_arrows'] = '↑↑'
        elif rv >= 1.1:           s['vol_arrows'] = '↑'
        elif rv >= 0.8:           s['vol_arrows'] = '→'
        else:                     s['vol_arrows'] = '↓'

    render_subindustry_table(ranked, top_n=top)

    # ── ETF confirmation (Phase 1.5) — supplementary, display-only ───────
    # Inert on ranking (SCORE_WEIGHTS['etf'] is 0.00 by default); attaches
    # each top sub-industry's proxy ETF technicals for display alongside
    # its stock table further down.
    etf_map = load_etf_map()
    etf_technicals_map = _fetch_etf_confirmation_for_top(ranked, etf_map, top_n=top)
    if etf_technicals_map:
        ranked = score_and_rank(subindustries, etf_technicals_map=etf_technicals_map)

    # ── Step 3: fetch stocks for top sectors ─────────────────────────────
    console.print(f"[bold white]Step 3/4[/] Fetching top stocks for best {top} sectors…")
    stock_map = _fetch_stocks_for_top(ranked, top_n=top)

    # ── Step 4: fetch 24h news and re-rank ───────────────────────────────
    console.print("[bold white]Step 4/4[/] Fetching 24h news (last pass)…")
    news_map, sentiment_map = _fetch_news_for_top(ranked, stock_map, top_n=top)

    # Re-rank with news sentiment included (ETF technicals carried through
    # so they aren't lost on this second pass)
    if sentiment_map:
        ranked = score_and_rank(
            subindustries, news_map=sentiment_map, etf_technicals_map=etf_technicals_map
        )
        for s in ranked:
            rv = s.get('rel_volume')
            if rv is None:    s['vol_arrows'] = '—'
            elif rv >= 2.0:   s['vol_arrows'] = '↑↑↑'
            elif rv >= 1.4:   s['vol_arrows'] = '↑↑'
            elif rv >= 1.1:   s['vol_arrows'] = '↑'
            elif rv >= 0.8:   s['vol_arrows'] = '→'
            else:             s['vol_arrows'] = '↓'

        console.print()
        console.print("[dim]  ✓ Ranking updated with news sentiment[/]")
        console.print()
        render_subindustry_table(ranked, top_n=top)

    # ── Output: stocks + news per sector ─────────────────────────────────
    console.print()
    console.rule("[bold cyan]Best Stocks by Sub-Industry[/]", style='cyan')
    console.print()

    for s in ranked[:top]:
        name    = s['name']
        stocks  = stock_map.get(name, [])
        render_stocks_table(name, stocks, top_n=stocks_per, etf_technicals=s.get('etf_technicals'))

        if name in news_map and news_map[name]:
            render_news_section(name, news_map[name])

        console.print()

    # ── Summary ───────────────────────────────────────────────────────────
    render_summary(ranked, top_n=5)


# ── COMMAND: sectors (sector ranking only) ─────────────────────────────────

@cli.command()
@click.option('--top', default=TOP_SECTORS_DISPLAY, show_default=True,
              help='Number of sub-industries to show.')
@click.option('--refresh', is_flag=True, default=False,
              help='Force-refresh the sub-industry map.')
def sectors(top, refresh):
    """Show ranked sub-industry table only (no stocks, no news)."""
    render_header()
    subindustries = _load_subindustry_map(force_refresh=refresh)
    ranked        = score_and_rank(subindustries)

    for s in ranked:
        rv = s.get('rel_volume')
        if rv is None:    s['vol_arrows'] = '—'
        elif rv >= 2.0:   s['vol_arrows'] = '↑↑↑'
        elif rv >= 1.4:   s['vol_arrows'] = '↑↑'
        elif rv >= 1.1:   s['vol_arrows'] = '↑'
        elif rv >= 0.8:   s['vol_arrows'] = '→'
        else:             s['vol_arrows'] = '↓'

    render_subindustry_table(ranked, top_n=top)
    render_summary(ranked, top_n=5)


# ── COMMAND: stocks (drill into one sub-industry) ──────────────────────────

@cli.command()
@click.option('--sector', '-s', required=True,
              help='Sub-industry name (e.g. "Solar", "Copper", "Biotechnology").')
@click.option('--top', default=TOP_STOCKS_PER_SECTOR, show_default=True,
              help='Number of stocks to display.')
def stocks(sector, top):
    """Drill into a specific sub-industry and show its top stocks + 24h news."""
    render_header()

    # Find matching sub-industry from cache or fresh scrape
    subindustries = _load_subindustry_map()
    matches = [
        s for s in subindustries
        if sector.lower() in s['name'].lower()
    ]

    if not matches:
        console.print(f"[red]No sub-industry matching '[bold]{sector}[/bold]' found.[/]")
        console.print("[dim]Tip: run [white]python marketscan.py sectors[/white] to see all names.[/]")
        sys.exit(1)

    target = matches[0]
    console.print(f"[bold cyan]{target['name']}[/]  "
                  f"({target['stock_count']} stocks)\n")

    with Progress(SpinnerColumn(), TextColumn("[cyan]{task.description}"),
                  transient=True, console=console) as p:
        p.add_task(f"Fetching stocks for {target['name']}…", total=None)
        raw_stocks = get_stocks_for_subindustry(target['screener_url'])

    ranked_stocks = rank_stocks(raw_stocks)

    etf_ticker = get_etf_for_subindustry(target['name'])
    etf_technicals = None
    if etf_ticker:
        etf_results = get_technicals_batch([etf_ticker])
        if etf_ticker in etf_results:
            etf_technicals = dict(etf_results[etf_ticker])
            etf_technicals['ticker'] = etf_ticker

    render_stocks_table(target['name'], ranked_stocks, top_n=top, etf_technicals=etf_technicals)

    # 24h news for top 3 tickers
    tickers = get_top_tickers(ranked_stocks, n=NEWS_MAX_STOCKS_PER_SECT)
    if tickers:
        with Progress(SpinnerColumn(), TextColumn("[cyan]{task.description}"),
                      transient=True, console=console) as p:
            p.add_task("Fetching 24h news…", total=None)
            news = get_news_for_subindustry(tickers)

        render_news_section(target['name'], news)


# ── COMMAND: news (last 24h news for top sectors only) ─────────────────────

@cli.command()
@click.option('--top', default=5, show_default=True,
              help='Number of top sectors to fetch news for.')
def news(top):
    """Show last 24h news for the top-ranked sub-industries."""
    render_header()

    subindustries = _load_subindustry_map()
    ranked        = score_and_rank(subindustries)

    console.print(f"[bold]24h News — top {top} sub-industries[/]\n")

    for s in ranked[:top]:
        with Progress(SpinnerColumn(), TextColumn("[cyan]{task.description}"),
                      transient=True, console=console) as p:
            p.add_task(f"Fetching news: {s['name']}…", total=None)
            raw_stocks = get_stocks_for_subindustry(s['screener_url'])

        tickers  = get_top_tickers(rank_stocks(raw_stocks), n=NEWS_MAX_STOCKS_PER_SECT)
        headlines = get_news_for_subindustry(tickers) if tickers else []
        render_news_section(s['name'], headlines)
        console.print()


# ── COMMAND: refresh (force-rebuild the map) ───────────────────────────────

@cli.command()
def refresh():
    """Force-refresh the sub-industry map (normally refreshes weekly)."""
    console.print("[cyan]Clearing cached sub-industry map…[/]")
    clear_cache(MAP_CACHE_KEY)
    data = _load_subindustry_map(force_refresh=True)
    console.print(
        f"[green]✓ Sub-industry map rebuilt: {len(data)} sectors cached.[/]"
    )


# ── Entry point ────────────────────────────────────────────────────────────

if __name__ == '__main__':
    cli()
