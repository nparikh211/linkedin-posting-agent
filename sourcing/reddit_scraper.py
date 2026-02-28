"""
Reddit scraper — uses PRAW (official Reddit API).
Falls back gracefully if credentials are missing.
"""

import logging
from datetime import datetime, timezone
from typing import Any

import praw
from praw.exceptions import PRAWException

from config import settings, themes as th

logger = logging.getLogger(__name__)

_MIN_SCORE = 10          # skip posts with fewer upvotes than this
_POSTS_PER_SUB = 15      # how many hot/top posts to fetch per subreddit


def _build_client() -> praw.Reddit | None:
    if not all([settings.REDDIT_CLIENT_ID, settings.REDDIT_CLIENT_SECRET]):
        logger.warning("Reddit credentials not set — skipping Reddit scraper")
        return None
    return praw.Reddit(
        client_id=settings.REDDIT_CLIENT_ID,
        client_secret=settings.REDDIT_CLIENT_SECRET,
        user_agent=settings.REDDIT_USER_AGENT,
        read_only=True,
    )


def scrape_reddit() -> list[dict[str, Any]]:
    """
    Scrape top posts from target subreddits published in the last 24 hours.
    Returns a list of normalised content dicts.
    """
    client = _build_client()
    if client is None:
        return []

    results: list[dict] = []
    for sub_name in th.TARGET_SUBREDDITS:
        try:
            subreddit = client.subreddit(sub_name)
            for post in subreddit.top(time_filter="day", limit=_POSTS_PER_SUB):
                if post.score < _MIN_SCORE:
                    continue
                created = datetime.fromtimestamp(post.created_utc, tz=timezone.utc)
                results.append(
                    {
                        "source": "reddit",
                        "url": f"https://www.reddit.com{post.permalink}",
                        "title": post.title,
                        "body": (post.selftext or "")[:2000],
                        "author": str(post.author) if post.author else "[deleted]",
                        "upvotes": post.score,
                        "comments": post.num_comments,
                        "ratio": post.upvote_ratio,
                        "subreddit": sub_name,
                        "published_at": created.isoformat(),
                        "raw_engagement": post.score + post.num_comments * 3,
                    }
                )
        except PRAWException as exc:
            logger.error("Reddit error on r/%s: %s", sub_name, exc)

    logger.info("Reddit: fetched %d posts", len(results))
    return results
