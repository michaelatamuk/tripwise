"""Read-only companion share links (Phase H4, optional)."""
from __future__ import annotations

import html
import secrets
from typing import Any

from services import store
from services.errors import NotFoundError


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def create_share(trip_id: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    token = secrets.token_urlsafe(24)
    with store.tx() as conn:
        conn.execute("INSERT INTO shares(id, trip_id, token, revoke_at, created_at) VALUES(?,?,?,?,?)",
                     (secrets.token_hex(8), trip_id, token, None, __import__("services.clock", fromlist=["iso"]).iso()))
    return {"token": token, "url": f"/s/{token}", "tripId": trip_id}


def revoke_share(trip_id: str, token: str) -> None:
    with store.tx() as conn:
        cur = conn.execute("DELETE FROM shares WHERE trip_id=? AND token=?", (trip_id, token))
        if cur.rowcount == 0:
            raise NotFoundError("Share link not found")


def render_shared(token: str) -> str:
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM shares WHERE token=?", (token,)).fetchone()
    finally:
        conn.close()
    if not row:
        raise NotFoundError("Shared trip not found")
    state = store.get_trip_state(row["trip_id"])
    days_html = []
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        items = "".join(
            f"<li><strong>{_esc(it.get('time'))}</strong> {_esc(it.get('activity'))} <span>{_esc(it.get('location'))}</span></li>"
            for it in day.get("items") or []
        )
        days_html.append(f"<h2>Day {di + 1}: {_esc(day.get('title'))} <small>{_esc(day.get('date'))}</small></h2><ul>{items}</ul>")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(state.get('title'))} — TripWise read-only</title>
<style>body{{margin:0;background:#070a11;color:#f6f2ea;font-family:'Segoe UI',system-ui,sans-serif;line-height:1.5}}main{{max-width:720px;margin:0 auto;padding:20px 16px 40px}}h1{{font-family:Georgia,serif}}h2{{font-size:16px;margin-top:20px}}li{{margin:4px 0}}small,span{{color:#a9a39b}}a{{color:#57c7b8}}</style></head>
<body><main><div style="color:#a9a39b;font-size:12px">READ-ONLY TRIP · updated {_esc(state.get('updatedAt'))}</div>
<h1>{_esc(state.get('title'))}</h1><div>{_esc(state.get('origin'))} → {_esc(state.get('destination'))} · {_esc(state.get('dateFrom'))} – {_esc(state.get('dateTo'))}</div>
{''.join(days_html) or '<p>No itinerary yet.</p>'}</main></body></html>"""
