"""Calendar connector (P3-4): .ics feed tokens + local read-only calendar import/matching.

Matched calendar events never edit the trip directly: they create pending proposals
which only update booking check-in/check-out/pickup/flight times after the traveler
presses Apply.
"""
from __future__ import annotations

import json
import re
import secrets
from typing import Any

from services import clock, store
from services.errors import TripWiseError


# ── Read-only calendar subscription feed tokens ───────────────────────────
def ensure_feed_token(trip_id: str) -> str:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        row = conn.execute("SELECT token FROM trip_calendar_tokens WHERE trip_id=?", (trip_id,)).fetchone()
    finally:
        conn.close()
    if row:
        return row["token"]
    token = secrets.token_urlsafe(24)
    now = clock.iso()
    with store.tx() as wc:
        wc.execute(
            "INSERT INTO trip_calendar_tokens(trip_id, token, created_at, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id) DO NOTHING", (trip_id, token, now, now),
        )
        row = wc.execute("SELECT token FROM trip_calendar_tokens WHERE trip_id=?", (trip_id,)).fetchone()
    return row["token"]


def rotate_feed_token(trip_id: str) -> str:
    store.init_db()
    store.get_trip_state(trip_id)
    token = secrets.token_urlsafe(24)
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO trip_calendar_tokens(trip_id, token, created_at, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id) DO UPDATE SET token=excluded.token, updated_at=excluded.updated_at",
            (trip_id, token, now, now),
        )
    return token


def resolve_feed_token(token: str) -> str | None:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT trip_id FROM trip_calendar_tokens WHERE token=?", (str(token or "").strip(),)).fetchone()
        return row["trip_id"] if row else None
    finally:
        conn.close()


# ── Minimal iCalendar (.ics) parser ───────────────────────────────────────
def _unescape_ics(v: str) -> str:
    return (str(v or "").replace("\\n", "\n").replace("\\N", "\n")
            .replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\"))


def _parse_dt(raw: str) -> tuple[str, str]:
    s = str(raw or "").strip()
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2}))?", s)
    if not m:
        return "", ""
    day = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    time_ = f"{m.group(4)}:{m.group(5)}" if m.group(4) is not None else ""
    return day, time_


def parse_ics(text: str) -> list[dict[str, Any]]:
    raw = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    if "BEGIN:VCALENDAR" not in raw.upper() or "BEGIN:VEVENT" not in raw.upper():
        raise TripWiseError("This does not look like an iCalendar (.ics) file", code="invalid_schema", status_code=422)
    unfolded: list[str] = []
    for line in raw.split("\n"):
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)
    events: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for line in unfolded:
        stripped = line.strip()
        if stripped.upper() == "BEGIN:VEVENT":
            cur = {}
            continue
        if stripped.upper() == "END:VEVENT":
            if cur is not None:
                start_date, start_time = _parse_dt(cur.get("dtstart", ""))
                end_date, end_time = _parse_dt(cur.get("dtend", ""))
                if end_date and start_date and end_date != start_date:
                    end_time = ""  # multi-day events are not time-update candidates
                events.append({
                    "uid": cur.get("uid", ""),
                    "summary": cur.get("summary", ""),
                    "description": cur.get("description", ""),
                    "location": cur.get("location", ""),
                    "date": start_date,
                    "startTime": start_time,
                    "endTime": end_time,
                })
            cur = None
            continue
        if cur is None or ":" not in line:
            continue
        head, val = line.split(":", 1)
        key = head.split(";", 1)[0].strip().lower()
        if key in ("summary", "description", "location", "uid"):
            cur[key] = _unescape_ics(val.strip())
        elif key in ("dtstart", "dtend"):
            cur[key] = val.strip()
    return events


# ── Matching events to bookings/selections ────────────────────────────────
def _norm(v: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(v or "").upper())


def _hhmm(v: Any) -> str:
    s = str(v or "").strip()
    if not s:
        return ""
    try:
        clock.parse_hhmm(s)
    except Exception:
        return ""
    h, m = s.split(":")
    return f"{int(h):02d}:{int(m):02d}"


def _confirmed_booking(state: dict[str, Any], kind: str) -> str:
    for b in state.get("bookings") or []:
        if isinstance(b, dict) and b.get("type") == kind and b.get("status") == "confirmed" and b.get("confirmation"):
            return str(b.get("confirmation") or "")
    return ""


def _sources(state: dict[str, Any]) -> list[dict[str, Any]]:
    sel = state.get("selections") or {}
    out: list[dict[str, Any]] = []
    hotel = sel.get("hotel") or {}
    hconf = str(hotel.get("confirmation") or _confirmed_booking(state, "hotel") or "")
    if hconf:
        out.append({"kind": "hotel", "confirmation": hconf, "data": hotel})
    flight = sel.get("flight") or {}
    fconf = str(flight.get("confirmation") or _confirmed_booking(state, "flight") or "")
    tokens = [t for t in (fconf, flight.get("flightNo"), flight.get("returnFlightNo")) if t]
    if tokens:
        out.append({"kind": "flight", "confirmation": fconf or str(flight.get("flightNo") or ""), "data": flight, "tokens": tokens})
    car = sel.get("car") or {}
    cconf = str(car.get("confirmation") or _confirmed_booking(state, "car") or "")
    if cconf:
        out.append({"kind": "car", "confirmation": cconf, "data": car})
    return out


def _match_event(ev: dict[str, Any], src: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    """Return list of (section, field, current, proposed) changes for one matched event."""
    kind = src["kind"]
    data = src["data"]
    summary = (ev.get("summary") or "").lower()
    desc = ev.get("description") or ""
    hay = _norm(" ".join([ev.get("summary") or "", desc, ev.get("location") or "", ev.get("uid") or ""]))
    tokens = src.get("tokens") or [src.get("confirmation")]
    if not any(t and len(_norm(t)) >= 4 and _norm(t) in hay for t in tokens):
        return []
    changes: list[tuple[str, str, str, str]] = []
    st = _hhmm(ev.get("startTime"))
    et = _hhmm(ev.get("endTime"))
    if kind == "hotel":
        is_out = ("check out" in summary or "check-out" in summary or "checkout" in summary
                  or (ev.get("date") and ev.get("date") == data.get("checkOut") and "check in" not in summary and "check-in" not in summary))
        is_in = ("check in" in summary or "check-in" in summary or "checkin" in summary)
        if is_out and not is_in:
            for field, prop in (("checkOutTime", st), ("checkOutEndTime", et)):
                cur = _hhmm(data.get(field))
                if prop and prop != cur:
                    changes.append(("hotel", field, cur, prop))
        elif is_in:
            for field, prop in (("checkInTime", st), ("checkInEndTime", et)):
                cur = _hhmm(data.get(field))
                if prop and prop != cur:
                    changes.append(("hotel", field, cur, prop))
    elif kind == "flight":
        return_no = _norm(data.get("returnFlightNo") or "")
        out_no = _norm(data.get("flightNo") or "")
        is_return = ("return" in summary or (ev.get("date") and ev.get("date") == data.get("returnDate")
                                             and (not out_no or ev.get("date") != data.get("date")))
                     or (return_no and return_no in hay and return_no != out_no))
        if is_return:
            for field, prop in (("returnDepart", st), ("returnArrive", et)):
                cur = _hhmm(data.get(field))
                if prop and prop != cur:
                    changes.append(("flight", field, cur, prop))
        else:
            for field, prop in (("depart", st), ("arrive", et)):
                cur = _hhmm(data.get(field))
                if prop and prop != cur:
                    changes.append(("flight", field, cur, prop))
    elif kind == "car":
        is_return = ("return" in summary or "drop off" in summary or "drop-off" in summary)
        if is_return:
            for field, prop in (("returnTime", st), ("returnEndTime", et)):
                cur = _hhmm(data.get(field))
                if prop and prop != cur:
                    changes.append(("car", field, cur, prop))
        else:
            for field, prop in (("pickupTime", st), ("pickupEndTime", et)):
                cur = _hhmm(data.get(field))
                if prop and prop != cur:
                    changes.append(("car", field, cur, prop))
    return changes


def _row_to_match(row) -> dict[str, Any]:
    fields = json.loads(row["fields_json"] or "{}")
    current = json.loads(row["current_json"] or "{}")
    return {
        "id": row["id"], "tripId": row["trip_id"], "kind": row["kind"], "confirmation": row["confirmation"],
        "summary": row["summary"], "eventStart": row["event_start"], "eventEnd": row["event_end"],
        "fields": fields, "current": current, "status": row["status"],
        "createdAt": row["created_at"], "updatedAt": row["updated_at"],
    }


def list_matches(trip_id: str, status: str | None = None) -> list[dict[str, Any]]:
    store.init_db()
    conn = store.connect()
    try:
        q = "SELECT * FROM calendar_matches WHERE trip_id=?"
        args: list[Any] = [trip_id]
        if status:
            q += " AND status=?"
            args.append(status)
        rows = conn.execute(q + " ORDER BY created_at DESC LIMIT 100", args).fetchall()
        return [_row_to_match(r) for r in rows]
    finally:
        conn.close()


def import_ics(trip_id: str, text: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    events = parse_ics(text)
    if not events:
        raise TripWiseError("No events found in this calendar file", code="invalid_schema", status_code=422)
    sources = _sources(state)
    now = clock.iso()
    created: list[dict[str, Any]] = []
    matched_events = 0
    no_change = 0
    for ev in events:
        ev_created = False
        for src in sources:
            changes = _match_event(ev, src)
            if not changes:
                continue
            ev_created = True
            grouped: dict[str, dict[str, str]] = {}
            current: dict[str, dict[str, str]] = {}
            for section, field, cur, prop in changes:
                grouped.setdefault(section, {})[field] = prop
                current.setdefault(section, {})[field] = cur
            fields_json = json.dumps(grouped, ensure_ascii=False, sort_keys=True)
            current_json = json.dumps(current, ensure_ascii=False, sort_keys=True)
            with store.tx() as conn:
                existing = conn.execute(
                    "SELECT * FROM calendar_matches WHERE trip_id=? AND kind=? AND confirmation=? AND summary=? "
                    "AND event_start=? AND status IN ('pending','applied') ORDER BY created_at DESC LIMIT 1",
                    (trip_id, src["kind"], src["confirmation"], ev.get("summary") or "", ev.get("date") or ""),
                ).fetchone()
                if existing:
                    if existing["status"] == "pending" and existing["fields_json"] == fields_json:
                        created.append(_row_to_match(existing))
                        ev_created = False
                        break
                    # Same event already applied with identical proposed times? Nothing new.
                    if existing["status"] == "applied" and existing["fields_json"] == fields_json:
                        no_change += 1
                        ev_created = False
                        break
                mid = secrets.token_hex(12)
                conn.execute(
                    "INSERT INTO calendar_matches(id, trip_id, kind, confirmation, summary, event_start, event_end, "
                    "fields_json, current_json, status, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (mid, trip_id, src["kind"], src["confirmation"], ev.get("summary") or "", ev.get("date") or "",
                     ev.get("endTime") or "", fields_json, current_json, "pending", now, now),
                )
                row = conn.execute("SELECT * FROM calendar_matches WHERE id=?", (mid,)).fetchone()
                created.append(_row_to_match(row))
            break
        if ev_created:
            matched_events += 1
    return {
        "events": len(events), "matched": matched_events, "matches": created, "noChange": no_change,
        "pending": len([m for m in list_matches(trip_id, "pending")]),
    }


def apply_match(trip_id: str, match_id: str, base_revision_seq: int | None = None,
                legacy_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM calendar_matches WHERE id=? AND trip_id=?", (match_id, trip_id)).fetchone()
    finally:
        conn.close()
    if not row:
        raise TripWiseError("Calendar match not found", code="not_found", status_code=404)
    if row["status"] != "pending":
        raise TripWiseError(f"Calendar match is already {row['status']}", code="invalid_schema", status_code=422)
    match = _row_to_match(row)
    state = store.get_trip_state(trip_id)
    state.pop("revisionSeq", None)
    if isinstance(legacy_snapshot, dict) and legacy_snapshot:
        state["legacySnapshot"] = legacy_snapshot
    sel = state.setdefault("selections", {})
    for section, fields in match["fields"].items():
        target = sel.setdefault(section, {})
        for field, value in fields.items():
            target[field] = value
    saved = store.save_trip(trip_id, state, label=f"Calendar confirmed: {match['kind']} time",
                            source="calendar", base_revision_seq=base_revision_seq,
                            diff={"calendarMatch": match_id, "fields": match["fields"]})
    now = clock.iso()
    with store.tx() as conn:
        conn.execute("UPDATE calendar_matches SET status='applied', updated_at=? WHERE id=?", (now, match_id))
        updated = conn.execute("SELECT * FROM calendar_matches WHERE id=?", (match_id,)).fetchone()
    rev = saved["revision"]
    return {
        "status": "applied", "match": _row_to_match(updated), "fields": match["fields"],
        "revision": rev, "revisionId": rev["id"], "revisionSeq": rev["seq"],
        "trip": saved["trip"], "diff": saved["diff"],
    }


def dismiss_match(trip_id: str, match_id: str) -> dict[str, Any]:
    store.init_db()
    now = clock.iso()
    with store.tx() as conn:
        row = conn.execute("SELECT * FROM calendar_matches WHERE id=? AND trip_id=?", (match_id, trip_id)).fetchone()
        if not row:
            raise TripWiseError("Calendar match not found", code="not_found", status_code=404)
        conn.execute("UPDATE calendar_matches SET status='dismissed', updated_at=? WHERE id=?", (now, match_id))
        updated = conn.execute("SELECT * FROM calendar_matches WHERE id=?", (match_id,)).fetchone()
    return {"status": "dismissed", "match": _row_to_match(updated)}


# ── Calendar connections (read-only .ics URLs with on-demand / due sync) ──
def _validate_calendar_url(url: str) -> str:
    import ipaddress
    import os
    from urllib.parse import urlparse
    u = str(url or "").strip()
    parsed = urlparse(u)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise TripWiseError("Calendar URL must start with https:// or http://", code="invalid_schema", status_code=422)
    if len(u) > 2048:
        raise TripWiseError("Calendar URL is too long", code="invalid_schema", status_code=422)
    host = parsed.hostname.lower()
    allow_local = str(os.environ.get("TRIPWISE_CALENDAR_ALLOW_LOCAL", "")).strip().lower() in ("1", "true", "yes", "on")
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        if not allow_local:
            raise TripWiseError("Local calendar addresses are blocked; set TRIPWISE_CALENDAR_ALLOW_LOCAL=1 to allow local feeds",
                                code="invalid_schema", status_code=422)
        return u
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise TripWiseError("Private network calendar addresses are not allowed", code="invalid_schema", status_code=422)
    except ValueError:
        pass
    if host.endswith(".local") or host.endswith(".internal") or host == "metadata.google.internal":
        raise TripWiseError("Private network calendar addresses are not allowed", code="invalid_schema", status_code=422)
    return u


def _fetch_calendar_text(url: str) -> str:
    """Download a read-only .ics feed (patched in tests)."""
    import httpx
    resp = httpx.get(url, timeout=8.0, follow_redirects=True, headers={"User-Agent": "TripWise calendar sync"})
    if resp.status_code != 200:
        raise TripWiseError(f"Calendar feed returned http {resp.status_code}", code="invalid_schema", status_code=422)
    raw = resp.content
    if len(raw) > 1_000_000:
        raise TripWiseError("Calendar feed is larger than 1 MB", code="too_large", status_code=413)
    return raw.decode("utf-8", errors="replace")


def _conn_row(row) -> dict[str, Any]:
    return {"id": row["id"], "tripId": row["trip_id"], "name": row["name"] or row["url"], "url": row["url"],
            "autoRefresh": bool(row["auto_refresh"]), "lastFetchedAt": row["last_fetched_at"],
            "lastStatus": row["last_status"], "lastError": row["last_error"],
            "lastEvents": row["last_events"], "lastMatches": row["last_matches"],
            "createdAt": row["created_at"], "updatedAt": row["updated_at"]}


def list_connections(trip_id: str) -> list[dict[str, Any]]:
    store.init_db()
    conn = store.connect()
    try:
        rows = conn.execute("SELECT * FROM trip_calendar_connections WHERE trip_id=? ORDER BY created_at ASC", (trip_id,)).fetchall()
        return [_conn_row(r) for r in rows]
    finally:
        conn.close()


def _update_connection(conn_id: str, **fields: Any) -> None:
    if not fields:
        return
    fields["updated_at"] = clock.iso()
    cols = ", ".join(f"{k}=?" for k in fields)
    with store.tx() as conn:
        conn.execute(f"UPDATE trip_calendar_connections SET {cols} WHERE id=?", (*fields.values(), conn_id))


def sync_connection(trip_id: str, conn_id: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM trip_calendar_connections WHERE id=? AND trip_id=?", (conn_id, trip_id)).fetchone()
    finally:
        conn.close()
    if not row:
        raise TripWiseError("Calendar connection not found", code="not_found", status_code=404)
    now = clock.iso()
    try:
        text = _fetch_calendar_text(row["url"])
        res = import_ics(trip_id, text)
        new_matches = len(res.get("matches") or [])
        _update_connection(conn_id, last_fetched_at=now, last_status="ok", last_error="",
                           last_events=int(res.get("events") or 0), last_matches=new_matches)
        fresh = next((c for c in list_connections(trip_id) if c["id"] == conn_id), None)
        return {"ok": True, "connection": fresh, "import": res, "matches": new_matches}
    except TripWiseError as exc:
        _update_connection(conn_id, last_fetched_at=now, last_status="error", last_error=exc.message[:300])
    except Exception as exc:
        _update_connection(conn_id, last_fetched_at=now, last_status="error", last_error=str(exc)[:300])
    fresh = next((c for c in list_connections(trip_id) if c["id"] == conn_id), None)
    return {"ok": False, "connection": fresh, "error": (fresh or {}).get("lastError") or "Could not fetch calendar feed"}


def add_connection(trip_id: str, url: str, name: str = "", auto_refresh: bool = True) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    clean_url = _validate_calendar_url(url)
    cid = secrets.token_hex(12)
    now = clock.iso()
    clean_name = str(name or "").strip()[:120] or clean_url
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO trip_calendar_connections(id, trip_id, name, url, auto_refresh, last_fetched_at, last_status, "
            "last_error, last_events, last_matches, created_at, updated_at) VALUES(?,?,?,?,?,'','','',0,0,?,?)",
            (cid, trip_id, clean_name, clean_url, 1 if auto_refresh else 0, now, now),
        )
    return sync_connection(trip_id, cid)


def delete_connection(trip_id: str, conn_id: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    with store.tx() as conn:
        cur = conn.execute("DELETE FROM trip_calendar_connections WHERE id=? AND trip_id=?", (conn_id, trip_id))
        if cur.rowcount == 0:
            raise TripWiseError("Calendar connection not found", code="not_found", status_code=404)
    return {"deleted": True, "id": conn_id}


def sync_due_connections(max_age_minutes: int = 360, trip_id: str | None = None) -> dict[str, Any]:
    """Refresh auto-sync connections whose last check is older than max_age_minutes."""
    from datetime import timedelta
    store.init_db()
    cutoff = clock.iso(clock.now() - timedelta(minutes=max(1, int(max_age_minutes))))
    conn = store.connect()
    try:
        if trip_id:
            rows = conn.execute(
                "SELECT * FROM trip_calendar_connections WHERE trip_id=? AND auto_refresh=1 AND (last_fetched_at='' OR last_fetched_at<=?)",
                (trip_id, cutoff)).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM trip_calendar_connections WHERE auto_refresh=1 AND (last_fetched_at='' OR last_fetched_at<=?)",
                (cutoff,)).fetchall()
    finally:
        conn.close()
    results = []
    for row in rows:
        try:
            res = sync_connection(row["trip_id"], row["id"])
            results.append({"connectionId": row["id"], "tripId": row["trip_id"], "ok": bool(res.get("ok")),
                            "matches": res.get("matches", 0)})
        except Exception as exc:
            results.append({"connectionId": row["id"], "tripId": row["trip_id"], "ok": False, "error": str(exc)[:200]})
    return {"checked": len(results), "results": results}
