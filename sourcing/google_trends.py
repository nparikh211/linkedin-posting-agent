"""
Google Trends module — uses pytrends to pull daily trending topics
that intersect with Exordiom's content themes.
"""

import logging
import time
from typing import Any

from config.themes import THEMES

logger = logging.getLogger(__name__)

# Keywords to check trends for, grouped by theme
_TREND_KEYWORDS: list[list[str]] = [
    ["offshore staffing", "staff augmentation", "outsourcing"],
    ["AI automation", "AI agents", "generative AI workforce"],
    ["remote work", "distributed teams", "future of work"],
    ["tech layoffs", "hiring freeze", "talent shortage"],
    ["SaaS growth", "startup scaling", "cost optimization"],
]


def scrape_google_trends() -> list[dict[str, Any]]:
    """
    Fetch Google Trends interest data for our theme keywords.
    Returns items with relative interest scores.
    """
    try:
        from pytrends.request import TrendReq
    except ImportError:
        logger.warning("pytrends not installed — skipping Google Trends")
        return []

    results: list[dict] = []
    try:
        pt = TrendReq(hl="en-US", tz=300, timeout=(10, 25))  # tz=300 = EST
        for keyword_group in _TREND_KEYWORDS:
            try:
                pt.build_payload(keyword_group[:5], timeframe="now 1-d", geo="US")
                interest = pt.interest_over_time()
                if interest.empty:
                    continue

                for kw in keyword_group:
                    if kw not in interest.columns:
                        continue
                    avg_interest = float(interest[kw].mean())
                    if avg_interest < 10:
                        continue

                    results.append(
                        {
                            "source": "google_trends",
                            "url": f"https://trends.google.com/trends/explore?q={kw.replace(' ', '+')}",
                            "title": f"Trending: {kw}",
                            "body": f"Google Trends shows '{kw}' has a relative interest of {avg_interest:.0f}/100 today in the US.",
                            "author": "Google Trends",
                            "trend_score": avg_interest,
                            "raw_engagement": avg_interest,
                            "published_at": "",
                        }
                    )
                time.sleep(1)  # Be polite to Google's servers
            except Exception as exc:
                logger.warning("Google Trends error for %s: %s", keyword_group, exc)
    except Exception as exc:
        logger.error("Google Trends initialisation failed: %s", exc)

    logger.info("Google Trends: fetched %d trending topics", len(results))
    return results
