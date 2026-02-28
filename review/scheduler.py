"""
Posting time optimizer — suggests the best LinkedIn posting window.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config.settings import OPTIMAL_POST_WINDOWS, TIMEZONE


def suggest_posting_time(reference: datetime | None = None) -> datetime:
    """
    Return the next optimal LinkedIn posting datetime in EST.
    Primary: Tue-Thu 8-10 AM EST
    Secondary: Mon-Fri 11 AM-1 PM EST
    Never suggests weekends.
    """
    tz = TIMEZONE
    now = reference or datetime.now(tz)

    # Try next 7 days to find a slot
    for day_offset in range(7):
        candidate_date = (now + timedelta(days=day_offset)).date()
        weekday = candidate_date.weekday()  # 0=Mon … 6=Sun

        if weekday >= 5:  # Skip weekends
            continue

        primary = OPTIMAL_POST_WINDOWS["primary"]
        secondary = OPTIMAL_POST_WINDOWS["secondary"]

        if weekday in primary["days"]:
            hour_start, hour_end = primary["hours"]
        elif weekday in secondary["days"]:
            hour_start, hour_end = secondary["hours"]
        else:
            continue

        # Pick middle of window
        mid_hour = (hour_start + hour_end) // 2
        candidate = datetime(
            candidate_date.year,
            candidate_date.month,
            candidate_date.day,
            mid_hour,
            0,
            0,
            tzinfo=tz,
        )

        if candidate > now:
            return candidate

    # Fallback: next Tuesday 9 AM
    days_until_tuesday = (1 - now.weekday()) % 7 or 7
    fallback = now + timedelta(days=days_until_tuesday)
    return fallback.replace(hour=9, minute=0, second=0, microsecond=0)


def format_posting_time(dt: datetime) -> str:
    day_name = dt.strftime("%A")
    return dt.strftime(f"{day_name} %I:%M %p %Z")
