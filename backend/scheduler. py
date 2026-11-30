import os
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from db import SessionLocal
from sync_service import sync_all_accounts

log = logging.getLogger("scheduler")
INTERVAL = int(os.getenv("SYNC_INTERVAL_MINUTES", "5"))

def _tick():
    with SessionLocal() as db:
        try:
            sync_all_accounts(db)
        except Exception:
            log.exception("scheduler tick crashed")

def start_scheduler() -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone="UTC")
    sched.add_job(_tick, "interval", minutes=INTERVAL, id="mt5-sync-all")
    sched.start()
    return sched
