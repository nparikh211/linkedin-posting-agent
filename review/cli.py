"""
CLI review interface — entry point: `agent <command>`

Commands:
  review                    Show today's draft posts
  approve <id>              Approve a draft
  edit <id>                 Open draft in $EDITOR for tweaks
  reject <id> --reason "…" Reject with a reason
  history                   Show last 30 days of posts
  stats                     Show posting statistics
  ready                     Show all approved posts formatted for copy-paste
  dry-run                   Run the full pipeline without saving/sending
"""

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from typing import Optional

import click
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from config import settings
from database import models as db
from database.models import update_draft_status, get_draft_by_id
from review.scheduler import format_posting_time

console = Console()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _format_post_panel(row: dict, show_full: bool = False) -> Panel:
    theme_tags = ", ".join(json.loads(row.get("theme_tags") or "[]")) or "—"
    hashtags = " ".join(json.loads(row.get("hashtags") or "[]")) or "—"
    suggested = row.get("suggested_time", "") or ""
    status_colour = {
        "draft": "yellow", "approved": "green",
        "rejected": "red", "posted": "blue",
    }.get(row.get("status", "draft"), "white")

    text_display = row.get("post_text", "")
    if not show_full and len(text_display) > 500:
        text_display = text_display[:500] + "\n…[dim](truncated — use `agent review` for full text)[/dim]"

    content = (
        f"[bold]Status:[/bold] [{status_colour}]{row.get('status','').upper()}[/{status_colour}]\n"
        f"[bold]Variation:[/bold] {row.get('variation','')}\n"
        f"[bold]Themes:[/bold] {theme_tags}\n"
        f"[bold]Suggested time:[/bold] {suggested[:19] or '—'}\n"
        f"[bold]Source:[/bold] {(row.get('source_url') or '—')[:80]}\n\n"
        f"[bold cyan]── Post Text ──[/bold cyan]\n"
        f"{text_display}\n\n"
        f"[bold]Hashtags:[/bold] {hashtags}\n"
        f"[bold]Image prompt:[/bold] {row.get('image_prompt','') or '—'}"
    )
    if row.get("rejection_reason"):
        content += f"\n[bold red]Rejection reason:[/bold red] {row['rejection_reason']}"

    return Panel(
        content,
        title=f"[bold]Draft #{row['id']}[/bold]",
        border_style=status_colour,
    )


@click.group()
def cli():
    """Exordiom LinkedIn Posting Agent — review and manage post drafts."""
    db.init_db()


# ── Commands ──────────────────────────────────────────────────────────────────

@cli.command()
@click.option("--all", "show_all", is_flag=True, help="Show all statuses, not just drafts")
def review(show_all: bool):
    """Show today's draft posts awaiting review."""
    status = None if show_all else "draft"
    rows = db.get_drafts(status=status, days=1)

    if not rows:
        console.print(
            "[yellow]No drafts found for today.[/yellow] "
            "Run [bold]agent dry-run[/bold] to test or wait for the 5:30 AM generation run."
        )
        return

    console.print(f"\n[bold]Found {len(rows)} draft(s)[/bold]\n")
    for row in rows:
        console.print(_format_post_panel(dict(row), show_full=True))
        console.print()


@cli.command()
@click.argument("draft_id", type=int)
@click.option("--notes", default="", help="Optional reviewer notes")
def approve(draft_id: int, notes: str):
    """Approve a draft post for scheduling."""
    row = get_draft_by_id(draft_id)
    if not row:
        console.print(f"[red]Draft #{draft_id} not found.[/red]")
        sys.exit(1)

    update_draft_status(draft_id, "approved", notes=notes)
    console.print(f"[green]✓ Draft #{draft_id} approved![/green]")
    if notes:
        console.print(f"  Notes: {notes}")

    # Show copy-ready version
    _print_ready(dict(row))


def _print_ready(row: dict):
    console.print(Panel(
        row.get("post_text", ""),
        title="[bold green]Ready to Post[/bold green]",
        border_style="green",
    ))
    hashtags = " ".join(json.loads(row.get("hashtags") or "[]"))
    if hashtags:
        console.print(f"[dim]Hashtags:[/dim] {hashtags}")
    img = row.get("image_prompt")
    if img:
        console.print(f"[dim]Image prompt:[/dim] {img}")
    suggested = row.get("suggested_time", "")
    if suggested:
        console.print(f"[dim]Post at:[/dim] {suggested[:19]}")


@cli.command()
@click.argument("draft_id", type=int)
def edit(draft_id: int):
    """Open a draft in $EDITOR for manual editing."""
    row = get_draft_by_id(draft_id)
    if not row:
        console.print(f"[red]Draft #{draft_id} not found.[/red]")
        sys.exit(1)

    editor = os.environ.get("EDITOR", "nano")
    post_text = row["post_text"]

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False, prefix=f"draft_{draft_id}_"
    ) as f:
        f.write(post_text)
        tmp_path = f.name

    try:
        subprocess.run([editor, tmp_path], check=True)
        with open(tmp_path) as f:
            new_text = f.read().strip()
    finally:
        os.unlink(tmp_path)

    if new_text == post_text:
        console.print("[dim]No changes made.[/dim]")
        return

    # Save edited text
    with db.get_conn() as conn:
        conn.execute(
            "UPDATE draft_posts SET post_text=?, updated_at=? WHERE id=?",
            (new_text, db._now_iso(), draft_id),
        )
    console.print(f"[green]✓ Draft #{draft_id} updated.[/green]")


@cli.command()
@click.argument("draft_id", type=int)
@click.option("--reason", required=True, help="Reason for rejection (stored for learning)")
def reject(draft_id: int, reason: str):
    """Reject a draft with a reason."""
    row = get_draft_by_id(draft_id)
    if not row:
        console.print(f"[red]Draft #{draft_id} not found.[/red]")
        sys.exit(1)

    update_draft_status(draft_id, "rejected", rejection_reason=reason)
    console.print(f"[yellow]✗ Draft #{draft_id} rejected.[/yellow]")
    console.print(f"  Reason: {reason}")


@cli.command()
@click.option("--days", default=30, help="How many days back to show")
def history(days: int):
    """Show posting history for the last N days."""
    rows = db.get_drafts(days=days)

    if not rows:
        console.print("[dim]No posts found in history.[/dim]")
        return

    table = Table(
        "ID", "Var", "Status", "Themes", "Created", "Source",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
    )

    status_style = {
        "draft": "yellow", "approved": "green",
        "rejected": "red", "posted": "blue",
    }

    for row in rows:
        d = dict(row)
        themes = ", ".join(json.loads(d.get("theme_tags") or "[]"))[:30] or "—"
        created = (d.get("created_at") or "")[:16]
        source = (d.get("source_url") or "—")[:40]
        st = d.get("status", "draft")
        table.add_row(
            str(d["id"]),
            d.get("variation", ""),
            Text(st.upper(), style=status_style.get(st, "white")),
            themes,
            created,
            source,
        )

    console.print(f"\n[bold]Post History — last {days} days[/bold]")
    console.print(table)


@cli.command()
def stats():
    """Show posting statistics and theme distribution."""
    data = db.get_stats(days=30)

    console.print("\n[bold cyan]Exordiom LinkedIn Agent — 30-Day Stats[/bold cyan]\n")

    # Status breakdown
    table = Table("Metric", "Value", box=box.SIMPLE, show_header=False)
    table.add_row("Total drafts", str(data["total_drafts"]))
    for status, count in sorted(data["by_status"].items()):
        table.add_row(f"  {status.capitalize()}", str(count))
    table.add_row("Approval rate", f"{data['approval_rate_pct']}%")
    console.print(table)

    # Theme distribution
    if data["theme_distribution"]:
        console.print("\n[bold]Theme Distribution (approved posts):[/bold]")
        theme_table = Table("Theme", "Count", box=box.SIMPLE)
        for theme, count in sorted(
            data["theme_distribution"].items(), key=lambda x: -x[1]
        ):
            theme_table.add_row(theme.replace("_", " ").title(), str(count))
        console.print(theme_table)


@cli.command()
def ready():
    """Show all approved posts formatted for copy-paste."""
    rows = db.get_drafts(status="approved", days=30)

    if not rows:
        console.print("[dim]No approved posts waiting to be posted.[/dim]")
        return

    console.print(f"\n[bold green]{len(rows)} approved post(s) ready:[/bold green]\n")
    for row in rows:
        _print_ready(dict(row))
        console.print()


@cli.command("dry-run")
def dry_run():
    """Run the full pipeline (sourcing → generation) without saving to DB."""
    console.print("[bold yellow]── DRY RUN MODE ──[/bold yellow]")
    console.print("Running sourcing pipeline…\n")

    from sourcing.reddit_scraper import scrape_reddit
    from sourcing.hackernews_scraper import scrape_hackernews
    from sourcing.news_scraper import scrape_news
    from sourcing.google_trends import scrape_google_trends
    from sourcing.scorer import score_and_rank, apply_theme_rotation
    from generation.post_generator import generate_posts_for_content

    all_items = []
    for scraper, name in [
        (scrape_hackernews, "Hacker News"),
        (scrape_reddit, "Reddit"),
        (scrape_news, "News"),
        (scrape_google_trends, "Google Trends"),
    ]:
        console.print(f"  Scraping {name}…", end=" ")
        try:
            items = scraper()
            console.print(f"[green]{len(items)} items[/green]")
            all_items.extend(items)
        except Exception as exc:
            console.print(f"[red]failed: {exc}[/red]")

    ranked = score_and_rank(all_items)
    top = apply_theme_rotation(ranked, recent_theme_ids=[], top_n=settings.TOP_CONTENT_COUNT)

    console.print(f"\n[bold]Top {len(top)} content items selected:[/bold]")
    for i, item in enumerate(top, 1):
        console.print(
            f"  {i}. [{item.get('source','')}] {item.get('title','')[:80]} "
            f"(score={item.get('final_score',0):.1f})"
        )

    console.print("\n[bold]Generating posts (dry run — not saving)…[/bold]\n")
    for item in top:
        generate_posts_for_content(item, content_id=0, dry_run=True)

    console.print("\n[bold green]✓ Dry run complete.[/bold green]")


if __name__ == "__main__":
    cli()
