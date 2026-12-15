"""Inbound booking-email ingestion (P3-5 foundation).

Each trip gets an unguessable forwarding token. A mail provider/automation can
POST a parsed message to /api/inbound/email/{token}; locally the same endpoint
can be called with pasted email text. Only booking confirmations are accepted;
payment data is redacted by booking_service before storage.
"""
from __future__ import annotations

import base64
import secrets
from typing import Any

from services import booking_service, clock, notify_service, store
from services.errors import TripWiseError


def ensure_token(trip_id: str) -> str:
    store.init_db()
    store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        row = conn.execute("SELECT token FROM trip_inbound_tokens WHERE trip_id=?", (trip_id,)).fetchone()
    finally:
        conn.close()
    if row:
        return row["token"]
    token = secrets.token_urlsafe(24)
    now = clock.iso()
    with store.tx() as wc:
        wc.execute(
            "INSERT INTO trip_inbound_tokens(trip_id, token, created_at, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id) DO NOTHING", (trip_id, token, now, now),
        )
        row = wc.execute("SELECT token FROM trip_inbound_tokens WHERE trip_id=?", (trip_id,)).fetchone()
    return row["token"]


def rotate_token(trip_id: str) -> str:
    store.init_db()
    store.get_trip_state(trip_id)
    token = secrets.token_urlsafe(24)
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO trip_inbound_tokens(trip_id, token, created_at, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(trip_id) DO UPDATE SET token=excluded.token, updated_at=excluded.updated_at",
            (trip_id, token, now, now),
        )
    return token


def resolve_token(token: str) -> str | None:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT trip_id FROM trip_inbound_tokens WHERE token=?", (str(token or "").strip(),)).fetchone()
        return row["trip_id"] if row else None
    finally:
        conn.close()


def handle_inbound(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    trip_id = resolve_token(token)
    if not trip_id:
        raise TripWiseError("Unknown forwarding address", code="not_found", status_code=404)
    body = payload if isinstance(payload, dict) else {}
    documents: list[dict[str, Any]] = []
    bookings: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    subject = str(body.get("subject") or "").strip()
    text = str(body.get("text") or body.get("body") or "").strip()
    if subject and subject.lower() not in text.lower():
        text = (subject + "\n" + text).strip()
    if text:
        try:
            res = booking_service.ingest_document(trip_id, text, filename="forwarded-email.txt", mime="text/plain")
            documents.append(res["document"])
            bookings.append(res["booking"])
        except TripWiseError as exc:
            errors.append({"filename": "forwarded-email.txt", "code": exc.code, "message": exc.message})
    attachments = body.get("attachments") or []
    if isinstance(attachments, list):
        for att in attachments[:10]:
            if not isinstance(att, dict):
                continue
            filename = str(att.get("filename") or "attachment.pdf")[:200]
            try:
                raw = base64.b64decode(str(att.get("contentBase64") or ""), validate=True)
                res = booking_service.ingest_document_bytes(trip_id, raw, filename=filename, mime=att.get("mime"))
                documents.append(res["document"])
                bookings.append(res["booking"])
            except TripWiseError as exc:
                errors.append({"filename": filename, "code": exc.code, "message": exc.message})
            except Exception:
                errors.append({"filename": filename, "code": "unrecognized_booking", "message": "Could not read attachment"})
    if not bookings:
        if errors:
            first = errors[0]
            raise TripWiseError(first.get("message") or "Could not recognize a booking in this email",
                                code=first.get("code") or "unrecognized_booking", status_code=422)
        raise TripWiseError("Email does not contain a booking confirmation", code="invalid_schema", status_code=422)
    b = bookings[0]
    try:
        notify_service.notify_event(
            trip_id, None, "Confirmation email received",
            f"Parsed {b.get('type', 'booking')} confirmation from {b.get('provider', 'provider')} "
            f"({b.get('confirmation', '')}). Open Booking Inbox to review and apply it to the plan.",
            {"source": "email_forward", "documentId": documents[0].get("id") if documents else None},
        )
    except Exception:
        pass
    return {"ok": True, "tripId": trip_id, "documents": documents, "bookings": bookings, "errors": errors}
