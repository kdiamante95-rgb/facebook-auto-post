import logging
import os
import random
from datetime import timedelta

from flask import Blueprint, jsonify, redirect, render_template, request

from app_scheduler import scheduler_enabled, scheduler_interval_seconds, scheduler_running
from app_state import (
    find_post,
    get_cache,
    now_tz,
    read_scheduler_state,
    replace_cache,
    save_current_cache,
    sync_cache_from_disk,
)
from auth import auth_configured, auth_required, requires_auth
from config_utils import write_env_value
from fb_api import publish_photo_or_text
from post_utils import shuffle_hashtags_text

try:
    from sheets_api import add_post, get_posts, reset_shared_posts, update_post_status as _update_post_status
except Exception:
    from sheets_api import add_post, get_posts

    def _update_post_status(*args, **kwargs):
        print("update_post_status non disponibile; skip")

    def reset_shared_posts() -> int:
        return 0


logger = logging.getLogger(__name__)
dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.before_request
def refresh_cache_view() -> None:
    sync_cache_from_disk()


def get_publish_settings() -> tuple[bool, str]:
    auto = (os.getenv("AUTO_PUBLISH_ENABLED") or "0").strip() == "1"
    publish_time = (os.getenv("ORA_PUBBLICAZIONE") or "").strip()
    return auto, publish_time


def _refresh_and_reconcile_cache() -> tuple[list[dict], dict]:
    posts = get_posts()
    active_posts = [post for post in posts if str(post.get("Stato", "")).strip().upper() == "ATTIVO"]
    shared_posts = [post for post in posts if str(post.get("Stato", "")).strip().upper() == "CONDIVISO"]

    summary = {
        "active_count": len(active_posts),
        "shared_count": len(shared_posts),
        "reset_count": 0,
    }

    auto_reset = (os.getenv("AUTO_RESET_PUBLISHED") or "1").strip() == "1"
    if auto_reset and not active_posts and shared_posts:
        reset_count = reset_shared_posts()
        if reset_count > 0:
            posts = get_posts()
            summary["reset_count"] = reset_count
            summary["active_count"] = len([post for post in posts if str(post.get("Stato", "")).strip().upper() == "ATTIVO"])
            summary["shared_count"] = len([post for post in posts if str(post.get("Stato", "")).strip().upper() == "CONDIVISO"])
            logger.info(
                "Refresh cache: reset automatico eseguito, attivi=%s condivisi=%s",
                summary["active_count"],
                summary["shared_count"],
            )
        else:
            logger.warning("Refresh cache: reset automatico richiesto ma nessun post e stato aggiornato")
    else:
        logger.info(
            "Refresh cache: attivi=%s condivisi=%s",
            summary["active_count"],
            summary["shared_count"],
        )

    replace_cache(posts)
    return posts, summary


@dashboard_bp.route("/health")
def health():
    return jsonify(
        {
            "ok": True,
            "auth_required": auth_required(),
            "auth_configured": auth_configured(),
            "cache_items": len(get_cache()),
        }
    )


@dashboard_bp.route("/")
@requires_auth
def dashboard():
    auto_enabled, publish_time = get_publish_settings()
    return render_template("index.html", posts=get_cache(), auto_enabled=auto_enabled, publish_time=publish_time)


@dashboard_bp.route("/refresh")
@requires_auth
def refresh():
    _refresh_and_reconcile_cache()
    return redirect("/")


@dashboard_bp.route("/get-post/<int:post_id>")
@requires_auth
def get_post(post_id: int):
    post = find_post(post_id)
    if not post:
        return jsonify({"error": "Post non trovato"}), 404
    return jsonify(post)


@dashboard_bp.route("/publish/<int:post_id>", methods=["POST"])
@requires_auth
def publish_post(post_id: int):
    post = find_post(post_id)
    if not post:
        return jsonify({"error": "Post non trovato"}), 404

    text = shuffle_hashtags_text(post.get("Testo del Post", ""))
    image = post.get("Link Immagine") or None
    response = publish_photo_or_text(text, image)

    try:
        _update_post_status(post_id, "CONDIVISO")
    except Exception as exc:
        logger.warning("update_post_status fallito: %s", exc)

    post["Stato"] = "CONDIVISO"
    post["Testo del Post"] = text
    save_current_cache()
    return jsonify(response)


@dashboard_bp.route("/add", methods=["POST"])
@requires_auth
def add_new_post():
    text = (request.form.get("text") or "").strip()
    image = (request.form.get("image") or "").strip()
    if not text:
        return redirect("/")

    new_id = add_post(text, image)
    get_cache().append({"ID": new_id, "Testo del Post": text, "Link Immagine": image, "Stato": "ATTIVO"})
    save_current_cache()
    return redirect("/")


@dashboard_bp.route("/shuffle-hashtags/<int:post_id>", methods=["POST"])
@requires_auth
def shuffle_hashtags(post_id: int):
    post = find_post(post_id)
    if not post:
        return jsonify({"error": "Post non trovato"}), 404

    new_text = shuffle_hashtags_text(post.get("Testo del Post", ""))
    post["Testo del Post"] = new_text
    save_current_cache()
    return jsonify({"ok": True, "text": new_text})


@dashboard_bp.route("/shuffle-posts", methods=["POST"])
@requires_auth
def shuffle_posts():
    active_posts = [post for post in get_cache() if post.get("Stato") == "ATTIVO"]
    if not active_posts:
        return jsonify({"error": "Nessun post attivo da mischiare"}), 400

    random.shuffle(active_posts)
    other_posts = [post for post in get_cache() if post.get("Stato") != "ATTIVO"]
    cache = get_cache()
    cache.clear()
    cache.extend(active_posts + other_posts)
    save_current_cache()
    return jsonify({"ok": True, "attivi_mischiati": len(active_posts)})


@dashboard_bp.route("/update-order", methods=["POST"])
@requires_auth
def update_order():
    order = (request.json or {}).get("order", []) if request.is_json else []
    if not isinstance(order, list):
        return jsonify({"error": "Formato 'order' non valido"}), 400

    try:
        id_to_pos = {int(item): pos for pos, item in enumerate(order)}
    except Exception:
        return jsonify({"error": "Lista ID non valida"}), 400

    cache = get_cache()
    present = [post for post in cache if int(post.get("ID", -1)) in id_to_pos]
    absent = [post for post in cache if int(post.get("ID", -1)) not in id_to_pos]
    present.sort(key=lambda post: id_to_pos[int(post["ID"])])

    cache.clear()
    cache.extend(present + absent)
    save_current_cache()
    return jsonify({"ok": True})


@dashboard_bp.route("/set-orario", methods=["POST"])
@requires_auth
def set_orario():
    try:
        data_json = request.get_json(silent=True) or {}
    except Exception:
        data_json = {}

    def _get(name: str) -> str:
        form_value = request.form.get(name) if request.form else None
        return (form_value or data_json.get(name) or "").strip()

    auto_raw = _get("auto")
    ora_str = _get("ora")
    auto_flag = "1" if auto_raw.lower() in {"1", "true", "on", "yes"} else "0"

    if auto_flag == "1":
        try:
            hour, minute = map(int, ora_str.split(":"))
        except Exception:
            return jsonify({"error": "Ora non valida. Usa HH:MM"}), 400
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            return jsonify({"error": "Ora fuori intervallo"}), 400
    else:
        ora_str = ""

    write_env_value("INAPP_SCHEDULER", "1" if auto_flag == "1" else (os.getenv("INAPP_SCHEDULER") or "1"))
    write_env_value("AUTO_PUBLISH_ENABLED", auto_flag)
    write_env_value("ORA_PUBBLICAZIONE", ora_str)
    logger.info("Impostazioni pubblicazione aggiornate: auto=%s ora=%s", auto_flag, ora_str)
    return jsonify({"ok": True, "auto": auto_flag == "1", "ora": ora_str})


@dashboard_bp.route("/auto-publish-run", methods=["POST"])
@requires_auth
def auto_publish_run():
    from auto_publish import run_cycle

    ok, msg = run_cycle()
    return jsonify({"ok": ok, "msg": msg})


@dashboard_bp.route("/auto-publish-status")
@requires_auth
def auto_publish_status():
    auto_enabled = (os.getenv("AUTO_PUBLISH_ENABLED") or "0") == "1"
    publish_time = (os.getenv("ORA_PUBBLICAZIONE") or "").strip()
    now = now_tz()
    should_run = None
    next_run_at = None
    eta_seconds = None

    if publish_time:
        try:
            hour, minute = map(int, publish_time.split(":"))
            target_today = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            should_run = now >= target_today
            next_run_at = target_today + timedelta(days=1) if should_run else target_today
            eta_seconds = int((next_run_at - now).total_seconds())
        except Exception:
            should_run = None

    state = read_scheduler_state()
    active_posts = len([post for post in get_cache() if post.get("Stato") == "ATTIVO"])
    return jsonify(
        {
            "auto": auto_enabled,
            "ora": publish_time,
            "scheduler_mode": "in-app",
            "inapp_scheduler": scheduler_enabled(),
            "scheduler_running": scheduler_running(),
            "scheduler_interval_seconds": scheduler_interval_seconds(),
            "auto_reset_published": (os.getenv("AUTO_RESET_PUBLISHED") or "1") == "1",
            "server_time": now.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "should_run": should_run,
            "attivi": active_posts,
            "next_run_at": next_run_at.strftime("%Y-%m-%d %H:%M:%S %Z") if next_run_at else None,
            "eta_seconds": eta_seconds,
            "last_published_date": state.get("last_published_date"),
            "last_cache_refresh_date": state.get("last_cache_refresh_date"),
        }
    )


@dashboard_bp.route("/reset-cycle", methods=["POST"])
@requires_auth
def reset_cycle():
    cache = get_cache()
    shared_posts = [post for post in cache if post.get("Stato") == "CONDIVISO"]
    if not shared_posts:
        return jsonify({"ok": True, "reset_count": 0, "msg": "Nessun post CONDIVISO da resettare"})

    reset_count = reset_shared_posts()
    if reset_count <= 0:
        return jsonify({"ok": False, "reset_count": 0, "msg": "Reset su Google Sheets non riuscito"}), 500

    for post in cache:
        if post.get("Stato") == "CONDIVISO":
            post["Stato"] = "ATTIVO"
    save_current_cache()
    return jsonify({"ok": True, "reset_count": reset_count, "msg": f"Reset completato: {reset_count} post ATTIVO"})