"""
Content relevance scorer.

Scores each raw content item across four dimensions:
  1. Recency      — how recent is it?   (0-25 pts)
  2. Engagement   — likes/upvotes/shares (0-35 pts)
  3. Relevance    — keyword match to Exordiom themes (0-30 pts)
  4. Source trust — known high-signal sources (0-10 pts)

Final score is 0-100.
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any

from config.themes import ALL_KEYWORDS, THEMES, THEME_MAP

logger = logging.getLogger(__name__)

# Max raw engagement per source (used to normalise)
_SOURCE_MAX_ENGAGEMENT: dict[str, float] = {
    "reddit": 5_000,
    "hackernews": 3_000,
    "twitter": 10_000,
    "newsapi": 500,
    "rss": 200,
    "google_trends": 100,
}

_SOURCE_TRUST: dict[str, float] = {
    "hackernews": 10,
    "reddit": 8,
    "newsapi": 7,
    "twitter": 6,
    "rss": 6,
    "google_trends": 4,
}


def _recency_score(published_at: str) -> float:
    """0-25 pts — linear decay over 48 hours."""
    if not published_at:
        return 5.0  # Unknown recency gets a small baseline
    try:
        pub = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - pub).total_seconds() / 3600
        if age_hours < 0:
            age_hours = 0
        score = max(0.0, 25.0 * (1 - age_hours / 48))
        return round(score, 2)
    except (ValueError, TypeError):
        return 5.0


def _engagement_score(item: dict[str, Any]) -> float:
    """0-35 pts — normalised against source-specific maximums."""
    raw = item.get("raw_engagement", 0) or 0
    source = item.get("source", "rss")
    max_eng = _SOURCE_MAX_ENGAGEMENT.get(source, 1_000)
    normalised = min(raw / max_eng, 1.0)
    return round(normalised * 35, 2)


def _relevance_score(item: dict[str, Any]) -> tuple[float, list[str]]:
    """
    0-30 pts — keyword matching across title + body.
    Also returns matching theme IDs.
    """
    text = f"{item.get('title', '')} {item.get('body', '')}".lower()
    # Remove URLs and special chars for cleaner matching
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text)

    theme_scores: dict[str, float] = {}
    for kw, theme_id in ALL_KEYWORDS:
        if kw in text:
            theme = THEME_MAP[theme_id]
            # Higher-priority themes get more weight
            bonus = (7 - theme.priority) * 0.5  # priority 1 → +3, priority 6 → +0.5
            theme_scores[theme_id] = theme_scores.get(theme_id, 0) + 1 + bonus

    # Check for theme_hint from scrapers that already detected themes
    for hint_theme in item.get("theme_hint", []):
        theme_scores[hint_theme] = theme_scores.get(hint_theme, 0) + 2

    if not theme_scores:
        return 0.0, []

    matched_themes = sorted(theme_scores.keys(), key=lambda t: -theme_scores[t])
    # Normalise: cap at 30
    raw_rel = sum(min(v, 10) for v in theme_scores.values())
    rel_score = min(raw_rel * 2, 30.0)
    return round(rel_score, 2), matched_themes


def _source_trust_score(item: dict[str, Any]) -> float:
    source = item.get("source", "rss")
    return _SOURCE_TRUST.get(source, 5.0)


def score_item(item: dict[str, Any]) -> dict[str, Any]:
    """Add scoring fields to a content item dict."""
    recency = _recency_score(item.get("published_at", ""))
    engagement = _engagement_score(item)
    relevance, themes = _relevance_score(item)
    trust = _source_trust_score(item)
    final = round(recency + engagement + relevance + trust, 2)

    return {
        **item,
        "score_recency": recency,
        "score_engagement": engagement,
        "score_relevance": relevance,
        "score_trust": trust,
        "final_score": final,
        "theme_tags": themes,
    }


def score_and_rank(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Score all items and return them sorted by final_score (descending).
    Deduplicates by URL first.
    """
    # Deduplicate
    seen_urls: set[str] = set()
    unique: list[dict] = []
    for item in items:
        url = item.get("url", "") or item.get("title", "")
        if url not in seen_urls:
            seen_urls.add(url)
            unique.append(item)

    scored = [score_item(i) for i in unique]
    scored.sort(key=lambda x: x["final_score"], reverse=True)
    logger.info("Scorer: ranked %d items (from %d total)", len(scored), len(items))
    return scored


def apply_theme_rotation(
    items: list[dict[str, Any]],
    recent_theme_ids: list[str],
    top_n: int = 5,
) -> list[dict[str, Any]]:
    """
    Select top_n items while trying to avoid repeating themes from recent_theme_ids.
    Implements a soft rotation: penalises recently-used themes by 15 points.
    """
    penalised: list[dict] = []
    for item in items:
        item_themes = item.get("theme_tags", [])
        overlap = any(t in recent_theme_ids for t in item_themes)
        adjusted_score = item["final_score"] - (15 if overlap else 0)
        penalised.append({**item, "adjusted_score": adjusted_score})

    penalised.sort(key=lambda x: x["adjusted_score"], reverse=True)
    return penalised[:top_n]
