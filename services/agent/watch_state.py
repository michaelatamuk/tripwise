"""TW 4.0 M3.3 per-trip watch state, cooldowns and dedupe helpers."""
from __future__ import annotations

import json
import os
from datetime import timedelta
from typing import Any

from services import clock, store

SCHEMA_VERSION = "1.0"
DEFAULT_COOLDOWN_SECONDS = 6 * 3600


def cooldown_seconds() -> int:
    try:
        return max(0, int(os.environ.get("TRIPWISE_AGENT_WATCH_COOLDOWN_SEC", str(DEFAULT_COOLDOWN_SECONDS))))
    except (TypeError, ValueError):
        return DEFAULT_COOLDOWN_SECONDS


def get_watch_state(trip_id: str, watch_key: str) -> dict[str, Any] | None:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute(
            "SELECT * FROM agent_watch_state WHERE trip_id=? AND watch_key=?", (trip_id, watch_key)
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    try:
        last_value = json.loads(row["last_value_json"] or "{}")
    except Exception:
        last_value = {}
    return {
        "tripId": row["trip_id"],
        "watchKey": row["watch_key"],
        "lastCheckedAt": row["last_checked_at"],
        "lastValue": last_value,
        "lastNotifiedAt": row["last_notified_at"],
        "cooldownUntil": row["cooldown_until"],
    }


def cooldown_remaining(trip_id: str, watch_key: str, now: Any | None = None) -> str | None:
    """Return cooldown_until ISO when the watch is cooling down, else None."""
    state = get_watch_state(trip_id, watch_key)
    if not state or not state.get("cooldownUntil"):
        return None
    try:
        until = clock.parse_iso(state["cooldownUntil"])
        current = clock.parse_iso(clock.iso(now)) if now is not None else clock.now()
    except Exception:
        return None
    return state["cooldownUntil"] if until > current else None


def upsert_watch_state(trip_id: str, watch_key: str, *, last_checked_at: str | None = None,
                       last_value: dict[str, Any] | None = None,
                       last_notified_at: str | None = None,
                       cooldown_until: str | None = None) -> dict[str, Any]:
    store.init_db()
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO agent_watch_state(trip_id, watch_key, last_checked_at, last_value_json, "
            "last_notified_at, cooldown_until) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(trip_id, watch_key) DO UPDATE SET "
            "last_checked_at=COALESCE(excluded.last_checked_at, agent_watch_state.last_checked_at), "
            "last_value_json=excluded.last_value_json, "
            "last_notified_at=COALESCE(excluded.last_notified_at, agent_watch_state.last_notified_at), "
            "cooldown_until=excluded.cooldown_until",
            (trip_id, watch_key, last_checked_at or now,
             json.dumps(last_value or {}, ensure_ascii=False), last_notified_at, cooldown_until),
        )
    return get_watch_state(trip_id, watch_key) or {}


def start_cooldown(trip_id: str, watch_key: str, *, value: dict[str, Any],
                   cooldown_sec: int | None = None, now: Any | None = None) -> dict[str, Any]:
    now_dt = clock.parse_iso(clock.iso(now)) if now is not None else clock.now()
    sec = cooldown_seconds() if cooldown_sec is None else max(0, int(cooldown_sec))
    until = clock.iso(now_dt + timedelta(seconds=sec)) if sec else None
    return upsert_watch_state(
        trip_id, watch_key, last_checked_at=clock.iso(now_dt), last_value=value,
        last_notified_at=clock.iso(now_dt), cooldown_until=until,
    )
