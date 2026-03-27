import logging
import os
import threading
import time


logger = logging.getLogger(__name__)
_scheduler_thread: threading.Thread | None = None
_scheduler_lock = threading.Lock()


def scheduler_enabled() -> bool:
    return (os.getenv("INAPP_SCHEDULER") or "1").strip() == "1"


def scheduler_interval_seconds() -> int:
    try:
        return max(15, int((os.getenv("INAPP_SCHEDULER_INTERVAL") or "60").strip()))
    except Exception:
        return 60


def scheduler_running() -> bool:
    return _scheduler_thread is not None and _scheduler_thread.is_alive()


def _scheduler_loop() -> None:
    logger.info("Scheduler in-app avviato")
    while True:
        try:
            from auto_publish import run_cycle

            ok, message = run_cycle()
            if ok:
                logger.info("Scheduler in-app: %s", message)
            else:
                logger.debug("Scheduler in-app: %s", message)
        except Exception as exc:
            logger.exception("Scheduler in-app errore: %s", exc)
        time.sleep(scheduler_interval_seconds())


def maybe_start_scheduler() -> None:
    global _scheduler_thread
    if not scheduler_enabled():
        logger.info("Scheduler in-app disabilitato da configurazione")
        return

    with _scheduler_lock:
        if scheduler_running():
            return
        _scheduler_thread = threading.Thread(target=_scheduler_loop, name="in-app-scheduler", daemon=True)
        _scheduler_thread.start()