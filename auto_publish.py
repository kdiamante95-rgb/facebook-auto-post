#!/usr/bin/env python3
import json
import logging
import os
import random
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from cache_utils import load_cache, save_cache
from fb_api import publish_photo_or_text
from post_utils import shuffle_hashtags_text

try:
    from sheets_api import get_posts, reset_shared_posts, update_post_status as _update_post_status
except Exception:
    from sheets_api import get_posts

    def _update_post_status(*args, **kwargs):
        print("update_post_status non disponibile; skip")

    def reset_shared_posts() -> int:
        return 0

try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None


SCRIPT_DIR = Path(__file__).resolve().parent
STATE_FILE = SCRIPT_DIR / "scheduler_state.json"
LOG_FILE = SCRIPT_DIR / "auto_publish.log"

os.chdir(SCRIPT_DIR)
load_dotenv(SCRIPT_DIR / ".env")

logger = logging.getLogger("auto_publish")
logger.setLevel(logging.INFO)
logger.handlers.clear()
formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")

file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

stream_handler = logging.StreamHandler()
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)


def _is_quiet_message(message: str) -> bool:
    quiet_prefixes = (
        "Gia pubblicato oggi",
        "Non ancora ora:",
        "Cache gia aggiornata oggi",
        "Non e finestra di aggiornamento cache",
        "Auto publish disattivato",
        "ORA_PUBBLICAZIONE non impostata",
        "Nessun post ATTIVO",
    )
    return message.startswith(quiet_prefixes)


def _now_tz() -> datetime:
    if ZoneInfo is not None:
        return datetime.now(ZoneInfo("Europe/Rome"))
    return datetime.now()


def _read_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _write_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _reset_cycle_if_needed(cache: list[dict]) -> tuple[list[dict], int]:
    auto_reset = (os.getenv("AUTO_RESET_PUBLISHED") or "1").strip() == "1"
    if not auto_reset:
        return cache, 0

    active_posts = [post for post in cache if post.get("Stato") == "ATTIVO"]
    if active_posts:
        return cache, 0

    shared_posts = [post for post in cache if post.get("Stato") == "CONDIVISO"]
    if not shared_posts:
        return cache, 0

    reset_count = reset_shared_posts()
    if reset_count <= 0:
        return cache, 0

    refreshed_cache = load_cache()
    if not refreshed_cache:
        refreshed_cache = get_posts()

    for post in refreshed_cache:
        if post.get("Stato") == "CONDIVISO":
            post["Stato"] = "ATTIVO"
    save_cache(refreshed_cache)
    logger.info("Ciclo post resettato automaticamente: %s post riattivati", reset_count)
    return refreshed_cache, reset_count


def refresh_cache_if_due() -> tuple[bool, str]:
    now = _now_tz()
    today = now.date().isoformat()
    state = _read_state()
    last_refresh = state.get("last_cache_refresh_date")

    if last_refresh == today:
        return False, "Cache gia aggiornata oggi"
    if not (now.hour == 0 and now.minute <= 5):
        return False, "Non e finestra di aggiornamento cache"

    posts = get_posts()
    save_cache(posts)
    state["last_cache_refresh_date"] = today
    _write_state(state)
    return True, f"Cache aggiornata: {len(posts)} post"


def publish_next() -> tuple[bool, str]:
    auto_flag = (os.getenv("AUTO_PUBLISH_ENABLED") or "0").strip()
    publish_time = (os.getenv("ORA_PUBBLICAZIONE") or "").strip()
    if auto_flag != "1":
        return False, "Auto publish disattivato"
    if not publish_time:
        return False, "ORA_PUBBLICAZIONE non impostata"

    now = _now_tz()
    try:
        hour, minute = map(int, publish_time.split(":"))
        target_today = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    except Exception:
        return False, "ORA_PUBBLICAZIONE non valida"

    if now < target_today:
        eta = int((target_today - now).total_seconds())
        return False, f"Non ancora ora: tra {eta // 60}m {eta % 60}s"

    state = _read_state()
    today = now.date().isoformat()
    if state.get("last_published_date") == today:
        return False, "Gia pubblicato oggi"

    cache = load_cache()
    cache, reset_count = _reset_cycle_if_needed(cache)
    ready_posts = [post for post in cache if post.get("Stato") == "ATTIVO"]
    if not ready_posts:
        if reset_count > 0:
            return False, f"Reset automatico eseguito ({reset_count} post), nessun post ancora pubblicato in questo giro"
        return False, "Nessun post ATTIVO"

    random.shuffle(ready_posts)
    post = ready_posts[0]
    post_id = int(post.get("ID"))
    text = shuffle_hashtags_text(post.get("Testo del Post", ""))
    image = post.get("Link Immagine") or None

    publish_photo_or_text(text, image)
    try:
        _update_post_status(post_id, "CONDIVISO")
    except Exception as exc:
        logger.warning("update_post_status fallito: %s", exc)

    post["Stato"] = "CONDIVISO"
    post["Testo del Post"] = text
    save_cache(cache)
    state["last_published_date"] = today
    _write_state(state)
    return True, f"Post {post_id} pubblicato"


def run_cycle() -> tuple[bool, str]:
    refreshed, refresh_message = refresh_cache_if_due()
    if refreshed:
        logger.info(refresh_message)
    else:
        logger.debug(refresh_message)

    ok, message = publish_next()
    if ok:
        logger.info(message)
    elif _is_quiet_message(message):
        logger.debug(message)
    else:
        logger.info("Nessuna pubblicazione: %s", message)
    return ok, message


if __name__ == "__main__":
    success, result = run_cycle()
    raise SystemExit(0 if success else 1)