"""
Twitter/X scraper — uses the v2 Search API (bearer token only).
Falls back gracefully if token is missing.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from config import settings
from config.themes import THEMES

logger = logging.getLogger(__name__)

TWITTER_API_BASE = "https://api.twitter.com/2"
_MAX_RESULTS = 20
_MIN_LIKES = 50

# Build search queries from theme keywords (Twitter query syntax)
_THEME_QUERIES = [
    '("offshore staffing" OR "staff augmentation" OR "offshore team") -is:retweet lang:en',
    '("AI automation" OR "AI agents" OR "agentic AI") (hiring OR workforce OR team) -is:retweet lang:en',
    '("remote work" OR "distributed team") (hiring OR scaling OR talent) -is:retweet lang:en',
    '("talent shortage" OR "hiring freeze" OR "cost of hiring") -is:retweet lang:en',
    '("offshore" OR "nearshore") (engineer OR developer OR "customer success") -is:retweet lang:en',
]


def _search_tweets(query: str, bearer_token: str) -> list[dict[str, Any]]:
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    try:
        resp = httpx.get(
            f"{TWITTER_API_BASE}/tweets/search/recent",
            headers={"Authorization": f"Bearer {bearer_token}"},
            params={
                "query": query,
                "max_results": _MAX_RESULTS,
                "start_time": since,
                "tweet.fields": "created_at,public_metrics,author_id,text",
                "expansions": "author_id",
                "user.fields": "name,username,public_metrics",
            },
            timeout=15,
        )
        if resp.status_code == 429:
            logger.warning("Twitter rate limit hit — skipping query")
            return []
        resp.raise_for_status()
        data = resp.json()
        tweets = data.get("data", [])
        users = {u["id"]: u for u in data.get("includes", {}).get("users", [])}

        results = []
        for tweet in tweets:
            metrics = tweet.get("public_metrics", {})
            likes = metrics.get("like_count", 0)
            if likes < _MIN_LIKES:
                continue
            author = users.get(tweet.get("author_id", ""), {})
            engagement = likes + metrics.get("reply_count", 0) * 2 + metrics.get("retweet_count", 0) * 3
            results.append(
                {
                    "source": "twitter",
                    "url": f"https://twitter.com/i/web/status/{tweet['id']}",
                    "title": tweet.get("text", "")[:200],
                    "body": tweet.get("text", ""),
                    "author": author.get("username", ""),
                    "likes": likes,
                    "retweets": metrics.get("retweet_count", 0),
                    "replies": metrics.get("reply_count", 0),
                    "published_at": tweet.get("created_at", ""),
                    "raw_engagement": engagement,
                }
            )
        return results
    except httpx.HTTPError as exc:
        logger.warning("Twitter API error: %s", exc)
        return []


def scrape_twitter() -> list[dict[str, Any]]:
    if not settings.TWITTER_BEARER_TOKEN:
        logger.info("TWITTER_BEARER_TOKEN not set — skipping Twitter scraper")
        return []

    results: list[dict] = []
    seen: set[str] = set()

    for query in _THEME_QUERIES:
        tweets = _search_tweets(query, settings.TWITTER_BEARER_TOKEN)
        for t in tweets:
            url = t.get("url", "")
            if url not in seen:
                seen.add(url)
                results.append(t)

    logger.info("Twitter: fetched %d tweets", len(results))
    return results
