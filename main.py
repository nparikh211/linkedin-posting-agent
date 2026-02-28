"""
main.py — Entry point for the Exordiom LinkedIn Posting Agent.

Run modes:
  python main.py schedule   — Start the APScheduler daemon (cron-like)
  python main.py source     — Run sourcing pipeline now
  python main.py generate   — Run generation pipeline now
  python main.py notify     — Send digest email now
  python main.py all        — Run source → generate → notify in sequence
  python main.py setup      — Initialise the database

CLI review interface is available via the `agent` command (see setup.py / pyproject.toml).
"""

import logging
import sys
import time
from datetime import datetime

from config import settings
from database.models import init_db

# ── Logging setup ─────────────────────────────────────────────────────────────

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("logs/agent.log", mode="a"),
    ],
)
logger = logging.getLogger("main")

# ── Pipeline runners ──────────────────────────────────────────────────────────

def run_sourcing(dry_run: bool = False):
    from sourcing.pipeline import run_sourcing as _run
    logger.info("=== SOURCING PIPELINE START ===")
    summary = _run(dry_run=dry_run)
    logger.info("=== SOURCING PIPELINE END: %s ===", summary)
    return summary


def run_generation(dry_run: bool = False):
    from generation.post_generator import run_generation as _run
    logger.info("=== GENERATION PIPELINE START ===")
    summary = _run(dry_run=dry_run)
    logger.info("=== GENERATION PIPELINE END: %s ===", summary)
    return summary


def run_notification(dry_run: bool = False):
    from review.email_digest import send_digest
    logger.info("=== NOTIFICATION START ===")
    ok = send_digest(dry_run=dry_run)
    logger.info("=== NOTIFICATION END (ok=%s) ===", ok)


def run_all(dry_run: bool = False):
    run_sourcing(dry_run=dry_run)
    run_generation(dry_run=dry_run)
    run_notification(dry_run=dry_run)


# ── Scheduler ─────────────────────────────────────────────────────────────────

def start_scheduler():
    """Start the APScheduler background scheduler."""
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.triggers.cron import CronTrigger
    except ImportError:
        logger.error("APScheduler not installed. Run: pip install apscheduler")
        sys.exit(1)

    tz = settings.TIMEZONE
    scheduler = BlockingScheduler(timezone=tz)

    # 5:00 AM — sourcing
    scheduler.add_job(
        run_sourcing,
        CronTrigger(
            hour=settings.SOURCING_HOUR,
            minute=settings.SOURCING_MINUTE,
            timezone=tz,
        ),
        id="sourcing",
        name="Content Sourcing",
        misfire_grace_time=300,
    )

    # 5:30 AM — generation
    scheduler.add_job(
        run_generation,
        CronTrigger(
            hour=settings.GENERATION_HOUR,
            minute=settings.GENERATION_MINUTE,
            timezone=tz,
        ),
        id="generation",
        name="Post Generation",
        misfire_grace_time=300,
    )

    # 6:00 AM — notification
    scheduler.add_job(
        run_notification,
        CronTrigger(
            hour=settings.NOTIFICATION_HOUR,
            minute=settings.NOTIFICATION_MINUTE,
            timezone=tz,
        ),
        id="notification",
        name="Email Notification",
        misfire_grace_time=300,
    )

    logger.info(
        "Scheduler started. Jobs: sourcing=%02d:%02d, generation=%02d:%02d, notify=%02d:%02d EST",
        settings.SOURCING_HOUR, settings.SOURCING_MINUTE,
        settings.GENERATION_HOUR, settings.GENERATION_MINUTE,
        settings.NOTIFICATION_HOUR, settings.NOTIFICATION_MINUTE,
    )

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")


# ── Crontab helper ────────────────────────────────────────────────────────────

CRONTAB_ENTRIES = """
# Exordiom LinkedIn Agent — add these to your crontab (crontab -e)
# Adjust the path to match your virtualenv and repo location.

# 5:00 AM EST — content sourcing
0 5 * * 1-5  cd /path/to/linkedin-posting-agent && .venv/bin/python main.py source >> logs/cron.log 2>&1

# 5:30 AM EST — post generation
30 5 * * 1-5  cd /path/to/linkedin-posting-agent && .venv/bin/python main.py generate >> logs/cron.log 2>&1

# 6:00 AM EST — send digest email
0 6 * * 1-5  cd /path/to/linkedin-posting-agent && .venv/bin/python main.py notify >> logs/cron.log 2>&1
"""


# ── CLI ───────────────────────────────────────────────────────────────────────

def _usage():
    print(__doc__)
    print("Available commands:")
    print("  schedule   Start APScheduler daemon")
    print("  source     Run sourcing now")
    print("  generate   Run generation now")
    print("  notify     Send digest email now")
    print("  all        Run full pipeline now")
    print("  setup      Initialise database")
    print("  crontab    Print crontab entries")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    dry = "--dry-run" in sys.argv or settings.DRY_RUN

    # Ensure DB + log dir exist
    import pathlib
    pathlib.Path("logs").mkdir(exist_ok=True)
    init_db()

    if cmd == "schedule":
        start_scheduler()
    elif cmd == "source":
        run_sourcing(dry_run=dry)
    elif cmd == "generate":
        run_generation(dry_run=dry)
    elif cmd == "notify":
        run_notification(dry_run=dry)
    elif cmd == "all":
        run_all(dry_run=dry)
    elif cmd == "setup":
        logger.info("Database initialised.")
    elif cmd == "crontab":
        print(CRONTAB_ENTRIES)
    else:
        _usage()
