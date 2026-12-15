"""Durable per-trip agent events for polling / SSE replay (TW 4.0 M1.8 start)."""
from __future__ import annotations

import json
import uuid
from typing import Any

from services import clock, store
from services.errors import TripWiseError

SCHEMA_VERSION = "1.0"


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
        row = conn.execute("SELECT * FROM agent_events WHERE id=?", (event_id,)).fetchone()
    return _row_to_event(row)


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
