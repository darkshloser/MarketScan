"""
News fetcher — always fresh, never cached.

Primary source : Yahoo Finance RSS (one request per ticker, exact timestamps)
Fallback source: stockanalysis.com news page (relative timestamps)

Only headlines from the last NEWS_LOOKBACK_HOURS are returned.
"""

import time
import random
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from dateutil import parser as dateutil_parser
from bs4 import BeautifulSoup
from config import (
    REQUEST_HEADERS, REQUEST_TIMEOUT,
    NEWS_LOOKBACK_HOURS, NEWS_MAX_STOCKS_PER_SECT,
    REQUEST_DELAY_MIN, REQUEST_DELAY_MAX,
)

YAHOO_RSS_URL  = "https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"
SA_NEWS_URL    = "https://stockanalysis.com/stocks/{ticker}/news/"


def _sleep():
    time.sleep(random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX))


def _cutoff() -> datetime:
    """Datetime threshold — anything older than this is discarded."""
    return datetime.now(timezone.utc) - timedelta(hours=NEWS_LOOKBACK_HOURS)


# ── Yahoo Finance RSS (primary) ───────────────────────────────────────────────

def _fetch_yahoo_rss(ticker: str) -> list[dict]:
    """
    Fetch Yahoo Finance RSS for a ticker.
    Returns list of { title, url, published_at, source } within the last 24h.
    """
    url = YAHOO_RSS_URL.format(ticker=ticker)
    try:
        _sleep()
        r = requests.get(url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
    except requests.RequestException:
        return []

    cutoff = _cutoff()
    results = []

    try:
        root = ET.fromstring(r.text)
        ns   = {'media': 'http://search.yahoo.com/mrss/'}

        for item in root.iter('item'):
            title    = item.findtext('title', '').strip()
            link     = item.findtext('link', '').strip()
            pub_date = item.findtext('pubDate', '').strip()

            if not title or not pub_date:
                continue

            try:
                published_at = dateutil_parser.parse(pub_date)
                # Normalise to UTC-aware
                if published_at.tzinfo is None:
                    published_at = published_at.replace(tzinfo=timezone.utc)
            except Exception:
                continue

            if published_at < cutoff:
                continue

            results.append({
                'title':        title,
                'url':          link,
                'published_at': published_at,
                'source':       'yahoo',
                'ticker':       ticker,
            })

    except ET.ParseError:
        return []

    return results


# ── stockanalysis.com fallback ────────────────────────────────────────────────

def _fetch_sa_news(ticker: str) -> list[dict]:
    """
    Fallback: scrape stockanalysis.com news page.
    Handles relative timestamps like '2 hours ago', '14 minutes ago'.
    """
    url = SA_NEWS_URL.format(ticker=ticker.lower())
    try:
        _sleep()
        r = requests.get(url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
    except requests.RequestException:
        return []

    cutoff  = _cutoff()
    soup    = BeautifulSoup(r.text, 'lxml')
    results = []

    # SA news items are in <li> tags or <div> tags with a time element
    for item in soup.find_all(['li', 'article'], limit=30):
        title_tag = item.find(['h3', 'h4', 'a', 'span'], class_=lambda c: c and 'title' in c.lower()) \
                    or item.find('a')
        time_tag  = item.find('time') or item.find(string=lambda t: t and 'ago' in t)

        if not title_tag:
            continue

        title = title_tag.get_text(strip=True)
        if not title or len(title) < 10:
            continue

        # Parse the timestamp
        published_at = None
        if hasattr(time_tag, 'get'):
            dt_attr = time_tag.get('datetime', '')
            if dt_attr:
                try:
                    published_at = dateutil_parser.parse(dt_attr)
                    if published_at.tzinfo is None:
                        published_at = published_at.replace(tzinfo=timezone.utc)
                except Exception:
                    pass

        if published_at is None and time_tag:
            raw = time_tag.get_text(strip=True) if hasattr(time_tag, 'get_text') else str(time_tag)
            published_at = _parse_relative_time(raw)

        if published_at is None:
            continue

        if published_at < cutoff:
            continue

        link_tag = item.find('a', href=True)
        link     = link_tag['href'] if link_tag else ''

        results.append({
            'title':        title,
            'url':          link,
            'published_at': published_at,
            'source':       'stockanalysis',
            'ticker':       ticker,
        })

    return results


def _parse_relative_time(text: str) -> datetime | None:
    """
    Convert '2 hours ago', '35 minutes ago', '1 day ago' etc. to datetime.
    Adds a small buffer (28h) to catch items right on the 24h boundary.
    """
    now  = datetime.now(timezone.utc)
    text = text.lower().strip()

    try:
        parts = text.split()
        if len(parts) < 2:
            return None
        n = int(parts[0])
        unit = parts[1]

        if 'minute' in unit:
            return now - timedelta(minutes=n)
        elif 'hour' in unit:
            return now - timedelta(hours=n)
        elif 'day' in unit:
            return now - timedelta(days=n)
        elif 'week' in unit:
            return now - timedelta(weeks=n)
    except (ValueError, IndexError):
        pass

    return None


# ── Public API ────────────────────────────────────────────────────────────────

def get_news_24h(ticker: str) -> list[dict]:
    """
    Fetch last-24h news for a single ticker.
    Tries Yahoo RSS first; falls back to stockanalysis.com if empty.
    Never uses cache — always fresh.
    """
    headlines = _fetch_yahoo_rss(ticker)
    if not headlines:
        headlines = _fetch_sa_news(ticker)
    return headlines


def get_news_for_subindustry(
    tickers: list[str],
    max_tickers: int = NEWS_MAX_STOCKS_PER_SECT,
) -> list[dict]:
    """
    Fetch 24h news for a sub-industry, limited to its top N stocks
    to avoid hammering the source.

    Returns merged + deduplicated list sorted newest-first.
    """
    selected   = tickers[:max_tickers]
    all_news   = []
    seen_titles = set()

    for ticker in selected:
        for item in get_news_24h(ticker):
            key = item['title'].lower()[:80]
            if key not in seen_titles:
                seen_titles.add(key)
                all_news.append(item)

    all_news.sort(key=lambda x: x['published_at'], reverse=True)
    return all_news
