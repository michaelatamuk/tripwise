"""Injectable clock helpers (testable time + demo override)."""
from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional


def now() -> datetime:
    """Return current UTC time; TRIPWISE_FAKE_NOW freezes it for tests/demo."""
    raw = os.environ.get("TRIPWISE_FAKE_NOW", "").strip()
    if raw:
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def iso(dt: Optional[datetime] = None) -> str:
    dt = dt or now()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def today() -> date:
    return now().date()


def parse_iso(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def parse_hhmm(value: str) -> int:
    """HH:MM -> minutes since midnight; raises ValueError if malformed."""
    parts = str(value).strip().split(":")
    if len(parts) != 2:
        raise ValueError("time must be HH:MM")
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ValueError("time out of range")
    return h * 60 + m


def next_saturday_trip_start(today_date: Optional[date] = None, min_days: int = 5) -> date:
    """First Saturday at least `min_days` ahead (keeps trip within 15-day window
    and anchors Day 3 on Monday for the curated closed-hours fixture)."""
    d = today_date or today()
    target = d + timedelta(days=min_days)
    # weekday(): Monday=0 .. Saturday=5
    delta = (5 - target.weekday()) % 7
    return target + timedelta(days=delta)
