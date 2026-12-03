"""Times in messages people read: one zone, the company's (IST by default).

Lock alerts and notifications mixed UTC and IST, so one alert showed three
different clocks (G-33, G-61). Text meant for people uses company_time().
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone


def company_zone():
    """The company's time zone (COMPANY_TIMEZONE, default Asia/Kolkata)."""
    name = os.getenv("COMPANY_TIMEZONE", "Asia/Kolkata")
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception:
        # No tz database (e.g. Windows without tzdata): fall back to IST.
        return timezone(timedelta(hours=5, minutes=30), "IST")


def company_time(moment: datetime, with_date: bool = True) -> str:
    """e.g. '3 Dec 2026, 18:57 IST' (or '18:57 IST'); naive datetimes count as UTC."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    local = moment.astimezone(company_zone())
    zone = local.tzname() or "IST"
    if with_date:
        return f"{local.day} {local:%b %Y, %H:%M} {zone}"
    return f"{local:%H:%M} {zone}"
