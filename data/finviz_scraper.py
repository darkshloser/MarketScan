"""
Finviz scraper — two responsibilities:
  1. get_subindustry_data()  → scrape groups page, return all sub-industries
                                with Finviz-computed performance metrics
  2. get_stocks_for_subindustry() → scrape screener for stocks within a sector
"""

import re
import time
import random
import requests
from bs4 import BeautifulSoup
from config import (
    REQUEST_HEADERS, REQUEST_DELAY_MIN, REQUEST_DELAY_MAX,
    REQUEST_TIMEOUT, MIN_STOCKS_IN_SECTOR
)

FINVIZ_GROUPS_URL  = "https://finviz.com/groups.ashx?g=subindustry&o=-perf1w"
FINVIZ_BASE        = "https://finviz.com"


# ── Helpers ──────────────────────────────────────────────────────────────────

def _sleep():
    """Human-like delay between requests."""
    time.sleep(random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX))


def _get(url: str) -> str:
    """Fetch URL with headers and timeout. Raises on HTTP errors."""
    _sleep()
    r = requests.get(url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT)
    r.raise_for_status()
    return r.text


def _parse_pct(s: str):
    """'12.34%' or '-5.67%' → float, or None if unparseable."""
    if not s or s.strip() in ('-', '', 'N/A'):
        return None
    try:
        return float(s.replace('%', '').replace(',', '').strip())
    except ValueError:
        return None


def _parse_float(s: str):
    """Generic float parser for volume, rel-vol etc."""
    if not s or s.strip() in ('-', '', 'N/A'):
        return None
    try:
        return float(s.replace(',', '').strip())
    except ValueError:
        return None


# ── Sub-industry list ─────────────────────────────────────────────────────────

def get_subindustry_data() -> list[dict]:
    """
    Scrape Finviz's groups/subindustry page.

    Finviz already computes 1W / 1M / 3M / 6M / 1Y performance for every
    sub-industry basket — we use those figures directly, no need to re-fetch
    individual stock histories.

    Returns a list of dicts:
      {
        name, screener_url, stock_count,
        perf_1w, perf_1m, perf_3m, perf_6m, perf_1y,
        rel_volume, change
      }
    """
    html  = _get(FINVIZ_GROUPS_URL)
    soup  = BeautifulSoup(html, 'lxml')
    table = _find_groups_table(soup)

    if table is None:
        raise RuntimeError(
            "Could not locate the sub-industry table on Finviz. "
            "The site layout may have changed."
        )

    rows = table.find_all('tr')
    if not rows:
        return []

    # ── Identify column positions from the header row ──────────────────────
    header_cells = rows[0].find_all(['td', 'th'])
    headers      = [c.get_text(strip=True) for c in header_cells]

    def col(name: str, fallback=None):
        try:
            return headers.index(name)
        except ValueError:
            return fallback

    idx = {
        'name':     col('Name',       1),
        'stocks':   col('Stocks',     2),
        'perf_1w':  col('Perf Week',  None),
        'perf_1m':  col('Perf Month', None),
        'perf_3m':  col('Perf Quart', None),
        'perf_6m':  col('Perf Half',  None),
        'perf_1y':  col('Perf Year',  None),
        'rel_vol':  col('Rel Volume', None),
        'change':   col('Change',     None),
    }

    results = []

    for row in rows[1:]:
        cells = row.find_all('td')
        if len(cells) < 4:
            continue

        # Name + screener link
        name_cell = cells[idx['name']] if idx['name'] < len(cells) else cells[1]
        link      = name_cell.find('a')
        if not link:
            continue

        name         = link.get_text(strip=True)
        raw_href     = link.get('href', '')
        screener_url = (
            FINVIZ_BASE + '/' + raw_href
            if not raw_href.startswith('http')
            else raw_href
        )

        # Stock count
        stock_count = 0
        sc_idx = idx['stocks']
        if sc_idx is not None and sc_idx < len(cells):
            stock_count = int(_parse_float(cells[sc_idx].get_text()) or 0)
        if stock_count < MIN_STOCKS_IN_SECTOR:
            continue

        # Performance helper
        def safe_pct(key):
            i = idx.get(key)
            if i is None or i >= len(cells):
                return None
            return _parse_pct(cells[i].get_text(strip=True))

        def safe_float(key):
            i = idx.get(key)
            if i is None or i >= len(cells):
                return None
            return _parse_float(cells[i].get_text(strip=True))

        results.append({
            'name':         name,
            'screener_url': screener_url,
            'stock_count':  stock_count,
            'perf_1w':      safe_pct('perf_1w'),
            'perf_1m':      safe_pct('perf_1m'),
            'perf_3m':      safe_pct('perf_3m'),
            'perf_6m':      safe_pct('perf_6m'),
            'perf_1y':      safe_pct('perf_1y'),
            'rel_volume':   safe_float('rel_vol'),
            'change':       safe_pct('change'),
        })

    return results


def _find_groups_table(soup: BeautifulSoup):
    """
    Robustly find the sub-industry data table.
    Strategy: look for a table that contains links to the screener (subindustry filter).
    """
    for table in soup.find_all('table'):
        links = table.find_all(
            'a',
            href=lambda h: h and 'screener.ashx' in h and 'ind_' in h
        )
        if links:
            return table
    return None


# ── Stocks within a sub-industry ─────────────────────────────────────────────

def get_stocks_for_subindustry(screener_url: str, max_stocks: int = 25) -> list[dict]:
    """
    Given a Finviz screener URL (already filtered to a sub-industry),
    return the top stocks sorted by today's % change (descending).

    Returns list of dicts: { ticker, company, price, change, volume, market_cap }
    """
    # Append sort-by-change if not already there
    url = screener_url
    if 'o=' not in url:
        url += ('&' if '?' in url else '?') + 'o=-change'
    if 'v=' not in url:
        url += '&v=111'

    html  = _get(url)
    soup  = BeautifulSoup(html, 'lxml')
    table = _find_screener_table(soup)

    if table is None:
        return []

    stocks = []
    for row in table.find_all('tr'):
        cells = row.find_all('td')
        if len(cells) < 9:
            continue

        # Find the ticker cell — it has a "screener-link-primary" class or
        # a link to quote.ashx
        ticker = None
        ticker_idx = None
        for i, cell in enumerate(cells):
            a = cell.find('a', href=lambda h: h and 'quote.ashx?t=' in str(h))
            if a:
                ticker     = a.get_text(strip=True)
                ticker_idx = i
                break

        if not ticker or not ticker_idx:
            continue

        cell_texts = [c.get_text(strip=True) for c in cells]

        entry = {
            'ticker':     ticker,
            'company':    cell_texts[ticker_idx + 1] if ticker_idx + 1 < len(cell_texts) else '',
            'price':      None,
            'change':     None,
            'volume':     None,
            'market_cap': '',
        }

        # Scan remaining cells for price (plain decimal) and change (ends in %)
        for text in cell_texts[ticker_idx:]:
            text = text.strip()
            if not text or text == ticker:
                continue

            if text.endswith('%'):
                val = _parse_pct(text)
                if val is not None and -99 < val < 200:
                    entry['change'] = val

            elif re.match(r'^\d{1,5}(\.\d{1,4})?$', text):
                val = _parse_float(text)
                if val and 0.01 <= val <= 100_000:
                    if entry['price'] is None:
                        entry['price'] = val

            elif re.match(r'^\d[\d,.]+[KMB]?$', text) and len(text) > 4:
                entry['volume'] = text   # store as string, e.g. "5.23M"

        stocks.append(entry)
        if len(stocks) >= max_stocks:
            break

    return stocks


def _find_screener_table(soup: BeautifulSoup):
    """Find the results table on the screener page."""
    # Strategy: find the table that contains ticker quote links
    for table in soup.find_all('table'):
        if table.find('a', href=lambda h: h and 'quote.ashx?t=' in str(h)):
            return table
    return None
