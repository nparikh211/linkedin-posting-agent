"""
Sourcing pipeline orchestrator — runs all scrapers, scores content,
selects the top items, and persists them to the database.
"""

import json
import logging
from datetime import datetime
from typing import Any

from config import settings
from database import models as db
from sourcing.reddit_scraper import scrape_reddit
from sourcing.hackernews_scraper import scrape_hackernews
from sourcing.news_scraper import scrape_news
from sourcing.twitter_scraper import scrape_twitter
from sourcing.google_trends import scrape_google_trends
from sourcing.scorer import score_and_rank, apply_theme_rotation

logger = logging.getLogger(__name__)


def _recent_approved_themes(days: int = 3) -> list[str]:
    """Return theme IDs that were recently approved (for rotation logic)."""
    rows = db.get_drafts(status="approved", days=days)
    themes: list[str] = []
    for row in rows:
        for t in json.loads(row["theme_tags"] or "[]"):
            if t not in themes:
                themes.append(t)
    return themes


def run_sourcing(dry_run: bool = False) -> dict[str, Any]:
    """
    Full sourcing pipeline.
    Returns a summary dict; persists results to DB unless dry_run=True.
    """
    started = db._now_iso()
    all_items: list[dict] = []
    source_counts: dict[str, int] = {}

    scrapers = [
        ("hackernews", scrape_hackernews),
        ("reddit", scrape_reddit),
        ("news", scrape_news),
        ("twitter", scrape_twitter),
        ("google_trends", scrape_google_trends),
    ]

    for source_name, scraper_fn in scrapers:
        try:
            items = scraper_fn()
            source_counts[source_name] = len(items)
            all_items.extend(items)
            logger.info("%s: %d items", source_name, len(items))
        except Exception as exc:
            logger.error("Scraper %s failed: %s", source_name, exc)
            source_counts[source_name] = 0

    if not all_items:
        logger.warning("No content fetched from any source")
        summary = {"total_raw": 0, "selected": 0, "source_counts": source_counts}
        db.log_run("sourcing", "partial", summary, started_at=started)
        return summary

    # Score and rank
    ranked = score_and_rank(all_items)

    # Apply theme rotation to avoid repetitive content
    recent_themes = _recent_approved_themes(days=3)
    top_items = apply_theme_rotation(
        ranked,
        recent_theme_ids=recent_themes,
        top_n=settings.TOP_CONTENT_COUNT,
    )

    logger.info(
        "Selected %d/%d items after scoring and rotation",
        len(top_items), len(ranked),
    )

    if dry_run:
        logger.info("[DRY RUN] Would store %d content items", len(top_items))
        for item in top_items:
            logger.info(
                "  [%s] score=%.1f  %s",
                item.get("source", "?"),
                item.get("final_score", 0),
                item.get("title", "")[:80],
            )
    else:
        # Persist to DB
        for item in top_items:
            db.insert_sourced_content(
                source=item.get("source", "unknown"),
                url=item.get("url"),
                title=item.get("title", ""),
                body=item.get("body", ""),
                author=item.get("author", ""),
                engagement=item.get("score_engagement", 0),
                relevance=item.get("score_relevance", 0),
                final_score=item.get("final_score", 0),
                theme_tags=item.get("theme_tags", []),
                raw_data={k: v for k, v in item.items() if k != "body"},
            )

    summary = {
        "total_raw": len(all_items),
        "ranked": len(ranked),
        "selected": len(top_items),
        "source_counts": source_counts,
        "dry_run": dry_run,
    }

    if not dry_run:
        db.log_run("sourcing", "success", summary, started_at=started)

    return summary
