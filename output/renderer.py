"""
Terminal renderer using Rich.

All display logic lives here — main.py only calls render_* functions.
"""

from datetime import datetime, timezone
from rich.console import Console
from rich.table   import Table
from rich.panel   import Panel
from rich.text    import Text
from rich.rule    import Rule
from rich.padding import Padding
from rich         import box
from analysis.news_scorer import news_score_to_label
from analysis.etf_confirmation import confirmation_label, CONFIRMED, MIXED, DIVERGING
from config import ETF_SMA_SHORT, ETF_SMA_LONG

console = Console()


# ── Colour helpers ────────────────────────────────────────────────────────────

def _pct_colour(val: float | None) -> str:
    if val is None:   return 'dim'
    if val >= 5:      return 'bright_green'
    if val >= 1:      return 'green'
    if val >= -1:     return 'yellow'
    if val >= -5:     return 'red'
    return 'bright_red'


def _score_colour(score: float) -> str:
    if score >= 75:  return 'bright_green'
    if score >= 60:  return 'green'
    if score >= 45:  return 'yellow'
    if score >= 30:  return 'red'
    return 'bright_red'


def _fmt_pct(val: float | None, show_plus: bool = True) -> Text:
    if val is None:
        return Text('—', style='dim')
    sign = '+' if (val > 0 and show_plus) else ''
    return Text(f"{sign}{val:.2f}%", style=_pct_colour(val))


def _fmt_score(score: float) -> Text:
    return Text(f"{score:.1f}", style=_score_colour(score))


def _vol_arrows(rel_vol: float | None) -> str:
    if rel_vol is None:   return '—'
    if rel_vol >= 2.0:    return '[bright_green]↑↑↑[/]'
    if rel_vol >= 1.4:    return '[green]↑↑[/]'
    if rel_vol >= 1.1:    return '[yellow]↑[/]'
    if rel_vol >= 0.8:    return '[dim]→[/]'
    return '[red]↓[/]'


# ── Header ────────────────────────────────────────────────────────────────────

def render_header():
    now = datetime.now()
    console.print()
    console.rule(
        f"[bold cyan] MARKETSCAN [/] [dim]Sub-Industry Trend Scanner[/]  "
        f"[dim]{now.strftime('%A, %d %b %Y  %H:%M')}[/]",
        style='cyan'
    )
    console.print()


# ── Sub-industry table ────────────────────────────────────────────────────────

def render_subindustry_table(ranked: list[dict], top_n: int = 15):
    """Print the main ranked sub-industry table."""

    table = Table(
        box=box.SIMPLE_HEAD,
        show_header=True,
        header_style='bold white',
        pad_edge=False,
        expand=False,
    )

    table.add_column('#',           justify='right',  style='dim',         width=3)
    table.add_column('Sub-Industry',justify='left',                        min_width=26)
    table.add_column('Score',       justify='right',                       width=6)
    table.add_column('1W',          justify='right',                       width=7)
    table.add_column('1M',          justify='right',                       width=7)
    table.add_column('3M',          justify='right',                       width=7)
    table.add_column('6M',          justify='right',                       width=7)
    table.add_column('Today',       justify='right',                       width=7)
    table.add_column('Vol',         justify='center',                      width=5)
    table.add_column('News',        justify='center',                      width=5)
    table.add_column('Stocks',      justify='right',  style='dim',         width=6)

    for i, s in enumerate(ranked[:top_n], 1):
        news_label = news_score_to_label(s.get('news_sentiment', 0.0))
        news_style = (
            'green'  if s.get('news_sentiment', 0) >= 0.15 else
            'red'    if s.get('news_sentiment', 0) <= -0.15 else
            'yellow'
        )

        table.add_row(
            str(i),
            s['name'],
            _fmt_score(s['score']),
            _fmt_pct(s.get('perf_1w')),
            _fmt_pct(s.get('perf_1m')),
            _fmt_pct(s.get('perf_3m')),
            _fmt_pct(s.get('perf_6m')),
            _fmt_pct(s.get('change')),
            Text(s.get('vol_arrows', '—')),
            Text(news_label, style=news_style),
            str(s.get('stock_count', '—')),
        )

    console.print(
        Panel(
            table,
            title='[bold]Ranked Sub-Industries[/]',
            subtitle=f'[dim]top {min(top_n, len(ranked))} of {len(ranked)} | '
                     f'score = trend 45% · today 20% · volume 20% · news 15%[/]',
            border_style='cyan',
            padding=(0, 1),
        )
    )
    console.print()


# ── Stocks table ──────────────────────────────────────────────────────────────

def _etf_confirmation_line(etf_technicals: dict) -> str:
    """
    One-line proxy-ETF reference shown under a sub-industry's stock table
    (Phase 1.5). Supplementary/display-only — never affects ranking unless
    ETF_CONFIRMATION_WEIGHT is explicitly raised above 0 in config.py.
    """
    ticker     = etf_technicals.get('ticker', '?')
    price      = etf_technicals.get('price')
    change_pct = etf_technicals.get('change_pct')
    rsi        = etf_technicals.get('rsi')
    label      = confirmation_label(etf_technicals)

    price_str = f"${price:.2f}" if price is not None else '—'

    if change_pct is None:
        change_str, change_style = '—', 'dim'
    else:
        sign = '+' if change_pct > 0 else ''
        change_str   = f"{sign}{change_pct:.2f}%"
        change_style = _pct_colour(change_pct)

    label_style = {CONFIRMED: 'green', MIXED: 'yellow', DIVERGING: 'red'}.get(label, 'dim')
    rsi_str     = f"RSI {rsi:.0f}" if rsi is not None else "RSI —"

    return (
        f"  [dim]Proxy ETF:[/] [bold cyan]{ticker}[/]  {price_str}  "
        f"[{change_style}]{change_str}[/] today  "
        f"[{label_style}]{label}[/]  "
        f"[dim]({rsi_str}, SMA{ETF_SMA_SHORT}/{ETF_SMA_LONG})[/]"
    )


def render_stocks_table(
    subindustry_name: str,
    stocks: list[dict],
    top_n: int = 5,
    etf_technicals: dict | None = None,
):
    """Print top stocks for one sub-industry, plus its proxy ETF confirmation
    line if one is mapped and its technicals were fetched successfully."""

    if not stocks:
        console.print(f"  [dim]No stock data available for {subindustry_name}[/]")
        return

    table = Table(
        box=box.SIMPLE,
        show_header=True,
        header_style='bold white',
        pad_edge=False,
    )

    table.add_column('Ticker',  justify='left',   style='bold cyan', width=8)
    table.add_column('Company', justify='left',                      min_width=22)
    table.add_column('Price',   justify='right',                     width=8)
    table.add_column('Today',   justify='right',                     width=8)
    table.add_column('Volume',  justify='right',  style='dim',       width=8)

    for s in stocks[:top_n]:
        price = f"${s['price']:.2f}" if s.get('price') else '—'
        table.add_row(
            s['ticker'],
            s.get('company', '')[:30],
            price,
            _fmt_pct(s.get('change')),
            s.get('volume') or '—',
        )

    console.print(
        Panel(
            table,
            title=f'[bold]{subindustry_name}[/] — Top Stocks',
            border_style='green',
            padding=(0, 1),
        )
    )

    if etf_technicals:
        console.print(_etf_confirmation_line(etf_technicals))


# ── News section ──────────────────────────────────────────────────────────────

def render_news_section(subindustry_name: str, news_items: list[dict]):
    """Print the last-24h news block for a sub-industry."""
    if not news_items:
        return

    lines = []
    for item in news_items[:6]:
        ts     = item['published_at']
        ago    = _time_ago(ts)
        ticker = item.get('ticker', '')
        title  = item.get('title', '')

        lines.append(
            f"[dim]{ago:>10}[/]  [bold cyan]{ticker:<5}[/]  {title}"
        )

    body = '\n'.join(lines)
    console.print(
        Panel(
            body,
            title=f'[bold]{subindustry_name}[/] — News (last 24h)',
            border_style='blue',
            padding=(0, 1),
        )
    )


def _time_ago(dt: datetime) -> str:
    now   = datetime.now(timezone.utc)
    delta = now - dt
    secs  = int(delta.total_seconds())
    if secs < 60:
        return f"{secs}s ago"
    elif secs < 3600:
        return f"{secs // 60}m ago"
    else:
        return f"{secs // 3600}h ago"


# ── Summary footer ────────────────────────────────────────────────────────────

def render_summary(ranked: list[dict], top_n: int = 5):
    """Print a quick-read summary of the top sectors to act on."""
    console.rule('[dim]Quick Summary[/]', style='dim')
    console.print()

    for i, s in enumerate(ranked[:top_n], 1):
        score_text = Text(f"{s['score']:.0f}", style=_score_colour(s['score']))
        pct_1w     = _fmt_pct(s.get('perf_1w'))
        console.print(
            f"  [bold]{i}.[/] [cyan]{s['name']:<28}[/]  "
            f"Score [bold]{s['score']:.0f}[/]   "
            f"1W {'+' if (s.get('perf_1w') or 0) > 0 else ''}"
            f"{s.get('perf_1w', 0) or 0:.1f}%   "
            f"Today {'+' if (s.get('change') or 0) > 0 else ''}"
            f"{s.get('change', 0) or 0:.1f}%"
        )

    console.print()
    console.rule(style='dim')
    console.print(
        f"\n[dim]Run [white]python marketscan.py stocks --sector "
        f"\"<name>\"[/white] to drill into any sector.[/]\n"
    )
