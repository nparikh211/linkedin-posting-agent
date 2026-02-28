# Exordiom LinkedIn Posting Agent

A fully automated LinkedIn content pipeline for Exordiom — an offshore staffing firm specialising in talent from the Philippines and India.

The agent runs daily, scrapes trending content from across the web, scores and ranks it for relevance, generates draft LinkedIn posts via Claude AI, and delivers them to a human reviewer before anything ever gets posted.

---

## Architecture Overview

```
5:00 AM EST  → Sourcing pipeline   (Reddit, HN, News, Twitter, Google Trends)
5:30 AM EST  → Generation pipeline (Claude API → 2 post variations per topic)
6:00 AM EST  → Email digest        (daily review summary sent to your inbox)
Any time     → CLI review          (approve / edit / reject drafts)
```

---

## Quick Start

### 1. Clone & Install

```bash
git clone <repo-url>
cd linkedin-posting-agent
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .               # registers the `agent` CLI command
```

### 2. Configure

```bash
cp config/.env.example config/.env
# Edit config/.env with your API keys
```

**Required keys:**
| Variable | Where to get it |
|---|---|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | [reddit.com/prefs/apps](https://www.reddit.com/prefs/apps) |
| `NEWS_API_KEY` | [newsapi.org](https://newsapi.org) (free tier: 100 req/day) |

**Optional keys (graceful fallback if missing):**
- `TWITTER_BEARER_TOKEN` — Twitter v2 API
- `SMTP_*` / `EMAIL_*` — for email digest
- `LINKEDIN_*` — future auto-posting hook

### 3. Initialise Database

```bash
python main.py setup
```

### 4. Test with a Dry Run

```bash
agent dry-run
# or
python main.py all --dry-run
```

### 5. Run the Scheduler (APScheduler)

```bash
python main.py schedule
```

Or use system cron (recommended for production):

```bash
python main.py crontab   # prints the crontab entries to add
crontab -e               # add the printed entries
```

---

## CLI Reference

```bash
agent review              # Show today's drafts
agent approve <id>        # Approve a draft (prints copy-ready version)
agent edit <id>           # Open draft in $EDITOR for tweaks
agent reject <id> --reason "reason"   # Reject with feedback
agent history             # Last 30 days of all posts
agent stats               # Posting frequency, themes, approval rate
agent ready               # Show all approved posts ready to copy-paste
agent dry-run             # Full pipeline without saving/sending
```

---

## Project Structure

```
linkedin-posting-agent/
├── config/
│   ├── .env.example        # Copy to .env and fill in keys
│   ├── settings.py         # Centralised settings (reads from .env)
│   └── themes.py           # Content themes, keywords, hashtags
├── sourcing/
│   ├── pipeline.py         # Orchestrates all scrapers
│   ├── reddit_scraper.py   # PRAW — r/startups, r/SaaS, etc.
│   ├── hackernews_scraper.py  # Firebase REST API (no key needed)
│   ├── news_scraper.py     # NewsAPI.org + RSS fallbacks
│   ├── twitter_scraper.py  # Twitter v2 Search API
│   ├── google_trends.py    # pytrends daily interest data
│   └── scorer.py           # Recency × Engagement × Relevance × Trust
├── generation/
│   ├── post_generator.py   # Claude API — 2 variations per topic
│   ├── templates.py        # System prompt + generation prompt
│   └── rules.py            # Guardrails: word count, no competitors, etc.
├── review/
│   ├── cli.py              # Rich CLI — approve/edit/reject/history/stats
│   ├── email_digest.py     # Daily HTML email digest
│   └── scheduler.py        # Posting time optimizer (Tue-Thu 8-10 AM EST)
├── database/
│   └── models.py           # SQLite — sourced_content, draft_posts, metrics
├── tests/
│   ├── test_scorer.py
│   ├── test_generation_rules.py
│   ├── test_database.py
│   └── test_scheduler.py
├── logs/                   # Auto-created; gitignored
├── data/                   # Auto-created; SQLite DB lives here
├── main.py                 # Entry point & APScheduler daemon
├── setup.py                # Registers `agent` CLI command
└── requirements.txt
```

---

## Content Sourcing

The pipeline pulls from 5 sources daily and scores every item across 4 dimensions:

| Dimension | Max Points | Description |
|---|---|---|
| Recency | 25 | Linear decay — content <6 hrs old scores highest |
| Engagement | 35 | Upvotes/likes/shares normalised per-source |
| Relevance | 30 | Keyword match to Exordiom's 6 content themes |
| Source trust | 10 | HN > Reddit > NewsAPI > Twitter > RSS |

**Top 5 items** are selected daily with **theme rotation** — same-theme posts from the last 3 days are penalised to keep content varied.

---

## Content Themes

| Priority | Theme | Examples |
|---|---|---|
| 1 | Offshore Staffing & Global Hiring | staff augmentation, Philippines talent |
| 2 | AI & Automation | AI agents, AI CoE, LLMs |
| 3 | Future of Work & Remote Teams | async, distributed teams |
| 4 | Cost Optimization & Scaling | runway, burn rate, lean ops |
| 5 | SaaS Industry News | funding, PLG, ARR growth |
| 6 | Hiring Challenges | talent shortage, time-to-hire |

---

## Post Generation

For each selected topic, Claude generates **2 post variations**:

- **Variation A** — Thought leadership: Exordiom's expert take on the trend
- **Variation B** — Story-driven: anecdote, anonymised client win, or real-world example

Every post is validated against guardrails:
- 150-300 words (LinkedIn sweet spot)
- 3-5 hashtags max
- No competitor name-dropping
- Percentage stats flagged for source verification

---

## Review Workflow

```
Draft created → agent review → [approve|edit|reject]
                                    ↓
                              Approved post
                                    ↓
                       agent ready  → copy-paste to LinkedIn
```

Approved posts display a copy-ready formatted version with:
- Full post text
- Hashtags
- Image generation prompt
- Optimal posting time (Tue-Thu 8-10 AM EST)

---

## Running Tests

```bash
pytest
```

---

## Environment Variables Reference

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Required for post generation |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` | Claude model to use |
| `REDDIT_CLIENT_ID` | — | Reddit API app ID |
| `REDDIT_CLIENT_SECRET` | — | Reddit API secret |
| `REDDIT_USER_AGENT` | `ExordiomAgent/1.0` | Reddit user agent string |
| `TWITTER_BEARER_TOKEN` | — | Twitter v2 bearer token |
| `NEWS_API_KEY` | — | NewsAPI.org key |
| `SMTP_HOST` | `smtp.gmail.com` | Email server |
| `SMTP_PORT` | `587` | Email port |
| `SMTP_USERNAME` | — | Email username |
| `SMTP_PASSWORD` | — | Gmail app password |
| `EMAIL_RECIPIENTS` | — | Comma-separated recipient list |
| `SOURCING_HOUR` | `5` | Sourcing cron hour (EST) |
| `SOURCING_MINUTE` | `0` | Sourcing cron minute |
| `GENERATION_HOUR` | `5` | Generation cron hour (EST) |
| `GENERATION_MINUTE` | `30` | Generation cron minute |
| `NOTIFICATION_HOUR` | `6` | Notification cron hour (EST) |
| `NOTIFICATION_MINUTE` | `0` | Notification cron minute |
| `DATABASE_PATH` | `./data/linkedin_agent.db` | SQLite DB path |
| `TOP_CONTENT_COUNT` | `5` | Items to select per day |
| `DRY_RUN` | `false` | Skip saving/sending |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `TIMEZONE` | `America/New_York` | Scheduler timezone |

---

## Future: Auto-Posting Hook

The LinkedIn posting integration hook is built but not activated. To enable auto-posting later:

1. Set `LINKEDIN_ACCESS_TOKEN` in `.env`
2. In `review/cli.py`, the `approve` command can be extended to call the LinkedIn Share API after approval

---

## Bonus Features Implemented

- **Theme rotation** — 3-day cooldown prevents same-theme posts running back-to-back
- **A/B tracking** — variation (A/B) stored per draft; `agent stats` shows distribution
- **Rejection learning** — rejection reasons stored in DB for review and prompt tuning
- **Weekly report** — run `python main.py all` on a Monday to generate the weekly digest
- **Dry run mode** — `agent dry-run` runs the full pipeline without touching the DB
