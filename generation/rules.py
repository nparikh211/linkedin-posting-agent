"""
Content guardrails — validate generated posts before storing.
"""

import re

COMPETITOR_NAMES = [
    "toptal", "turing", "andela", "remote.com", "deel", "velocity global",
    "globalization partners", "g-p", "remote", "fiverr", "upwork",
]

MIN_WORDS = 100
MAX_WORDS = 400
MAX_HASHTAGS = 7


class PostValidationError(ValueError):
    pass


def count_words(text: str) -> int:
    return len(re.findall(r"\w+", text))


def count_hashtags(text: str) -> int:
    return len(re.findall(r"#\w+", text))


def validate_post(post_text: str, hashtags: list[str]) -> list[str]:
    """
    Returns a list of warning strings (empty = all good).
    Does NOT raise — caller decides whether to accept/reject.
    """
    warnings: list[str] = []
    text_lower = post_text.lower()

    # Word count
    wc = count_words(post_text)
    if wc < MIN_WORDS:
        warnings.append(f"Post is too short ({wc} words, min {MIN_WORDS})")
    if wc > MAX_WORDS:
        warnings.append(f"Post is too long ({wc} words, max {MAX_WORDS})")

    # Hashtag count
    all_hashtags = hashtags + re.findall(r"#\w+", post_text)
    unique_tags = list(set(all_hashtags))
    if len(unique_tags) > MAX_HASHTAGS:
        warnings.append(f"Too many hashtags ({len(unique_tags)}, max {MAX_HASHTAGS})")

    # Competitor mentions
    for comp in COMPETITOR_NAMES:
        if comp in text_lower:
            warnings.append(f"Possible competitor mention: '{comp}'")

    # Fabricated stat patterns (crude check — look for suspiciously precise numbers
    # not backed by a source)
    if re.search(r"\d{1,3}%", post_text):
        warnings.append(
            "Post contains a percentage — verify it appears in the source material"
        )

    return warnings


def sanitise_hashtags(hashtags: list[str]) -> list[str]:
    """Ensure hashtags are well-formed and unique."""
    seen: set[str] = set()
    result: list[str] = []
    for tag in hashtags:
        tag = tag.strip()
        if not tag.startswith("#"):
            tag = f"#{tag}"
        tag = re.sub(r"[^\w#]", "", tag)
        if tag not in seen and len(tag) > 1:
            seen.add(tag)
            result.append(tag)
    return result[:MAX_HASHTAGS]
