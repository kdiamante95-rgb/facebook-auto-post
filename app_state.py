import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from cache_utils import CACHE_FILE, load_cache, save_cache
from sheets_api import get_posts

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None


_cache: List[Dict[str, Any]] = []
_cache_mtime: float | None = None


def _cache_file_path() -> Path:
    return Path(CACHE_FILE).resolve()


def _update_cache_mtime() -> None:
    global _cache_mtime
    cache_file = _cache_file_path()
    if cache_file.exists():
        _cache_mtime = cache_file.stat().st_mtime
    else:
        _cache_mtime = None


def initialize_cache() -> List[Dict[str, Any]]:
    global _cache
    cached = load_cache()
    if cached:
        _cache = cached
        _update_cache_mtime()
        return _cache

    posts = get_posts()
    save_cache(posts)
    _cache = posts
    _update_cache_mtime()
    return _cache


def get_cache() -> List[Dict[str, Any]]:
    return _cache


def sync_cache_from_disk() -> List[Dict[str, Any]]:
    global _cache
    cache_file = _cache_file_path()
    if not cache_file.exists():
        return _cache

    current_mtime = cache_file.stat().st_mtime
    if _cache_mtime is not None and current_mtime <= _cache_mtime:
        return _cache

    _cache = load_cache()
    _update_cache_mtime()
    return _cache


def replace_cache(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    global _cache
    _cache = posts
    save_cache(_cache)
    _update_cache_mtime()
    return _cache


def save_current_cache() -> None:
    save_cache(_cache)
    _update_cache_mtime()


def find_post(post_id: int) -> Dict[str, Any] | None:
    return next((item for item in _cache if item.get("ID") == post_id), None)


def state_path() -> Path:
    return Path(__file__).resolve().parent / "scheduler_state.json"


def read_scheduler_state() -> dict:
    try:
        return json.loads(state_path().read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def now_tz() -> datetime:
    if ZoneInfo is not None:
        return datetime.now(ZoneInfo("Europe/Rome"))
    return datetime.now()