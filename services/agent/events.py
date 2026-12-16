"""Durable per-trip agent events for polling / SSE replay (TW 4.0 M1.8 start)."""
from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from typing import Any, AsyncIterator

from services import clock, store
from services.errors import TripWiseError

SCHEMA_VERSION = "1.0"
DEFAULT_EVENT_RETENTION = 500


def retention_limit() -> int:
    try:
        return max(1, int(os.environ.get("TRIPWISE_AGENT_EVENT_RETENTION", str(DEFAULT_EVENT_RETENTION))))
    except (TypeError, ValueError):
        return DEFAULT_EVENT_RETENTION


def _row_to_event(row: Any) -> dict[str, Any]:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "eventId": row["id"],
        "tripId": row["trip_id"],
        "seq": int(row["seq"]),
        "type": row["type"],
        "ts": row["created_at"],
        "payload": json.loads(row["payload_json"] or "{}"),
    }


def append_event(trip_id: str, event_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    now = clock.iso()
    event_id = "evt_" + uuid.uuid4().hex[:20]
    with store.tx() as conn:
        row = conn.execute("SELECT COALESCE(MAX(seq),0) AS m FROM agent_events WHERE trip_id=?", (trip_id,)).fetchone()
        seq = int(row["m"] or 0) + 1
        conn.execute(
            "INSERT INTO agent_events(id, trip_id, seq, type, payload_json, created_at) VALUES(?,?,?,?,?,?)",
            (event_id, trip_id, seq, event_type, json.dumps(payload or {}, ensure_ascii=False), now),
        )
        keep = retention_limit()
        if seq > keep:
            conn.execute("DELETE FROM agent_events WHERE trip_id=? AND seq <= ?", (trip_id, seq - keep))
        row = conn.execute("SELECT * FROM agent_events WHERE id=?", (event_id,)).fetchone()
    return _row_to_event(row)


def prune_events(trip_id: str | None = None, keep: int | None = None) -> int:
    """Retention sweep: keep the newest `keep` events per trip (latest seq stays monotonic)."""
    store.init_db()
    limit = max(1, int(keep if keep is not None else retention_limit()))
    conn = store.connect()
    try:
        if trip_id:
            trip_ids = [trip_id]
        else:
            trip_ids = [r["trip_id"] for r in conn.execute(
                "SELECT DISTINCT trip_id FROM agent_events").fetchall()]
    finally:
        conn.close()
    removed = 0
    for tid in trip_ids:
        with store.tx() as conn:
            row = conn.execute("SELECT COALESCE(MAX(seq),0) AS m FROM agent_events WHERE trip_id=?", (tid,)).fetchone()
            max_seq = int(row["m"] or 0)
            if max_seq <= limit:
                continue
            cur = conn.execute("DELETE FROM agent_events WHERE trip_id=? AND seq <= ?", (tid, max_seq - limit))
            removed += int(cur.rowcount or 0)
    return removed


def list_events(trip_id: str, after_seq: int = 0, limit: int = 100) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    try:
        after = max(0, int(after_seq))
    except (TypeError, ValueError) as exc:
        raise TripWiseError("afterSeq must be a number", code="invalid_request", status_code=422) from exc
    limit = max(1, min(500, int(limit or 100)))
    conn = store.connect()
    try:
        rows = conn.execute(
            "SELECT * FROM agent_events WHERE trip_id=? AND seq>? ORDER BY seq ASC LIMIT ?",
            (trip_id, after, limit),
        ).fetchall()
        latest = conn.execute("SELECT COALESCE(MAX(seq),0) AS m FROM agent_events WHERE trip_id=?", (trip_id,)).fetchone()
    finally:
        conn.close()
    return {
        "schemaVersion": SCHEMA_VERSION,
        "tripId": trip_id,
        "events": [_row_to_event(r) for r in rows],
        "latestSeq": int(latest["m"] or 0),
        "hasMore": len(rows) == limit,
    }


def clear_events(trip_id: str) -> None:
    with store.tx() as conn:
        conn.execute("DELETE FROM agent_events WHERE trip_id=?", (trip_id,))


def format_sse(event: dict[str, Any]) -> str:
    """Format one persisted event as an SSE frame with id/data/event lines."""
    return (
        f"id: {event['seq']}\n"
        f"event: {event['type']}\n"
        f"data: {json.dumps(event, ensure_ascii=False, separators=(',', ':'))}\n\n"
    )


async def stream_events(trip_id: str, *, after_seq: int = 0, poll_seconds: float = 0.5,
                        heartbeat_seconds: float = 15.0,
                        max_seconds: float | None = None,
                        request: Any = None) -> AsyncIterator[str]:
    """Yield SSE frames for new per-trip events, with heartbeat and reconnect cursor.

    `request` may be a Starlette Request; when it reports disconnect the stream ends.
    `max_seconds` is used by tests/diagnostics; production streams run until disconnect.
    """
    cursor = max(0, int(after_seq or 0))
    started = time.monotonic()
    last_heartbeat = started
    while True:
        if request is not None:
            try:
                if await request.is_disconnected():
                    break
            except Exception:
                pass
        try:
            batch = list_events(trip_id, after_seq=cursor, limit=100)
        except TripWiseError:
            break
        for ev in batch.get("events") or []:
            cursor = int(ev["seq"])
            yield format_sse(ev)
        now = time.monotonic()
        if max_seconds is not None and (now - started) >= float(max_seconds):
            break
        if heartbeat_seconds and (now - last_heartbeat) >= float(heartbeat_seconds):
            yield ": keepalive\n\n"
            last_heartbeat = now
        await asyncio.sleep(max(0.05, float(poll_seconds)))
