"""
Unit tests for generation/rules.py
"""

import pytest
from generation.rules import validate_post, sanitise_hashtags, count_words, count_hashtags


class TestCountWords:
    def test_simple_sentence(self):
        assert count_words("Hello world this is a test") == 6

    def test_empty_string(self):
        assert count_words("") == 0

    def test_punctuation_does_not_count(self):
        # \w+ splits contractions: "How's" → "How" + "s" → 6 tokens total
        wc = count_words("Hello, world! How's it going?")
        assert wc == 6


class TestCountHashtags:
    def test_counts_hashtags(self):
        assert count_hashtags("#RemoteWork #SaaS #Hiring") == 3

    def test_no_hashtags(self):
        assert count_hashtags("No hashtags here") == 0


class TestValidatePost:
    def _make_post(self, words: int = 200) -> str:
        return " ".join(["word"] * words)

    def test_valid_post_no_warnings(self):
        post = self._make_post(200)
        warnings = validate_post(post, ["#RemoteWork", "#SaaS", "#Hiring"])
        # May warn about stats if present, but should be mostly clean
        assert not any("too short" in w or "too long" in w for w in warnings)

    def test_short_post_warns(self):
        post = self._make_post(50)
        warnings = validate_post(post, [])
        assert any("too short" in w for w in warnings)

    def test_long_post_warns(self):
        post = self._make_post(450)
        warnings = validate_post(post, [])
        assert any("too long" in w for w in warnings)

    def test_competitor_mention_warns(self):
        post = self._make_post(150) + " We're better than Toptal and Turing."
        warnings = validate_post(post, [])
        comp_warnings = [w for w in warnings if "competitor" in w.lower()]
        assert len(comp_warnings) >= 1

    def test_too_many_hashtags_warns(self):
        post = self._make_post(150)
        tags = [f"#Tag{i}" for i in range(10)]
        warnings = validate_post(post, tags)
        assert any("hashtag" in w.lower() for w in warnings)

    def test_percentage_triggers_warning(self):
        post = self._make_post(150) + " We save you 75% on hiring costs."
        warnings = validate_post(post, [])
        assert any("percentage" in w.lower() for w in warnings)


class TestSanitiseHashtags:
    def test_adds_hash_prefix(self):
        result = sanitise_hashtags(["RemoteWork", "SaaS"])
        assert all(t.startswith("#") for t in result)

    def test_deduplicates(self):
        result = sanitise_hashtags(["#SaaS", "#SaaS", "#SaaS"])
        assert len(result) == 1

    def test_caps_at_max(self):
        tags = [f"#Tag{i}" for i in range(20)]
        result = sanitise_hashtags(tags)
        assert len(result) <= 7

    def test_strips_special_chars(self):
        result = sanitise_hashtags(["#Remote Work!", "#AI&Automation"])
        for tag in result:
            assert " " not in tag

    def test_empty_input(self):
        assert sanitise_hashtags([]) == []
