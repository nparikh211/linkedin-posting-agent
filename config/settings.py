"""
Centralised settings — reads from .env (or environment variables).
All other modules import from here; never call os.getenv directly.
"""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# Load .env from the repo root (one level above config/)
_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT / "config" / ".env", override=False)
# Also try a root-level .env for convenience
load_dotenv(_ROOT / ".env", override=False)


def _get(key: str, default: str | None = None) -> str | None:
    return os.getenv(key, default)


def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(
            f"Required environment variable '{key}' is not set. "
            f"Copy config/.env.example → config/.env and fill it in."
        )
    return val


# ── Anthropic ────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY: str = _get("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL: str = _get("CLAUDE_MODEL", "claude-sonnet-4-6")

# ── Reddit ───────────────────────────────────────────────────────────────────
REDDIT_CLIENT_ID: str = _get("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET: str = _get("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT: str = _get("REDDIT_USER_AGENT", "ExordiomAgent/1.0")

# ── Twitter / X ──────────────────────────────────────────────────────────────
TWITTER_BEARER_TOKEN: str = _get("TWITTER_BEARER_TOKEN", "")

# ── NewsAPI ───────────────────────────────────────────────────────────────────
NEWS_API_KEY: str = _get("NEWS_API_KEY", "")

# ── LinkedIn ──────────────────────────────────────────────────────────────────
LINKEDIN_CLIENT_ID: str = _get("LINKEDIN_CLIENT_ID", "")
LINKEDIN_CLIENT_SECRET: str = _get("LINKEDIN_CLIENT_SECRET", "")
LINKEDIN_ACCESS_TOKEN: str = _get("LINKEDIN_ACCESS_TOKEN", "")

# ── Email ─────────────────────────────────────────────────────────────────────
SMTP_HOST: str = _get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int = int(_get("SMTP_PORT", "587"))
SMTP_USERNAME: str = _get("SMTP_USERNAME", "")
SMTP_PASSWORD: str = _get("SMTP_PASSWORD", "")
EMAIL_FROM: str = _get("EMAIL_FROM", "Exordiom LinkedIn Agent <noreply@exordiom.com>")
EMAIL_RECIPIENTS: list[str] = [
    e.strip()
    for e in _get("EMAIL_RECIPIENTS", "").split(",")
    if e.strip()
]

# ── Scheduling ────────────────────────────────────────────────────────────────
SOURCING_HOUR: int = int(_get("SOURCING_HOUR", "5"))
SOURCING_MINUTE: int = int(_get("SOURCING_MINUTE", "0"))
GENERATION_HOUR: int = int(_get("GENERATION_HOUR", "5"))
GENERATION_MINUTE: int = int(_get("GENERATION_MINUTE", "30"))
NOTIFICATION_HOUR: int = int(_get("NOTIFICATION_HOUR", "6"))
NOTIFICATION_MINUTE: int = int(_get("NOTIFICATION_MINUTE", "0"))

# ── Database ───────────────────────────────────────────────────────────────────
DATABASE_PATH: Path = Path(_get("DATABASE_PATH", "./data/linkedin_agent.db"))

# ── General ───────────────────────────────────────────────────────────────────
DRY_RUN: bool = _get("DRY_RUN", "false").lower() == "true"
LOG_LEVEL: str = _get("LOG_LEVEL", "INFO").upper()
TIMEZONE: ZoneInfo = ZoneInfo(_get("TIMEZONE", "America/New_York"))
TOP_CONTENT_COUNT: int = int(_get("TOP_CONTENT_COUNT", "5"))

# ── LinkedIn posting windows (EST weekdays only) ───────────────────────────────
OPTIMAL_POST_WINDOWS = {
    "primary": {"days": [1, 2, 3], "hours": (8, 10)},   # Tue-Thu 8-10 AM
    "secondary": {"days": [0, 4], "hours": (11, 13)},    # Mon-Fri 11 AM-1 PM
}
