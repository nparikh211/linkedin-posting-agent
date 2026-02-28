"""
Unit tests for database/models.py — uses an in-memory SQLite DB via monkeypatching.
"""

import json
import pytest
from pathlib import Path
from unittest.mock import patch


@pytest.fixture(autouse=True)
def in_memory_db(tmp_path, monkeypatch):
    """Redirect all DB operations to a temp file for isolation."""
    db_path = tmp_path / "test.db"
    monkeypatch.setattr("config.settings.DATABASE_PATH", db_path)
    from database import models as db
    db.init_db()
    yield db


class TestInsertSourcedContent:
    def test_insert_and_retrieve(self, in_memory_db):
        db = in_memory_db
        row_id = db.insert_sourced_content(
            source="hackernews",
            url="https://hn.example.com/1",
            title="Test Article",
            body="Some body text",
            engagement=50.0,
            relevance=30.0,
            final_score=80.0,
            theme_tags=["offshore_staffing"],
        )
        assert row_id is not None

        rows = db.get_today_sourced()
        assert len(rows) == 1
        assert rows[0]["title"] == "Test Article"
        assert rows[0]["source"] == "hackernews"

    def test_duplicate_url_returns_none(self, in_memory_db):
        db = in_memory_db
        db.insert_sourced_content(
            source="reddit", url="https://dup.example.com", title="Dup"
        )
        second = db.insert_sourced_content(
            source="reddit", url="https://dup.example.com", title="Dup Again"
        )
        assert second is None

    def test_null_url_allowed(self, in_memory_db):
        db = in_memory_db
        row_id = db.insert_sourced_content(
            source="google_trends",
            url=None,
            title="Trending topic",
        )
        assert row_id is not None


class TestDraftPosts:
    def _make_content(self, db) -> int:
        return db.insert_sourced_content(
            source="reddit",
            url="https://test.example.com/story",
            title="Offshore hiring is booming",
            theme_tags=["offshore_staffing"],
            final_score=75.0,
        )

    def test_insert_draft(self, in_memory_db):
        db = in_memory_db
        cid = self._make_content(db)
        draft_id = db.insert_draft_post(
            content_id=cid,
            variation="A",
            post_text="This is a test post about offshore hiring.",
            hashtags=["#RemoteWork", "#GlobalTalent"],
            theme_tags=["offshore_staffing"],
        )
        assert draft_id is not None and draft_id > 0

    def test_get_draft_by_id(self, in_memory_db):
        db = in_memory_db
        cid = self._make_content(db)
        draft_id = db.insert_draft_post(
            content_id=cid,
            variation="B",
            post_text="Story-driven post text here.",
        )
        row = db.get_draft_by_id(draft_id)
        assert row is not None
        assert row["variation"] == "B"
        assert row["status"] == "draft"

    def test_update_status_to_approved(self, in_memory_db):
        db = in_memory_db
        cid = self._make_content(db)
        draft_id = db.insert_draft_post(
            content_id=cid, variation="A", post_text="Test post."
        )
        db.update_draft_status(draft_id, "approved", notes="Looks great!")
        row = db.get_draft_by_id(draft_id)
        assert row["status"] == "approved"
        assert row["notes"] == "Looks great!"

    def test_update_status_to_rejected(self, in_memory_db):
        db = in_memory_db
        cid = self._make_content(db)
        draft_id = db.insert_draft_post(
            content_id=cid, variation="A", post_text="Test post."
        )
        db.update_draft_status(draft_id, "rejected", rejection_reason="Off-brand tone")
        row = db.get_draft_by_id(draft_id)
        assert row["status"] == "rejected"
        assert row["rejection_reason"] == "Off-brand tone"

    def test_get_drafts_by_status(self, in_memory_db):
        db = in_memory_db
        cid = self._make_content(db)
        db.insert_draft_post(content_id=cid, variation="A", post_text="Draft A")
        db.insert_draft_post(content_id=cid, variation="B", post_text="Draft B")
        drafts = db.get_drafts(status="draft", days=1)
        assert len(drafts) == 2


class TestStats:
    def test_stats_empty_db(self, in_memory_db):
        stats = in_memory_db.get_stats()
        assert stats["total_drafts"] == 0
        assert stats["approval_rate_pct"] == 0.0

    def test_stats_with_data(self, in_memory_db):
        db = in_memory_db
        cid = db.insert_sourced_content(
            source="reddit", url="https://s.com", title="S", theme_tags=[]
        )
        d1 = db.insert_draft_post(content_id=cid, variation="A", post_text="P1")
        d2 = db.insert_draft_post(content_id=cid, variation="B", post_text="P2")
        db.update_draft_status(d1, "approved")
        db.update_draft_status(d2, "rejected")

        stats = db.get_stats()
        assert stats["total_drafts"] == 2
        assert stats["by_status"].get("approved") == 1
        assert stats["by_status"].get("rejected") == 1
        assert stats["approval_rate_pct"] == 50.0
