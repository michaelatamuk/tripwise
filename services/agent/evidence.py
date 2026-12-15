"""Server-minted agent evidence store (TW 4.0 M1.3)."""
from __future__ import annotations

import json
import uuid
from datetime import timedelta
from typing import Any

from services import clock, store
from services.errors import TripWiseError

SCHEMA_VERSION = "1.0"
SOURCE_TYPES = ("live", "official", "estimate", "unknown")
URL_PREFIXES = ("http://", "https://")


def _invalid(message: str, field: str | None = None) -> TripWiseError:
    return TripWiseError(message, code="invalid_evidence", status_code=422,
                         details={"field": field} if field else {})


def _parse_time(value: str, field: str):
    try:
        return clock.parse_iso(value)
    except Exception as exc:
        raise _invalid(f"{field} must be ISO-8601 UTC time", field) from exc


def _row_to_evidence(row: Any) -> dict[str, Any]:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": row["id"],
        "tripId": row["trip_id"],
        "runId": row["run_id"],
        "provider": row["provider"],
        "sourceType": row["source_type"],
        "sourceUrl": row["source_url"],
        "label": row["label"],
        "value": row["value"],
        "raw": json.loads(row["raw_json"] or "{}"),
        "method": row["method"],
        "fetchedAt": row["fetched_at"],
        "freshnessSeconds": row["freshness_seconds"],
        "expiresAt": row["expires_at"],
    }


def mint_evidence(trip_id: str, *, provider: str, source_type: str, label: str, value: str,
                  method: str, raw: dict[str, Any] | None = None, source_url: str | None = None,
                  fetched_at: str | None = None, freshness_seconds: int | None = None,
                  expires_at: str | None = None, run_id: str | None = None) -> dict[str, Any]:
    """Create server-side evidence; models never call this directly."""
    store.init_db()
    store.get_trip_state(trip_id)  # validates trip exists
    if source_type not in SOURCE_TYPES:
        raise _invalid("Unknown sourceType", "sourceType")
    provider_s = str(provider or "").strip()
    label_s = str(label or "").strip()
    method_s = str(method or "").strip()
    if not provider_s or len(provider_s) > 120:
        raise _invalid("provider is required", "provider")
    if not label_s or len(label_s) > 240:
        raise _invalid("label is required", "label")
    if not method_s or len(method_s) > 120:
        raise _invalid("method is required", "method")
    if not isinstance(value, str) or len(value) > 2000:
        raise _invalid("value must be text up to 2000 characters", "value")
    if raw is not None and not isinstance(raw, dict):
        raise _invalid("raw must be an object", "raw")
    url_s = None
    if source_url is not None and str(source_url).strip():
        url_s = str(source_url).strip()
        if len(url_s) > 2000 or not url_s.lower().startswith(URL_PREFIXES):
            raise _invalid("sourceUrl must be http(s)", "sourceUrl")
    fetched = fetched_at or clock.iso()
    fetched_dt = _parse_time(fetched, "fetchedAt")
    if freshness_seconds is not None:
        if isinstance(freshness_seconds, bool) or not isinstance(freshness_seconds, int) or freshness_seconds < 0:
            raise _invalid("freshnessSeconds must be a non-negative whole number", "freshnessSeconds")
    expires = expires_at
    if expires is not None:
        exp_dt = _parse_time(expires, "expiresAt")
        if exp_dt < fetched_dt:
            raise _invalid("expiresAt cannot be before fetchedAt", "expiresAt")
    elif freshness_seconds is not None:
        expires = clock.iso(fetched_dt + timedelta(seconds=freshness_seconds))
    # Honesty rules: a live claim must carry provider URL proof and provider fetch method.
    if source_type == "live":
        if not url_s:
            raise _invalid("live evidence requires a sourceUrl", "sourceUrl")
        if method_s == "manual_entry":
            raise _invalid("manual entry cannot be marked as live", "sourceType")
    if method_s == "manual_entry" and source_type not in ("official", "estimate", "unknown"):
        raise _invalid("manual entry evidence must be official, estimate or unknown", "sourceType")

    evidence_id = "evd_" + uuid.uuid4().hex[:20]
    now_iso = clock.iso()
    with store.tx() as conn:
        if run_id:
            run = conn.execute("SELECT 1 FROM agent_runs WHERE id=? AND trip_id=?", (run_id, trip_id)).fetchone()
            if not run:
                raise _invalid("runId does not belong to this trip", "runId")
        conn.execute(
            "INSERT INTO agent_evidence(id, trip_id, run_id, provider, source_type, source_url, label, value, raw_json, "
            "method, fetched_at, freshness_seconds, expires_at, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (evidence_id, trip_id, run_id, provider_s, source_type, url_s, label_s, value,
             json.dumps(raw or {}, ensure_ascii=False), method_s, fetched, freshness_seconds, expires, now_iso),
        )
        row = conn.execute("SELECT * FROM agent_evidence WHERE id=?", (evidence_id,)).fetchone()
    return _row_to_evidence(row)


def get_evidence(trip_id: str, evidence_id: str) -> dict[str, Any]:
    store.init_db()
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM agent_evidence WHERE id=? AND trip_id=?", (evidence_id, trip_id)).fetchone()
    finally:
        conn.close()
    if not row:
        raise TripWiseError("Evidence not found", code="not_found", status_code=404)
    return _row_to_evidence(row)


def get_evidence_many(trip_id: str, evidence_ids: list[str]) -> list[dict[str, Any]]:
    ids = []
    for eid in evidence_ids or []:
        if not isinstance(eid, str) or not eid.startswith("evd_"):
            raise _invalid("Invalid evidence id", "evidenceIds")
        if eid not in ids:
            ids.append(eid)
    if not ids:
        return []
    store.init_db()
    conn = store.connect()
    try:
        placeholders = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"SELECT * FROM agent_evidence WHERE trip_id=? AND id IN ({placeholders})", (trip_id, *ids)
        ).fetchall()
    finally:
        conn.close()
    by_id = {r["id"]: _row_to_evidence(r) for r in rows}
    missing = [eid for eid in ids if eid not in by_id]
    if missing:
        raise TripWiseError("Evidence does not belong to this trip or was removed", code="invalid_evidence",
                            status_code=422, details={"missing": missing})
    return [by_id[eid] for eid in ids]


def is_fresh(evidence: dict[str, Any]) -> bool:
    exp = evidence.get("expiresAt")
    if not exp:
        return True
    try:
        return clock.parse_iso(exp) > clock.now()
    except Exception:
        return False
