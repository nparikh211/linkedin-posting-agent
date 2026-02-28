"""
SQLite database models and connection management.
Uses sqlite3 directly (no ORM) for simplicity and portability.
"""

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from config import settings

logger = logging.getLogger(__name__)

UTC = ZoneInfo("UTC")


def _db_path() -> Path:
    path = settings.DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_conn():
    """Context-managed SQLite connection with WAL mode and row_factory."""
    conn = sqlite3.connect(str(_db_path()), detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ── DDL ───────────────────────────────────────────────────────────────────────

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sourced_content (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    source        TEXT    NOT NULL,          -- reddit | hackernews | news | twitter | google_trends
    url           TEXT    UNIQUE,
    title         TEXT    NOT NULL,
    body          TEXT,
    author        TEXT,
    engagement    REAL    DEFAULT 0,         -- normalised 0-100 score
    relevance     REAL    DEFAULT 0,         -- theme relevance 0-100
    final_score   REAL    DEFAULT 0,         -- weighted composite
    theme_tags    TEXT    DEFAULT '[]',      -- JSON array of theme IDs
    sourced_at    TEXT    NOT NULL,
    raw_data      TEXT    DEFAULT '{}'       -- full JSON payload for debugging
);

CREATE TABLE IF NOT EXISTS draft_posts (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    content_id        INTEGER REFERENCES sourced_content(id),
    variation         TEXT    NOT NULL DEFAULT 'A',  -- A | B
    post_text         TEXT    NOT NULL,
    hook              TEXT,
    cta               TEXT,
    hashtags          TEXT    DEFAULT '[]',           -- JSON array
    image_prompt      TEXT,
    suggested_time    TEXT,                           -- ISO datetime in EST
    theme_tags        TEXT    DEFAULT '[]',
    source_url        TEXT,
    status            TEXT    NOT NULL DEFAULT 'draft', -- draft|approved|rejected|posted
    rejection_reason  TEXT,
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL,
    notes             TEXT                            -- free-form reviewer notes
);

CREATE TABLE IF NOT EXISTS post_metrics (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    draft_id      INTEGER REFERENCES draft_posts(id),
    linkedin_url  TEXT,
    likes         INTEGER DEFAULT 0,
    comments      INTEGER DEFAULT 0,
    shares        INTEGER DEFAULT 0,
    impressions   INTEGER DEFAULT 0,
    measured_at   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS run_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type    TEXT    NOT NULL,  -- sourcing | generation | notification
    status      TEXT    NOT NULL,  -- success | partial | error
    summary     TEXT    DEFAULT '{}',   -- JSON summary
    error_msg   TEXT,
    started_at  TEXT    NOT NULL,
    finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_sourced_at   ON sourced_content(sourced_at);
CREATE INDEX IF NOT EXISTS idx_draft_status ON draft_posts(status);
CREATE INDEX IF NOT EXISTS idx_draft_created ON draft_posts(created_at);
"""


def init_db() -> None:
    """Create all tables if they don't exist."""
    with get_conn() as conn:
        conn.executescript(SCHEMA_SQL)
    logger.info("Database initialised at %s", _db_path())


# ── Helpers ───────────────────────────────────────────────────────────────────

def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def insert_sourced_content(
    *,
    source: str,
    url: str | None,
    title: str,
    body: str = "",
    author: str = "",
    engagement: float = 0.0,
    relevance: float = 0.0,
    final_score: float = 0.0,
    theme_tags: list[str] | None = None,
    raw_data: dict | None = None,
) -> int | None:
    """Insert a sourced content item; returns rowid or None on duplicate URL."""
    theme_tags = theme_tags or []
    raw_data = raw_data or {}
    now = _now_iso()
    try:
        with get_conn() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO sourced_content
                    (source, url, title, body, author, engagement, relevance,
                     final_score, theme_tags, sourced_at, raw_data)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    source, url, title, body, author,
                    engagement, relevance, final_score,
                    json.dumps(theme_tags), now, json.dumps(raw_data),
                ),
            )
            return cur.lastrowid if cur.rowcount else None
    except sqlite3.IntegrityError:
        return None


def insert_draft_post(
    *,
    content_id: int | None,
    variation: str,
    post_text: str,
    hook: str = "",
    cta: str = "",
    hashtags: list[str] | None = None,
    image_prompt: str = "",
    suggested_time: str = "",
    theme_tags: list[str] | None = None,
    source_url: str = "",
) -> int:
    hashtags = hashtags or []
    theme_tags = theme_tags or []
    now = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO draft_posts
                (content_id, variation, post_text, hook, cta, hashtags,
                 image_prompt, suggested_time, theme_tags, source_url,
                 status, created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                content_id, variation, post_text, hook, cta,
                json.dumps(hashtags), image_prompt, suggested_time,
                json.dumps(theme_tags), source_url, "draft", now, now,
            ),
        )
        return cur.lastrowid


def update_draft_status(
    draft_id: int,
    status: str,
    rejection_reason: str = "",
    notes: str = "",
) -> None:
    now = _now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE draft_posts
            SET status=?, rejection_reason=?, notes=?, updated_at=?
            WHERE id=?
            """,
            (status, rejection_reason, notes, now, draft_id),
        )


def get_drafts(
    status: str | None = None,
    days: int = 30,
    limit: int = 200,
) -> list[sqlite3.Row]:
    where_clauses = ["datetime(created_at) >= datetime('now', ?)"]
    params: list = [f"-{days} days"]
    if status:
        where_clauses.append("status = ?")
        params.append(status)
    where = " AND ".join(where_clauses)
    with get_conn() as conn:
        return conn.execute(
            f"SELECT * FROM draft_posts WHERE {where} ORDER BY created_at DESC LIMIT ?",
            [*params, limit],
        ).fetchall()


def get_draft_by_id(draft_id: int) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM draft_posts WHERE id=?", (draft_id,)
        ).fetchone()


def get_today_sourced(limit: int = 20) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            """
            SELECT * FROM sourced_content
            WHERE date(sourced_at) = date('now')
            ORDER BY final_score DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()


def log_run(
    run_type: str,
    status: str,
    summary: dict | None = None,
    error_msg: str = "",
    started_at: str | None = None,
) -> int:
    summary = summary or {}
    started_at = started_at or _now_iso()
    finished_at = _now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO run_logs (run_type, status, summary, error_msg, started_at, finished_at)
            VALUES (?,?,?,?,?,?)
            """,
            (run_type, status, json.dumps(summary), error_msg, started_at, finished_at),
        )
        return cur.lastrowid


def get_stats(days: int = 30) -> dict:
    with get_conn() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM draft_posts WHERE datetime(created_at)>=datetime('now',?)",
            (f"-{days} days",),
        ).fetchone()[0]

        by_status = {}
        for row in conn.execute(
            """
            SELECT status, COUNT(*) as cnt FROM draft_posts
            WHERE datetime(created_at)>=datetime('now',?)
            GROUP BY status
            """,
            (f"-{days} days",),
        ).fetchall():
            by_status[row["status"]] = row["cnt"]

        # Theme distribution from approved posts
        theme_counts: dict[str, int] = {}
        for row in conn.execute(
            """
            SELECT theme_tags FROM draft_posts
            WHERE status='approved'
            AND datetime(created_at)>=datetime('now',?)
            """,
            (f"-{days} days",),
        ).fetchall():
            for tag in json.loads(row["theme_tags"] or "[]"):
                theme_counts[tag] = theme_counts.get(tag, 0) + 1

        approved = by_status.get("approved", 0)
        rejected = by_status.get("rejected", 0)
        reviewed = approved + rejected
        approval_rate = round(approved / reviewed * 100, 1) if reviewed else 0.0

        return {
            "total_drafts": total,
            "by_status": by_status,
            "theme_distribution": theme_counts,
            "approval_rate_pct": approval_rate,
        }
