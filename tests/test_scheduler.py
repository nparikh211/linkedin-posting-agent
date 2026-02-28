"""
Unit tests for review/scheduler.py
"""

import pytest
from datetime import datetime
from zoneinfo import ZoneInfo

from review.scheduler import suggest_posting_time, format_posting_time

EST = ZoneInfo("America/New_York")


class TestSuggestPostingTime:
    def _monday(self) -> datetime:
        # Monday 2025-01-06 10:00 AM EST (after primary windows)
        return datetime(2025, 1, 6, 10, 0, 0, tzinfo=EST)

    def test_returns_weekday(self):
        result = suggest_posting_time(reference=self._monday())
        assert result.weekday() < 5  # 0-4 = Mon-Fri

    def test_never_returns_weekend(self):
        # Test across 14 days from a Friday to catch weekend scenarios
        start = datetime(2025, 1, 3, 23, 0, 0, tzinfo=EST)  # Friday night
        for day_offset in range(14):
            from datetime import timedelta
            ref = start + timedelta(days=day_offset)
            result = suggest_posting_time(reference=ref)
            assert result.weekday() < 5, f"Got weekend day {result.strftime('%A')} for ref {ref}"

    def test_suggested_time_is_future(self):
        now = datetime(2025, 1, 6, 10, 0, 0, tzinfo=EST)  # Monday 10 AM
        result = suggest_posting_time(reference=now)
        assert result > now

    def test_primary_window_tue_thu(self):
        # Tuesday 6 AM — should suggest 9 AM same day (primary window)
        tuesday_morning = datetime(2025, 1, 7, 6, 0, 0, tzinfo=EST)
        result = suggest_posting_time(reference=tuesday_morning)
        assert result.weekday() in [1, 2, 3]  # Tue-Thu preferred
        assert 8 <= result.hour <= 10

    def test_result_has_timezone(self):
        result = suggest_posting_time()
        assert result.tzinfo is not None


class TestFormatPostingTime:
    def test_includes_day_name(self):
        dt = datetime(2025, 1, 7, 9, 0, 0, tzinfo=EST)
        formatted = format_posting_time(dt)
        assert "Tuesday" in formatted

    def test_includes_am_pm(self):
        dt = datetime(2025, 1, 7, 9, 0, 0, tzinfo=EST)
        formatted = format_posting_time(dt)
        assert "AM" in formatted or "PM" in formatted
