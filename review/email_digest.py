"""
Daily email digest — sends a summary of today's draft posts to reviewers.
"""

import json
import logging
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

from config import settings
from database import models as db

logger = logging.getLogger(__name__)


def _build_html(drafts: list) -> str:
    tz = settings.TIMEZONE
    today = datetime.now(tz).strftime("%A, %B %d, %Y")

    if not drafts:
        return f"""
        <html><body>
        <h2>Exordiom LinkedIn Agent — {today}</h2>
        <p>No new draft posts were generated today.</p>
        </body></html>
        """

    rows = ""
    for row in drafts:
        d = dict(row)
        hashtags = ", ".join(json.loads(d.get("hashtags") or "[]"))
        theme_tags = ", ".join(json.loads(d.get("theme_tags") or "[]"))
        text_preview = (d.get("post_text") or "")[:400].replace("\n", "<br>")
        rows += f"""
        <div style="border:1px solid #ddd; border-radius:8px; padding:16px; margin-bottom:20px; background:#fafafa;">
          <h3 style="color:#0077b5; margin:0 0 8px">Draft #{d['id']} — Variation {d['variation']}</h3>
          <p style="font-size:11px; color:#666; margin:0 0 12px">
            Themes: {theme_tags or "—"} &nbsp;|&nbsp;
            Suggested: {d.get('suggested_time','')[:16] or '—'} &nbsp;|&nbsp;
            Hashtags: {hashtags or "—"}
          </p>
          <div style="background:white; border-left:4px solid #0077b5; padding:12px; font-family:Georgia,serif;">
            {text_preview}{"..." if len(d.get("post_text",""))>400 else ""}
          </div>
          <p style="margin-top:10px; font-size:12px; color:#888;">
            <strong>Image prompt:</strong> {d.get('image_prompt','—')}
          </p>
          <p style="margin-top:6px; font-size:12px; color:#888;">
            <strong>Source:</strong> <a href="{d.get('source_url','#')}">{d.get('source_url','—')[:80]}</a>
          </p>
        </div>
        """

    return f"""
    <html>
    <body style="font-family:Arial,sans-serif; max-width:700px; margin:0 auto; padding:20px; color:#333;">
      <h1 style="color:#0077b5;">Exordiom LinkedIn Agent</h1>
      <h2 style="color:#555; font-weight:normal;">Daily Draft Review — {today}</h2>
      <p>You have <strong>{len(drafts)}</strong> new post draft(s) awaiting review.</p>
      <p style="font-size:13px; color:#888;">
        Run <code>agent review</code> to review drafts in the CLI, or review them below:
      </p>
      <hr>
      {rows}
      <hr>
      <p style="font-size:12px; color:#aaa;">
        Exordiom LinkedIn Posting Agent &nbsp;•&nbsp;
        <a href="https://exordiom.com">exordiom.com</a>
      </p>
    </body>
    </html>
    """


def send_digest(dry_run: bool = False) -> bool:
    """Send the daily digest email. Returns True on success."""
    if not all([settings.SMTP_USERNAME, settings.SMTP_PASSWORD, settings.EMAIL_RECIPIENTS]):
        logger.warning("Email config incomplete — skipping digest")
        return False

    drafts = db.get_drafts(status="draft", days=1)
    if not drafts:
        logger.info("No drafts today — skipping digest email")
        return True

    today = datetime.now(settings.TIMEZONE).strftime("%B %d, %Y")
    subject = f"Exordiom LinkedIn Agent — {len(drafts)} Draft(s) Ready for Review ({today})"

    html = _build_html(drafts)

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = ", ".join(settings.EMAIL_RECIPIENTS)
    msg.attach(MIMEText(html, "html"))

    if dry_run:
        logger.info("[DRY RUN] Would send digest to: %s", settings.EMAIL_RECIPIENTS)
        logger.info("[DRY RUN] Subject: %s", subject)
        return True

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.sendmail(
                settings.SMTP_USERNAME,
                settings.EMAIL_RECIPIENTS,
                msg.as_string(),
            )
        logger.info("Digest sent to %s", settings.EMAIL_RECIPIENTS)
        return True
    except smtplib.SMTPException as exc:
        logger.error("Failed to send digest email: %s", exc)
        return False
