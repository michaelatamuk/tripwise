"""TW 4.0 M3.2 idempotent migration of legacy watches/open events into agent records.

Legacy `watches` rows become active `watch_weather` missions; open `trip_events`
with recovery-option patches become verified `day_reflow` proposals. A marker in
`agent_watch_state` per legacy row guarantees idempotence, and a SQLite backup is
written beside the database before the first change.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from services import clock, store
from services.errors import TripWiseError
from services.agent import evidence as evidence_service, missions as mission_service
from services.agent import proposals as proposal_service

SCHEMA_VERSION = "1.0"


def _marker_key(kind: str, legacy_id: str) -> str:
    return f"legacy_{kind}:{legacy_id}"


def _get_marker(trip_id: str, key: str) -> dict[str, Any] | None:
    conn = store.connect()
    try:
        row = conn.execute(
            "SELECT * FROM agent_watch_state WHERE trip_id=? AND watch_key=?", (trip_id, key)
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    try:
        value = json.loads(row["last_value_json"] or "{}")
    except Exception:
        value = {}
    return {"tripId": row["trip_id"], "watchKey": row["watch_key"], "value": value,
            "lastCheckedAt": row["last_checked_at"], "lastNotifiedAt": row["last_notified_at"]}


def _set_marker(trip_id: str, key: str, *, value: dict[str, Any],
                checked_at: str | None = None, notified_at: str | None = None) -> None:
    now = clock.iso()
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO agent_watch_state(trip_id, watch_key, last_checked_at, last_value_json, "
            "last_notified_at, cooldown_until) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(trip_id, watch_key) DO UPDATE SET last_checked_at=excluded.last_checked_at, "
            "last_value_json=excluded.last_value_json, last_notified_at=excluded.last_notified_at",
            (trip_id, key, checked_at or now, json.dumps(value, ensure_ascii=False),
             notified_at, None),
        )


def _create_backup(label: str = "legacy_watch_migration") -> str | None:
    src_path = store.db_path()
    if not src_path.exists():
        return None
    out_dir = src_path.parent / "migration_backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = clock.iso().replace(":", "").replace("-", "")
    dest = out_dir / f"{src_path.name}.{label}.{stamp}.{uuid.uuid4().hex[:6]}.bak"
    src = sqlite3.connect(str(src_path))
    dst = sqlite3.connect(str(dest))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return str(dest)


def _strip_none(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _strip_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_strip_none(v) for v in value]
    return value


def _canonical_patch_ops(patch: dict[str, Any]) -> str:
    ops = _strip_none((patch or {}).get("ops") or [])
    return json.dumps(ops, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _legacy_event_evidence(trip_id: str, event: dict[str, Any], detail: dict[str, Any],
                           run_id: str | None = None) -> dict[str, Any]:
    source = str(detail.get("source") or "")
    title = str(event.get("title") or "Legacy trip alert")[:240]
    if source == "live_forecast":
        return evidence_service.mint_evidence(
            trip_id, provider=str(detail.get("provider") or "Open-Meteo"),
            source_type="live", source_url="https://api.open-meteo.com/v1/forecast",
            label="Legacy live forecast alert", value=title,
            method="legacy_event_migration", raw=detail,
            fetched_at=detail.get("fetchedAt") or event.get("createdAt"),
            run_id=run_id,
        )
    if source == "simulated":
        return evidence_service.mint_evidence(
            trip_id, provider="local_simulation", source_type="estimate",
            label="Legacy simulated alert", value=title,
            method="legacy_event_migration", raw=detail, run_id=run_id,
        )
    return evidence_service.mint_evidence(
        trip_id, provider="legacy_watch", source_type="unknown",
        label="Legacy trip alert", value=title,
        method="legacy_event_migration", raw=detail, run_id=run_id,
    )


def migrate_legacy_watches(*, trip_id: str | None = None, create_backup: bool = True,
                           backup_label: str = "legacy_watch_migration") -> dict[str, Any]:
    """Idempotently backfill active watches and open events into missions/proposals."""
    store.init_db()
    if trip_id:
        store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        if trip_id:
            watches = conn.execute(
                "SELECT * FROM watches WHERE active=1 AND trip_id=?", (trip_id,)
            ).fetchall()
            events = conn.execute(
                "SELECT * FROM trip_events WHERE status='open' AND trip_id=? ORDER BY created_at ASC",
                (trip_id,),
            ).fetchall()
        else:
            watches = conn.execute("SELECT * FROM watches WHERE active=1 ORDER BY created_at ASC").fetchall()
            events = conn.execute(
                "SELECT * FROM trip_events WHERE status='open' ORDER BY created_at ASC"
            ).fetchall()
    finally:
        conn.close()

    # Only create a backup when there is actual unmarked legacy work.
    candidates = []
    for row in watches:
        if not _get_marker(row["trip_id"], _marker_key("watch", row["id"])):
            candidates.append(("watch", row))
    for row in events:
        if not _get_marker(row["trip_id"], _marker_key("event", row["id"])):
            candidates.append(("event", row))

    report: dict[str, Any] = {
        "schemaVersion": SCHEMA_VERSION,
        "tripId": trip_id,
        "backupPath": None,
        "createdMissions": [],
        "createdProposals": [],
        "dedupedProposals": [],
        "skipped": [],
        "errors": [],
        "markersWritten": [],
    }
    if not candidates:
        return report
    if create_backup:
        report["backupPath"] = _create_backup(backup_label)

    for kind, row in candidates:
        if kind == "watch":
            _migrate_watch_row(row, report)
        else:
            _migrate_event_row(row, report)
    return report


def _migrate_watch_row(row: Any, report: dict[str, Any]) -> None:
    trip_id = row["trip_id"]
    watch_id = row["id"]
    key = _marker_key("watch", watch_id)
    try:
        settings = json.loads(row["settings_json"] or "{}")
    except Exception:
        settings = {}
    threshold = settings.get("precipThreshold", 0.6)
    try:
        threshold = max(0.0, min(1.0, float(threshold)))
    except (TypeError, ValueError):
        threshold = 0.6
    mission_id = None
    # Crash-safe reuse: maybe the mission was created before the marker was written.
    for m in mission_service.list_missions(trip_id):
        goal = m.get("goal") or {}
        if m.get("kind") == "watch_weather" and goal.get("migratedFrom") == "legacy_watch" \
                and goal.get("legacyWatchId") == watch_id:
            mission_id = m["id"]
            break
    if mission_id is None:
        try:
            mission = mission_service.create_mission(
                trip_id, kind="watch_weather",
                goal={"migratedFrom": "legacy_watch", "legacyWatchId": watch_id,
                      "threshold": threshold, "precipThreshold": threshold,
                      "text": "Watch weather (migrated from legacy trip watch)"},
                title="Watch weather (migrated from trip watch)",
                schedule={"mode": "while_open", "everySeconds": 3600},
            )
            mission_id = mission["id"]
            report["createdMissions"].append(mission_id)
        except TripWiseError as exc:
            report["skipped"].append({"kind": "watch", "id": watch_id, "reason": exc.code})
            return
        except Exception as exc:
            report["errors"].append({"kind": "watch", "id": watch_id, "error": str(exc)[:200]})
            return
    _set_marker(trip_id, key, value={
        "migrated": True, "kind": "legacy_watch", "legacyWatchId": watch_id, "missionId": mission_id,
    }, checked_at=row["last_checked_at"])
    report["markersWritten"].append({"tripId": trip_id, "watchKey": key})


def _migrate_event_row(row: Any, report: dict[str, Any]) -> None:
    trip_id = row["trip_id"]
    event_id = row["id"]
    key = _marker_key("event", event_id)
    try:
        detail = json.loads(row["detail_json"] or "{}")
    except Exception:
        detail = {}
    options = detail.get("options") if isinstance(detail.get("options"), list) else []
    option = next((o for o in options if isinstance(o, dict) and isinstance(o.get("patch"), dict)
                   and (o["patch"].get("ops") or [])), None)
    if not option:
        report["skipped"].append({"kind": "event", "id": event_id, "reason": "no_recovery_patch"})
        return
    patch = option["patch"]
    try:
        state = store.get_trip_state(trip_id)
        base_seq = int(state.get("revisionSeq") or 0)
        existing = None
        wanted_ops = _canonical_patch_ops(patch)
        for prop in proposal_service.list_proposals(trip_id, "pending"):
            if prop.get("kind") == "day_reflow" and _canonical_patch_ops(prop.get("patch") or {}) == wanted_ops:
                existing = prop
                break
        if existing:
            proposal_id = existing["id"]
            report["dedupedProposals"].append(proposal_id)
        else:
            ev = _legacy_event_evidence(trip_id, {
                "title": row["title"], "createdAt": row["created_at"],
            }, detail)
            title = f"Legacy alert: {row['title']}"[:160]
            prop = proposal_service.create_proposal(
                trip_id, patch=patch, kind="day_reflow", evidence_ids=[ev["id"]],
                base_revision_seq=base_seq, title=title,
                summary=str(row["title"] or "")[:240],
            )
            proposal_id = prop["id"]
            if prop.get("deduped"):
                report["dedupedProposals"].append(proposal_id)
            else:
                report["createdProposals"].append(proposal_id)
    except TripWiseError as exc:
        report["skipped"].append({"kind": "event", "id": event_id, "reason": exc.code})
        return
    except Exception as exc:
        report["errors"].append({"kind": "event", "id": event_id, "error": str(exc)[:200]})
        return
    _set_marker(trip_id, key, value={
        "migrated": True, "kind": "legacy_event", "legacyEventId": event_id,
        "proposalId": proposal_id,
    }, notified_at=row["created_at"])
    report["markersWritten"].append({"tripId": trip_id, "watchKey": key})


def rollback_legacy_watch_migration(report: dict[str, Any] | None) -> dict[str, int]:
    """Undo rows created by a migration report (pending proposals/missions/markers)."""
    if not isinstance(report, dict):
        return {"missions": 0, "proposals": 0, "markers": 0}
    out = {"missions": 0, "proposals": 0, "markers": 0}
    with store.tx() as conn:
        for mid in report.get("createdMissions") or []:
            cur = conn.execute("DELETE FROM agent_missions WHERE id=?", (mid,))
            out["missions"] += int(cur.rowcount or 0)
        for pid in report.get("createdProposals") or []:
            cur = conn.execute("DELETE FROM agent_proposals WHERE id=? AND status='pending'", (pid,))
            out["proposals"] += int(cur.rowcount or 0)
        for marker in report.get("markersWritten") or []:
            cur = conn.execute(
                "DELETE FROM agent_watch_state WHERE trip_id=? AND watch_key=?",
                (marker.get("tripId"), marker.get("watchKey")),
            )
            out["markers"] += int(cur.rowcount or 0)
    return out
