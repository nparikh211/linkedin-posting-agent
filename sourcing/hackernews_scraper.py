"""
Hacker News scraper — uses the official Firebase REST API (no key needed).
Fetches top stories published in the last 24 hours that match our themes.
"""

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from config import themes as th

logger = logging.getLogger(__name__)

HN_BASE = "https://hacker-news.firebaseio.com/v0"
_TOP_STORIES_LIMIT = 200   # How many top stories to fetch
_STORY_FETCH_WORKERS = 10
_MIN_SCORE = 30


def _fetch_json(url: str, retries: int = 3) -> Any:
    for attempt in range(retries):
        try:
            resp = httpx.get(url, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as exc:
            wait = 2 ** attempt
            logger.warning("HN fetch error %s — retry in %ds", exc, wait)
            time.sleep(wait)
    return None


def _fetch_story(story_id: int) -> dict | None:
    data = _fetch_json(f"{HN_BASE}/item/{story_id}.json")
    if not data or data.get("type") != "story" or data.get("dead"):
        return None
    return data


def _is_relevant(title: str) -> tuple[bool, list[str]]:
    """Return (relevant, matching_theme_ids)."""
    title_lower = title.lower()
    matched: list[str] = []
    for theme in th.THEMES:
        for kw in theme.hn_keywords:
            if kw.lower() in title_lower:
                if theme.id not in matched:
                    matched.append(theme.id)
    return bool(matched), matched


def scrape_hackernews() -> list[dict[str, Any]]:
    """Return relevant HN front-page stories from the last 24 hours."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

    top_ids = _fetch_json(f"{HN_BASE}/topstories.json")
    if not top_ids:
        logger.error("Could not fetch HN top stories list")
        return []

    top_ids = top_ids[:_TOP_STORIES_LIMIT]

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=_STORY_FETCH_WORKERS) as pool:
        futures = {pool.submit(_fetch_story, sid): sid for sid in top_ids}
        for future in as_completed(futures):
            story = future.result()
            if story is None:
                continue
            if story.get("score", 0) < _MIN_SCORE:
                continue
            published = datetime.fromtimestamp(story.get("time", 0), tz=timezone.utc)
            if published < cutoff:
                continue
            relevant, theme_ids = _is_relevant(story.get("title", ""))
            if not relevant:
                continue

            results.append(
                {
                    "source": "hackernews",
                    "url": story.get("url") or f"https://news.ycombinator.com/item?id={story['id']}",
                    "title": story.get("title", ""),
                    "body": "",
                    "author": story.get("by", ""),
                    "upvotes": story.get("score", 0),
                    "comments": story.get("descendants", 0),
                    "published_at": published.isoformat(),
                    "theme_hint": theme_ids,
                    "raw_engagement": story.get("score", 0) + story.get("descendants", 0) * 2,
                }
            )

    logger.info("HackerNews: fetched %d relevant stories", len(results))
    return results
