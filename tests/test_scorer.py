"""
Unit tests for sourcing/scorer.py
"""

import pytest
from datetime import datetime, timezone, timedelta

from sourcing.scorer import (
    _recency_score,
    _engagement_score,
    _relevance_score,
    _source_trust_score,
    score_item,
    score_and_rank,
    apply_theme_rotation,
)


class TestRecencyScore:
    def test_very_recent_gets_high_score(self):
        # 1 hour ago
        published = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        score = _recency_score(published)
        assert score > 20, f"Expected >20 for 1h-old content, got {score}"

    def test_old_content_gets_low_score(self):
        published = (datetime.now(timezone.utc) - timedelta(hours=47)).isoformat()
        score = _recency_score(published)
        assert score < 5

    def test_missing_date_returns_baseline(self):
        assert _recency_score("") == 5.0

    def test_score_within_range(self):
        published = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat()
        score = _recency_score(published)
        assert 0 <= score <= 25

    def test_future_date_clamps_to_zero_age(self):
        published = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        score = _recency_score(published)
        assert 0 <= score <= 25


class TestEngagementScore:
    def test_high_engagement_reddit(self):
        item = {"source": "reddit", "raw_engagement": 5000}
        score = _engagement_score(item)
        assert score == pytest.approx(35.0, abs=1.0)

    def test_zero_engagement(self):
        item = {"source": "reddit", "raw_engagement": 0}
        assert _engagement_score(item) == 0.0

    def test_caps_at_35(self):
        item = {"source": "twitter", "raw_engagement": 999_999}
        assert _engagement_score(item) <= 35.0

    def test_unknown_source_uses_default_max(self):
        item = {"source": "unknown_source", "raw_engagement": 500}
        score = _engagement_score(item)
        assert 0 <= score <= 35


class TestRelevanceScore:
    def test_highly_relevant_offshore_content(self):
        item = {
            "title": "Why offshore staffing is the future of global hiring",
            "body": "Staff augmentation helps companies scale their remote teams efficiently.",
        }
        score, themes = _relevance_score(item)
        assert score > 15
        assert "offshore_staffing" in themes

    def test_irrelevant_content_scores_zero(self):
        item = {"title": "Best chocolate chip cookie recipe", "body": "Mix flour and butter"}
        score, themes = _relevance_score(item)
        assert score == 0.0
        assert themes == []

    def test_multi_theme_detection(self):
        item = {
            "title": "AI automation is transforming remote work for SaaS companies",
            "body": "From AI agents to distributed teams, the future of work is here.",
        }
        score, themes = _relevance_score(item)
        assert len(themes) >= 2
        assert score > 10

    def test_theme_hint_boosts_score(self):
        item = {
            "title": "Interesting hiring news",
            "body": "Hiring is changing.",
            "theme_hint": ["offshore_staffing"],
        }
        score_with_hint, _ = _relevance_score(item)

        item_no_hint = {**item}
        del item_no_hint["theme_hint"]
        score_no_hint, _ = _relevance_score(item_no_hint)

        assert score_with_hint >= score_no_hint


class TestScoreItem:
    def test_returns_all_score_fields(self):
        item = {
            "source": "reddit",
            "title": "Offshore staffing is booming",
            "body": "",
            "raw_engagement": 1000,
            "published_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
        }
        result = score_item(item)
        assert "score_recency" in result
        assert "score_engagement" in result
        assert "score_relevance" in result
        assert "score_trust" in result
        assert "final_score" in result
        assert "theme_tags" in result
        assert result["final_score"] == pytest.approx(
            result["score_recency"] + result["score_engagement"]
            + result["score_relevance"] + result["score_trust"],
            abs=0.01,
        )


class TestScoreAndRank:
    def test_higher_scoring_item_ranked_first(self):
        now = datetime.now(timezone.utc)
        items = [
            {
                "source": "reddit",
                "title": "Chocolate cake",
                "body": "",
                "raw_engagement": 10,
                "published_at": (now - timedelta(hours=20)).isoformat(),
                "url": "http://example.com/1",
            },
            {
                "source": "hackernews",
                "title": "Offshore staffing is transforming AI teams globally",
                "body": "Remote work and staff augmentation are the future of SaaS hiring.",
                "raw_engagement": 2000,
                "published_at": (now - timedelta(hours=1)).isoformat(),
                "url": "http://example.com/2",
            },
        ]
        ranked = score_and_rank(items)
        assert ranked[0]["url"] == "http://example.com/2"

    def test_deduplicates_by_url(self):
        item = {
            "source": "reddit",
            "title": "Duplicate item",
            "body": "",
            "raw_engagement": 100,
            "published_at": "",
            "url": "http://example.com/dup",
        }
        ranked = score_and_rank([item, item, item])
        assert len(ranked) == 1

    def test_empty_input_returns_empty(self):
        assert score_and_rank([]) == []


class TestThemeRotation:
    def test_penalises_recently_used_themes(self):
        now = datetime.now(timezone.utc)
        items = [
            {
                "source": "reddit",
                "title": "Offshore staffing wins",
                "body": "",
                "raw_engagement": 500,
                "published_at": (now - timedelta(hours=2)).isoformat(),
                "url": "http://a.com",
                "final_score": 80,
                "theme_tags": ["offshore_staffing"],
                "adjusted_score": 80,
            },
            {
                "source": "hackernews",
                "title": "AI in the workplace",
                "body": "",
                "raw_engagement": 400,
                "published_at": (now - timedelta(hours=3)).isoformat(),
                "url": "http://b.com",
                "final_score": 70,
                "theme_tags": ["ai_automation"],
                "adjusted_score": 70,
            },
        ]
        # If offshore_staffing was recently used, ai_automation item should be preferred
        result = apply_theme_rotation(
            items,
            recent_theme_ids=["offshore_staffing"],
            top_n=1,
        )
        assert len(result) == 1
        assert result[0]["url"] == "http://b.com"
