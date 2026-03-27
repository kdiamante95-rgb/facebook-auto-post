import json
import logging
import os
from typing import Any, Dict, List


CACHE_FILE = "cache.json"

log_file = os.getenv("LOG_FILE", "app.log")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler(log_file), logging.StreamHandler()],
)
logger = logging.getLogger(__name__)


def load_cache() -> List[Dict[str, Any]]:
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, "r", encoding="utf-8") as handle:
                data = json.load(handle)
                logger.info("Cache caricata: %s elementi", len(data))
                return data
        logger.warning("Cache non trovata, ritorno lista vuota")
        return []
    except (json.JSONDecodeError, IOError) as exc:
        logger.error("Errore caricamento cache: %s", exc)
        return []


def save_cache(data: List[Dict[str, Any]]) -> None:
    tmp_file = CACHE_FILE + ".tmp"
    try:
        with open(tmp_file, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(tmp_file, CACHE_FILE)
        logger.info("Cache salvata: %s elementi", len(data))
    except (IOError, OSError) as exc:
        logger.error("Errore salvataggio cache: %s", exc)
        if os.path.exists(tmp_file):
            os.remove(tmp_file)