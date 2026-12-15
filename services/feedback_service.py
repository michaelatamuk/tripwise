"""P6-5 local user feedback capture (no accounts, no external analytics)."""
from __future__ import annotations

import json
import secrets
from typing import Any

from services import clock, store
from services.errors import TripWiseError

RATINGS = ("useful", "not_useful")


def add_feedback(rating: str, message: str = "", trip_id: str | None = None, area: str = "trip",
                 context: dict[str, Any] | None = None) -> dict[str, Any]:
    store.init_db()
    r = str(rating or "").strip().lower()
    if r not in RATINGS:
        raise TripWiseError("rating must be useful or not_useful", code="invalid_schema", status_code=422)
    tid = str(trip_id or "").strip() or None
    if tid:
        store.get_trip_state(tid)
    text = str(message or "").strip()[:2000]
    area_clean = str(area or "trip").strip()[:60] or "trip"
    ctx = context if isinstance(context, dict) else {}
    # Keep context tiny and privacy-friendly: no free-form personal data.
    safe_ctx = {str(k)[:40]: (v if isinstance(v, (str, int, float, bool)) else str(v)) for k, v in list(ctx.items())[:10]}
    fid = secrets.token_hex(12)
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO user_feedback(id, trip_id, area, rating, message, context_json, created_at) VALUES(?,?,?,?,?,?,?)",
            (fid, tid, area_clean, r, text, json.dumps(safe_ctx, ensure_ascii=False), now),
        )
    return {"id": fid, "tripId": tid, "area": area_clean, "rating": r, "message": text,
            "context": safe_ctx, "createdAt": now}


def list_feedback(trip_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    store.init_db()
    conn = store.connect()
    try:
        q = "SELECT * FROM user_feedback"
        args: list[Any] = []
        if trip_id:
            q += " WHERE trip_id=?"
            args.append(trip_id)
        q += " ORDER BY created_at DESC LIMIT ?"
        args.append(int(limit))
        rows = conn.execute(q, args).fetchall()
        return [{"id": row["id"], "tripId": row["trip_id"], "area": row["area"], "rating": row["rating"],
                 "message": row["message"], "context": json.loads(row["context_json"] or "{}"),
                 "createdAt": row["created_at"]} for row in rows]
    finally:
        conn.close()


def summary(trip_id: str | None = None) -> dict[str, Any]:
    rows = list_feedback(trip_id, limit=100000)
    total = len(rows)
    useful = sum(1 for r in rows if r["rating"] == "useful")
    not_useful = sum(1 for r in rows if r["rating"] == "not_useful")
    return {"total": total, "useful": useful, "notUseful": not_useful,
            "usefulRate": round(useful / total * 100, 1) if total else None}


def delete_feedback(feedback_id: str) -> dict[str, Any]:
    store.init_db()
    with store.tx() as conn:
        cur = conn.execute("DELETE FROM user_feedback WHERE id=?", (str(feedback_id or "").strip(),))
        deleted = cur.rowcount
    if not deleted:
        raise TripWiseError("Feedback entry not found", code="not_found", status_code=404)
    return {"deleted": True, "id": feedback_id}
