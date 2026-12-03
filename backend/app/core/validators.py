"""Small input validators shared by schemas (names, phones, dates)."""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional

EARLIEST_JOINING_DATE = date(1950, 1, 1)
MAX_JOINING_DAYS_AHEAD = 366


def validate_phone(value: Optional[str]) -> Optional[str]:
    """Optional phone: digits with an optional leading +, 7 to 15 digits (R2-2, G-12)."""
    if value is None or not value.strip():
        return None
    cleaned = value.strip()
    digits = sum(ch.isdigit() for ch in cleaned)
    if not re.fullmatch(r"\+?[0-9\s\-().]+", cleaned) or not 7 <= digits <= 15:
        raise ValueError("Enter a phone number with 7 to 15 digits, e.g. +91 98765 43210")
    return cleaned


def validate_person_name(value: str) -> str:
    """Names must hold letters, not just spaces or digits (E-6)."""
    cleaned = " ".join((value or "").split())
    if len(cleaned) < 2 or not any(ch.isalpha() for ch in cleaned):
        raise ValueError("Enter a name with at least 2 characters, including letters.")
    return cleaned


def validate_joining_date(value: date) -> date:
    """Joining date: not before 1950 and at most a year ahead (E-6)."""
    if value < EARLIEST_JOINING_DATE:
        raise ValueError("Date of joining cannot be before 1950.")
    if value > date.today() + timedelta(days=MAX_JOINING_DAYS_AHEAD):
        raise ValueError("Date of joining cannot be more than a year in the future.")
    return value
