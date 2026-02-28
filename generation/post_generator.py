"""
Post generation module — calls the Anthropic Claude API to generate
LinkedIn post drafts for each selected content item.
"""

import json
import logging
import time
from datetime import datetime
from typing import Any

import anthropic

from config import settings
from config.themes import THEME_MAP
from database import models as db
from generation.templates import COMPANY_SYSTEM_PROMPT, POST_GENERATION_PROMPT
from generation.rules import validate_post, sanitise_hashtags
from review.scheduler import suggest_posting_time

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_RETRY_DELAYS = [2, 4, 8]


def _build_client() -> anthropic.Anthropic | None:
    if not settings.ANTHROPIC_API_KEY:
        logger.error("ANTHROPIC_API_KEY not set — cannot generate posts")
        return None
    return anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


def _call_claude(client: anthropic.Anthropic, user_prompt: str) -> str:
    """Call Claude with retry logic. Returns raw text response."""
    for attempt, delay in enumerate(_RETRY_DELAYS, start=1):
        try:
            msg = client.messages.create(
                model=settings.CLAUDE_MODEL,
                max_tokens=2048,
                system=COMPANY_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            return msg.content[0].text
        except anthropic.RateLimitError:
            logger.warning("Claude rate limit — waiting %ds (attempt %d)", delay, attempt)
            time.sleep(delay)
        except anthropic.APIError as exc:
            logger.error("Claude API error: %s", exc)
            if attempt == len(_RETRY_DELAYS):
                raise
            time.sleep(delay)
    raise RuntimeError("Claude API failed after all retries")


def _parse_response(raw: str) -> dict | None:
    """Parse Claude's JSON response, stripping any accidental markdown fences."""
    raw = raw.strip()
    # Strip markdown fences if Claude added them anyway
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw)
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse Claude JSON: %s\nRaw: %.500s", exc, raw)
        return None


import re  # noqa: E402 (placed here to avoid circular at module level)


def generate_posts_for_content(
    content_item: dict[str, Any],
    content_id: int,
    dry_run: bool = False,
) -> list[int]:
    """
    Generate variation A and B posts for a single content item.
    Stores drafts in the DB unless dry_run=True.
    Returns list of inserted draft IDs (empty on dry run or failure).
    """
    client = _build_client()
    if client is None:
        return []

    theme_names = [
        THEME_MAP[t].name
        for t in content_item.get("theme_tags", [])
        if t in THEME_MAP
    ]

    prompt = POST_GENERATION_PROMPT.format(
        title=content_item.get("title", ""),
        source=content_item.get("source", ""),
        url=content_item.get("url", ""),
        body=(content_item.get("body") or "")[:800],
        themes=", ".join(theme_names) or "general",
    )

    logger.info("Generating posts for: %s", content_item.get("title", "")[:80])

    raw = _call_claude(client, prompt)
    parsed = _parse_response(raw)
    if parsed is None:
        return []

    draft_ids: list[int] = []

    for var_key, variation_label in [("variation_a", "A"), ("variation_b", "B")]:
        var = parsed.get(var_key, {})
        if not var:
            continue

        post_text = var.get("post_text", "").strip()
        hashtags = sanitise_hashtags(var.get("hashtags", []))
        warnings = validate_post(post_text, hashtags)

        if warnings:
            logger.warning(
                "Post %s warnings for '%s': %s",
                variation_label,
                content_item.get("title", "")[:60],
                warnings,
            )

        suggested_time = suggest_posting_time()

        if dry_run:
            logger.info(
                "[DRY RUN] Would store variation %s:\n%s\n---",
                variation_label,
                post_text[:300],
            )
            continue

        draft_id = db.insert_draft_post(
            content_id=content_id,
            variation=variation_label,
            post_text=post_text,
            hook=var.get("hook", ""),
            cta=var.get("cta", ""),
            hashtags=hashtags,
            image_prompt=var.get("image_prompt", ""),
            suggested_time=suggested_time.isoformat() if suggested_time else "",
            theme_tags=content_item.get("theme_tags", []),
            source_url=content_item.get("url", ""),
        )
        draft_ids.append(draft_id)
        logger.info("Stored draft %d (variation %s)", draft_id, variation_label)

    return draft_ids


def run_generation(dry_run: bool = False) -> dict[str, Any]:
    """
    Main generation pipeline:
      1. Fetch today's top sourced content
      2. Generate posts for each
      3. Return summary
    """
    started = db._now_iso()
    top_items = db.get_today_sourced(limit=settings.TOP_CONTENT_COUNT)

    if not top_items:
        logger.warning("No sourced content found for today — skipping generation")
        summary = {"items_processed": 0, "drafts_created": 0}
        db.log_run("generation", "partial", summary, started_at=started)
        return summary

    total_drafts = 0
    for row in top_items:
        item_dict = dict(row)
        # Parse JSON fields
        import json as _json
        item_dict["theme_tags"] = _json.loads(item_dict.get("theme_tags") or "[]")

        draft_ids = generate_posts_for_content(
            content_item=item_dict,
            content_id=item_dict["id"],
            dry_run=dry_run,
        )
        total_drafts += len(draft_ids)

    summary = {
        "items_processed": len(top_items),
        "drafts_created": total_drafts,
        "dry_run": dry_run,
    }
    if not dry_run:
        db.log_run("generation", "success", summary, started_at=started)
    logger.info("Generation complete: %s", summary)
    return summary
