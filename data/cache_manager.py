"""
Local JSON cache — avoids redundant network calls within the same day.
Sub-industry map refreshes weekly; everything else is per-day.
"""

import json
import time
from datetime import datetime
from pathlib import Path
from config import CACHE_DIR


def _cache_path(key: str) -> Path:
    safe_key = key.replace('/', '_').replace('\\', '_').replace(' ', '_')
    return CACHE_DIR / f"{safe_key}.json"


def save_cache(key: str, data) -> None:
    """Persist data to a JSON cache file with a timestamp."""
    payload = {
        'saved_at': time.time(),
        'data': data,
    }
    path = _cache_path(key)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2)


def load_cache(key: str, max_age_hours: float = 6):
    """
    Load cached data if it exists and is fresh enough.
    Returns the data dict, or None if missing / stale.
    """
    path = _cache_path(key)
    if not path.exists():
        return None

    try:
        with open(path, 'r', encoding='utf-8') as f:
            payload = json.load(f)

        age_hours = (time.time() - payload['saved_at']) / 3600
        if age_hours > max_age_hours:
            return None

        return payload['data']

    except (json.JSONDecodeError, KeyError):
        return None


def is_cache_fresh(key: str, max_age_hours: float = 6) -> bool:
    return load_cache(key, max_age_hours) is not None


def cache_age_hours(key: str) -> float | None:
    """Return how old the cache entry is in hours, or None if missing."""
    path = _cache_path(key)
    if not path.exists():
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            payload = json.load(f)
        return (time.time() - payload['saved_at']) / 3600
    except Exception:
        return None


def clear_cache(key: str) -> bool:
    """Delete a specific cache entry. Returns True if it existed."""
    path = _cache_path(key)
    if path.exists():
        path.unlink()
        return True
    return False


def clear_all_cache() -> int:
    """Delete all cache files. Returns count of deleted files."""
    count = 0
    for f in CACHE_DIR.glob('*.json'):
        f.unlink()
        count += 1
    return count
