"""
News scraper — queries NewsAPI.org + falls back to RSS feeds.
Pulls articles from TechCrunch, SaaStr, Forbes Tech, Business Insider.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import feedparser

from config import settings
from config.themes import THEMES

logger = logging.getLogger(__name__)

NEWSAPI_URL = "https://newsapi.org/v2/everything"

# RSS fallback feeds
RSS_FEEDS = [
    ("TechCrunch", "https://techcrunch.com/feed/"),
    ("VentureBeat", "https://venturebeat.com/feed/"),
    ("The Information", "https://www.theinformation.com/feed"),
    ("SaaStr", "https://www.saastr.com/feed/"),
]

_HOURS_BACK = 24


def _newsapi_query(query: str, api_key: str) -> list[dict]:
    since = (datetime.now(timezone.utc) - timedelta(hours=_HOURS_BACK)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    try:
        resp = httpx.get(
            NEWSAPI_URL,
            params={
                "q": query,
                "from": since,
                "sortBy": "popularity",
                "language": "en",
                "pageSize": 10,
                "apiKey": api_key,
            },
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json().get("articles", [])
    except httpx.HTTPError as exc:
        logger.warning("NewsAPI error for query '%s': %s", query, exc)
        return []


def _rss_fetch(feed_name: str, feed_url: str) -> list[dict[str, Any]]:
    try:
        feed = feedparser.parse(feed_url)
        cutoff = datetime.now(timezone.utc) - timedelta(hours=_HOURS_BACK)
        items: list[dict] = []
        for entry in feed.entries[:20]:
            published_parsed = getattr(entry, "published_parsed", None)
            if published_parsed:
                published = datetime(*published_parsed[:6], tzinfo=timezone.utc)
                if published < cutoff:
                    continue
            items.append(
                {
                    "source": "rss",
                    "feed": feed_name,
                    "url": getattr(entry, "link", ""),
                    "title": getattr(entry, "title", ""),
                    "body": getattr(entry, "summary", "")[:1000],
                    "author": getattr(entry, "author", feed_name),
                    "published_at": getattr(entry, "published", ""),
                    "raw_engagement": 0,
                }
            )
        return items
    except Exception as exc:
        logger.warning("RSS error for %s: %s", feed_name, exc)
        return []


def scrape_news() -> list[dict[str, Any]]:
    results: list[dict] = []

    if settings.NEWS_API_KEY:
        # Gather all unique news queries across themes
        seen_queries: set[str] = set()
        queries: list[str] = []
        for theme in THEMES:
            for q in theme.news_queries:
                if q not in seen_queries:
                    seen_queries.add(q)
                    queries.append(q)

        for query in queries[:8]:  # Limit API calls on free tier (100/day)
            articles = _newsapi_query(query, settings.NEWS_API_KEY)
            for art in articles:
                published_at = art.get("publishedAt", "")
                results.append(
                    {
                        "source": "newsapi",
                        "url": art.get("url", ""),
                        "title": art.get("title", ""),
                        "body": (art.get("description") or art.get("content") or "")[:1000],
                        "author": (art.get("author") or art.get("source", {}).get("name", "")),
                        "published_at": published_at,
                        "raw_engagement": 0,  # NewsAPI doesn't provide engagement
                    }
                )
    else:
        logger.info("NEWS_API_KEY not set — using RSS fallback only")

    # Always try RSS feeds too
    for feed_name, feed_url in RSS_FEEDS:
        results.extend(_rss_fetch(feed_name, feed_url))

    # Deduplicate by URL
    seen_urls: set[str] = set()
    deduped: list[dict] = []
    for item in results:
        url = item.get("url", "")
        if url and url not in seen_urls:
            seen_urls.add(url)
            deduped.append(item)

    logger.info("News: fetched %d articles", len(deduped))
    return deduped
