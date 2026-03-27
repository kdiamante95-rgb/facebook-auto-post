import logging
import os
import time
from typing import Any, Dict

import requests
from dotenv import load_dotenv


load_dotenv()
logger = logging.getLogger(__name__)


def get_page_id() -> str:
    page_id = (os.getenv("FB_PAGE_ID") or "").strip()
    if not page_id:
        raise RuntimeError("FB_PAGE_ID non configurato.")
    return page_id


def get_page_access_token() -> str:
    token = (os.getenv("FB_PAGE_ACCESS_TOKEN") or os.getenv("FB_PAGE_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("FB_PAGE_ACCESS_TOKEN non configurato.")
    return token


def publish_photo_or_text(message: str, image_url: str | None = None, retries: int = 3) -> Dict[str, Any]:
    page_id = get_page_id()
    access_token = get_page_access_token()

    if image_url:
        url = f"https://graph.facebook.com/{page_id}/photos"
        payload = {"access_token": access_token, "caption": message, "url": image_url}
        logger.info("Pubblicazione foto Facebook avviata")
    else:
        url = f"https://graph.facebook.com/{page_id}/feed"
        payload = {"access_token": access_token, "message": message}
        logger.info("Pubblicazione testo Facebook avviata")

    for attempt in range(retries):
        try:
            response = requests.post(url, data=payload, timeout=60)
            if response.status_code >= 400:
                raise RuntimeError(f"Errore FB API: {response.status_code} - {response.text}")
            body = response.json()
            logger.info("Post pubblicato con successo: %s", body.get("id"))
            return body
        except Exception as exc:
            logger.warning("Tentativo %s fallito: %s", attempt + 1, exc)
            if attempt < retries - 1:
                time.sleep(5)
            else:
                raise