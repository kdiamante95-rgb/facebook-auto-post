import logging
import os
from typing import Any, Dict, List

import gspread
from dotenv import load_dotenv
from oauth2client.service_account import ServiceAccountCredentials


load_dotenv()
logger = logging.getLogger(__name__)


def _open_ws():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds_file = os.getenv("GOOGLE_CREDS_FILE")
    if not creds_file or not os.path.exists(creds_file):
        raise RuntimeError("GOOGLE_CREDS_FILE non trovato o non leggibile.")

    creds = ServiceAccountCredentials.from_json_keyfile_name(creds_file, scope)
    gc = gspread.authorize(creds)

    sheet_name = os.getenv("GOOGLE_SHEET_NAME")
    if not sheet_name:
        raise RuntimeError("GOOGLE_SHEET_NAME non configurato.")

    sh = gc.open(sheet_name)
    idx_env = os.getenv("GOOGLE_WORKSHEET_INDEX", "0")
    try:
        idx = int(idx_env)
    except ValueError:
        idx = 0
    if idx == 1:
        idx = 0

    ws = sh.get_worksheet(idx)
    if ws is None:
        raise RuntimeError(f"Nessun worksheet all'indice {idx}")
    return ws


def _safe_col(row: list[str], index: int) -> str:
    return row[index] if index < len(row) else ""


def get_posts() -> List[Dict[str, Any]]:
    ws = _open_ws()
    try:
        records = ws.get_all_records()
    except Exception as exc:
        logger.error("Errore get_all_records: %s", exc)
        rows = ws.get_all_values()
        if not rows:
            return []
        records = [
            {
                "ID": _safe_col(row, 0),
                "Testo del Post": _safe_col(row, 1),
                "Link Immagine": _safe_col(row, 2),
                "Stato": _safe_col(row, 3) or "ATTIVO",
            }
            for row in rows[1:]
        ]

    id_to_post: dict[int, Dict[str, Any]] = {}
    for post in records:
        try:
            post_id = int(str(post.get("ID", "")).strip())
        except ValueError:
            logger.warning("ID non numerico saltato: %s", post.get("ID"))
            continue

        if post_id in id_to_post:
            continue
        post["ID"] = post_id
        id_to_post[post_id] = post

    normalized = list(id_to_post.values())
    logger.info("Post caricati da Sheet: %s", len(normalized))
    return normalized


def add_post(text: str, image_url: str) -> int:
    if not text.strip():
        raise ValueError("Testo post non puo essere vuoto.")

    ws = _open_ws()
    existing_ids = [int(post["ID"]) for post in get_posts() if str(post.get("ID", "")).isdigit()]
    new_id = max(existing_ids) + 1 if existing_ids else 1
    ws.append_row([new_id, text, image_url, "ATTIVO"])
    logger.info("Post aggiunto: ID %s", new_id)
    return new_id


def update_post_status(post_id: int, status: str) -> None:
    if post_id <= 0:
        raise ValueError("ID post non valido.")

    ws = _open_ws()
    cell = ws.find(str(post_id))
    if not cell:
        logger.warning("ID %s non trovato su Sheet.", post_id)
        return

    ws.update_cell(cell.row, 4, status)
    logger.info("Status aggiornato per ID %s: %s", post_id, status)


def update_post_text(post_id: int, text: str) -> None:
    if post_id <= 0:
        raise ValueError("ID post non valido.")
    if not text.strip():
        raise ValueError("Testo post non puo essere vuoto.")

    ws = _open_ws()
    cell = ws.find(str(post_id))
    if not cell:
        logger.warning("ID %s non trovato su Sheet.", post_id)
        return

    ws.update_cell(cell.row, 2, text)
    logger.info("Testo aggiornato per ID %s", post_id)


def reset_shared_posts() -> int:
    ws = _open_ws()
    posts = get_posts()
    shared_posts = [post for post in posts if str(post.get("Stato", "")).strip().upper() == "CONDIVISO"]
    if not shared_posts:
        return 0

    updated = 0
    for post in shared_posts:
        cell = ws.find(str(post["ID"]))
        if not cell:
            logger.warning("ID %s non trovato durante reset.", post["ID"])
            continue
        ws.update_cell(cell.row, 4, "ATTIVO")
        updated += 1

    logger.info("Reset automatico completato: %s post riportati ad ATTIVO", updated)
    return updated