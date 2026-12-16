"""TW 4.0 M3.1 scheduler + SQLite job queue.

One scheduler owns background agent work: atomic leases over `agent_jobs`,
retry/backoff, crash recovery, quiet hours, single-worker lock and an async
worker loop that absorbs the old watch poller when enabled.
"""
from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

try:  # Python 3.9+
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]

from services import clock, store
from services.errors import NotFoundError, TripWiseError

SCHEMA_VERSION = "1.0"
VALID_KINDS = ("mission_run", "scheduled_mission")


def _iso(value: Any | None = None) -> str:
    if value is None:
        return clock.iso()
    if isinstance(value, datetime):
        return clock.iso(value)
    return clock.iso(clock.parse_iso(str(value)))


def _max_attempts() -> int:
    try:
        return max(1, int(os.environ.get("TRIPWISE_AGENT_JOB_MAX_ATTEMPTS", "3")))
    except (TypeError, ValueError):
        return 3


def _backoff_base() -> float:
    try:
        return max(0.0, float(os.environ.get("TRIPWISE_AGENT_JOB_BACKOFF_SEC", "30")))
    except (TypeError, ValueError):
        return 30.0


def _job_uid() -> str:
    return "job_" + uuid.uuid4().hex[:20]


def _row_to_job(row: Any) -> dict[str, Any]:
    return {
        "schemaVersion": SCHEMA_VERSION,
        "id": row["id"],
        "tripId": row["trip_id"],
        "kind": row["kind"],
        "dedupeKey": row["dedupe_key"],
        "dueAt": row["due_at"],
        "status": row["status"],
        "attempts": int(row["attempts"] or 0),
        "leaseUntil": row["lease_until"],
        "lockedBy": row["locked_by"],
        "payload": json.loads(row["payload_json"] or "{}"),
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def _get_row(job_id: str) -> Any:
    conn = store.connect()
    try:
        return conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
    finally:
        conn.close()


def get_job(job_id: str) -> dict[str, Any]:
    store.init_db()
    row = _get_row(job_id)
    if not row:
        raise NotFoundError("Job not found")
    return _row_to_job(row)


def list_jobs(trip_id: str | None = None, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    store.init_db()
    q = "SELECT * FROM agent_jobs WHERE 1=1"
    args: list[Any] = []
    if trip_id:
        q += " AND trip_id=?"
        args.append(trip_id)
    if status:
        q += " AND status=?"
        args.append(status)
    q += " ORDER BY due_at ASC, created_at ASC LIMIT ?"
    args.append(max(1, min(500, int(limit or 100))))
    conn = store.connect()
    try:
        rows = conn.execute(q, args).fetchall()
    finally:
        conn.close()
    return [_row_to_job(r) for r in rows]


def enqueue_job(trip_id: str, kind: str, *, payload: dict[str, Any] | None = None,
                due_at: Any | None = None, dedupe_key: str | None = None) -> dict[str, Any]:
    """Queue a job. Duplicate queued/leased jobs with the same dedupe key are reused."""
    store.init_db()
    store.get_trip_state(trip_id)  # validates trip exists
    kind_s = str(kind or "").strip()
    if not kind_s or len(kind_s) > 80:
        raise TripWiseError("kind is required (<=80 chars)", code="invalid_request", status_code=422)
    payload = payload if isinstance(payload, dict) else {}
    due_iso = _iso(due_at)
    now_iso = clock.iso()
    if dedupe_key is not None:
        dedupe_key = str(dedupe_key)[:160]
        conn = store.connect()
        try:
            existing = conn.execute(
                "SELECT * FROM agent_jobs WHERE trip_id=? AND kind=? AND dedupe_key=? "
                "AND status IN ('queued','leased') ORDER BY created_at DESC LIMIT 1",
                (trip_id, kind_s, dedupe_key),
            ).fetchone()
        finally:
            conn.close()
        if existing:
            out = _row_to_job(existing)
            out["deduped"] = True
            return out
    job_id = _job_uid()
    try:
        with store.tx() as conn:
            conn.execute(
                "INSERT INTO agent_jobs(id, trip_id, kind, dedupe_key, due_at, status, attempts, "
                "lease_until, locked_by, payload_json, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (job_id, trip_id, kind_s, dedupe_key, due_iso, "queued", 0, None, None,
                 json.dumps(payload, ensure_ascii=False), now_iso, now_iso),
            )
            row = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
    except Exception:
        if dedupe_key is not None:
            conn = store.connect()
            try:
                existing = conn.execute(
                    "SELECT * FROM agent_jobs WHERE trip_id=? AND kind=? AND dedupe_key=? AND due_at=? "
                    "AND status IN ('queued','leased')",
                    (trip_id, kind_s, dedupe_key, due_iso),
                ).fetchone()
            finally:
                conn.close()
            if existing:
                out = _row_to_job(existing)
                out["deduped"] = True
                return out
        raise
    out = _row_to_job(row)
    out["deduped"] = False
    return out


def claim_due_jobs(*, limit: int = 10, worker_id: str | None = None,
                   lease_seconds: int = 60, now: Any | None = None) -> list[dict[str, Any]]:
    """Atomically lease due jobs (including expired leases for crash recovery)."""
    store.init_db()
    now_iso = _iso(now)
    lease_until = clock.iso(clock.parse_iso(now_iso) + timedelta(seconds=max(1, int(lease_seconds))))
    worker = worker_id or f"worker-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    max_att = _max_attempts()
    with store.tx() as conn:
        rows = conn.execute(
            "SELECT * FROM agent_jobs WHERE attempts < ? AND due_at <= ? "
            "AND (status='queued' OR (status='leased' AND (lease_until IS NULL OR lease_until <= ?))) "
            "ORDER BY due_at ASC, created_at ASC LIMIT ?",
            (max_att, now_iso, now_iso, max(1, min(100, int(limit or 10)))),
        ).fetchall()
        claimed: list[dict[str, Any]] = []
        for row in rows:
            conn.execute(
                "UPDATE agent_jobs SET status='leased', attempts=attempts+1, lease_until=?, "
                "locked_by=?, updated_at=? WHERE id=?",
                (lease_until, worker, now_iso, row["id"]),
            )
            updated = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (row["id"],)).fetchone()
            claimed.append(_row_to_job(updated))
    return claimed


def complete_job(job_id: str, *, worker_id: str | None = None, now: Any | None = None) -> dict[str, Any]:
    store.init_db()
    now_iso = _iso(now)
    with store.tx() as conn:
        row = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            raise NotFoundError("Job not found")
        if worker_id and row["locked_by"] and row["locked_by"] != worker_id:
            raise TripWiseError("Job is leased by another worker", code="lease_conflict", status_code=409)
        conn.execute(
            "UPDATE agent_jobs SET status='done', dedupe_key=NULL, lease_until=NULL, locked_by=NULL, updated_at=? WHERE id=?",
            (now_iso, job_id),
        )
        updated = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
    return _row_to_job(updated)


def fail_job(job_id: str, error: str, *, retry: bool = True, worker_id: str | None = None,
             now: Any | None = None) -> dict[str, Any]:
    store.init_db()
    now_dt = clock.parse_iso(_iso(now))
    now_iso = clock.iso(now_dt)
    with store.tx() as conn:
        row = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            raise NotFoundError("Job not found")
        if worker_id and row["locked_by"] and row["locked_by"] != worker_id:
            raise TripWiseError("Job is leased by another worker", code="lease_conflict", status_code=409)
        attempts = int(row["attempts"] or 0)
        if retry and attempts < _max_attempts():
            delay = min(3600.0, _backoff_base() * (2 ** max(0, attempts - 1)))
            due = clock.iso(now_dt + timedelta(seconds=delay))
            conn.execute(
                "UPDATE agent_jobs SET status='queued', due_at=?, lease_until=NULL, locked_by=NULL, "
                "updated_at=? WHERE id=?",
                (due, now_iso, job_id),
            )
        else:
            conn.execute(
                "UPDATE agent_jobs SET status='failed', dedupe_key=NULL, lease_until=NULL, locked_by=NULL, updated_at=? WHERE id=?",
                (now_iso, job_id),
            )
        updated = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
    out = _row_to_job(updated)
    out["lastError"] = str(error or "")[:500]
    return out


def defer_job(job_id: str, until: Any, *, now: Any | None = None) -> dict[str, Any]:
    """Requeue a job without consuming a retry attempt (e.g. quiet hours)."""
    store.init_db()
    now_iso = _iso(now)
    with store.tx() as conn:
        row = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            raise NotFoundError("Job not found")
        attempts = max(0, int(row["attempts"] or 0) - 1)
        conn.execute(
            "UPDATE agent_jobs SET status='queued', attempts=?, due_at=?, lease_until=NULL, "
            "locked_by=NULL, updated_at=? WHERE id=?",
            (attempts, _iso(until), now_iso, job_id),
        )
        updated = conn.execute("SELECT * FROM agent_jobs WHERE id=?", (job_id,)).fetchone()
    return _row_to_job(updated)


def recover_expired_leases(*, now: Any | None = None) -> int:
    store.init_db()
    now_iso = _iso(now)
    with store.tx() as conn:
        cur = conn.execute(
            "UPDATE agent_jobs SET status='queued', lease_until=NULL, locked_by=NULL, updated_at=? "
            "WHERE status='leased' AND (lease_until IS NULL OR lease_until <= ?)",
            (now_iso, now_iso),
        )
        return int(cur.rowcount or 0)


# ── Quiet hours (timezone/DST aware) ────────────────────────────────────────────

def _zone(name: str | None):
    if ZoneInfo is not None and name:
        try:
            return ZoneInfo(str(name))
        except Exception:
            pass
    return timezone.utc


def _quiet_window(brief: dict[str, Any] | None) -> tuple[Any, int, int] | None:
    q = (brief or {}).get("quietHours") or {}
    try:
        start = clock.parse_hhmm(str(q.get("start") or "22:00"))
        end = clock.parse_hhmm(str(q.get("end") or "07:00"))
    except ValueError:
        return None
    if start == end:
        return None
    return _zone(q.get("timezone")), start, end


def is_quiet_now(brief: dict[str, Any] | None, at: Any | None = None) -> bool:
    window = _quiet_window(brief)
    if not window:
        return False
    tz, start, end = window
    at_dt = clock.parse_iso(_iso(at)).astimezone(tz)
    minutes = at_dt.hour * 60 + at_dt.minute
    if start < end:
        return start <= minutes < end
    return minutes >= start or minutes < end


def next_quiet_end(brief: dict[str, Any] | None, at: Any | None = None) -> str:
    """Return UTC ISO time when quiet hours next end (same time when not quiet)."""
    window = _quiet_window(brief)
    at_utc = clock.parse_iso(_iso(at))
    if not window or not is_quiet_now(brief, at_utc):
        return clock.iso(at_utc)
    tz, start, end = window
    local = at_utc.astimezone(tz)
    minutes = local.hour * 60 + local.minute
    end_h, end_m = end // 60, end % 60
    if start < end:
        target = local.replace(hour=end_h, minute=end_m, second=0, microsecond=0)
        if target <= local:
            target = target + timedelta(days=1)
    elif minutes < end:
        target = local.replace(hour=end_h, minute=end_m, second=0, microsecond=0)
    else:
        target = (local + timedelta(days=1)).replace(hour=end_h, minute=end_m, second=0, microsecond=0)
    return clock.iso(target.astimezone(timezone.utc))


# ── Default job runner ──────────────────────────────────────────────────────────

def run_job(job: dict[str, Any]) -> dict[str, Any]:
    kind = job.get("kind")
    payload = job.get("payload") or {}
    if kind in VALID_KINDS or kind == "mission_run":
        mission_id = payload.get("missionId") or payload.get("mission_id")
        if not mission_id:
            raise TripWiseError("missionId is required for mission jobs", code="invalid_request", status_code=422)
        from services.agent import missions as mission_service
        return mission_service.run_mission(str(mission_id), actor=payload.get("actor"))
    raise TripWiseError(f"Unknown job kind: {kind}", code="invalid_request", status_code=422)


def process_due_jobs(*, runner: Callable[[dict[str, Any]], Any] | None = None, now: Any | None = None,
                     limit: int = 10, max_batches: int = 20, worker_id: str | None = None,
                     lease_seconds: int = 60, respect_quiet: bool = True,
                     brief_getter: Callable[[str], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Claim and execute due jobs. Retries/backoff/quiet-hours are deterministic."""
    run = runner or run_job
    now_iso = _iso(now)
    worker = worker_id or f"worker-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    processed: list[dict[str, Any]] = []
    counts = {"done": 0, "retry": 0, "failed": 0, "deferred": 0}
    for _ in range(max(1, int(max_batches))):
        jobs = claim_due_jobs(limit=limit, worker_id=worker, lease_seconds=lease_seconds, now=now_iso)
        if not jobs:
            break
        for job in jobs:
            if respect_quiet:
                try:
                    brief = (brief_getter or _get_brief)(job["tripId"])
                except Exception:
                    brief = None
                if is_quiet_now(brief, now_iso):
                    until = next_quiet_end(brief, now_iso)
                    updated = defer_job(job["id"], until, now=now_iso)
                    counts["deferred"] += 1
                    processed.append({"jobId": job["id"], "status": "deferred", "dueAt": updated["dueAt"]})
                    continue
            try:
                result = run(job)
                complete_job(job["id"], worker_id=worker, now=now_iso)
                counts["done"] += 1
                processed.append({"jobId": job["id"], "status": "done", "result": result})
            except Exception as exc:
                updated = fail_job(job["id"], str(exc), retry=True, worker_id=worker, now=now_iso)
                status = "failed" if updated["status"] == "failed" else "retry"
                counts[status] += 1
                processed.append({"jobId": job["id"], "status": status,
                                  "attempts": updated["attempts"], "dueAt": updated["dueAt"],
                                  "error": str(exc)[:300]})
        if len(jobs) < limit:
            break
    return {"processed": processed, "counts": counts}


def _get_brief(trip_id: str) -> dict[str, Any]:
    from services.agent import brief as brief_service
    return brief_service.get_brief(trip_id)


# ── Single-worker guard (cross-process lock file with stale recovery) ──────────

def default_lock_path() -> str:
    override = os.environ.get("TRIPWISE_AGENT_SCHEDULER_LOCK", "").strip()
    if override:
        return override
    return str(store.db_path().parent / ".agent-scheduler.lock")


def acquire_worker_lock(*, owner: str | None = None, lock_path: str | None = None,
                        stale_seconds: float = 180.0) -> str | None:
    """Acquire a single-worker lock. Returns owner token or None if already held."""
    path = lock_path or default_lock_path()
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    except Exception:
        pass
    token = owner or f"{os.getpid()}-{uuid.uuid4().hex[:12]}"
    now_ts = time.time()
    for _ in range(2):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, json.dumps({"owner": token, "pid": os.getpid(), "acquiredAt": now_ts}).encode("utf-8"))
            finally:
                os.close(fd)
            return token
        except FileExistsError:
            try:
                age = now_ts - os.path.getmtime(path)
                if age <= stale_seconds:
                    return None
                os.remove(path)
            except OSError:
                return None
        except OSError:
            return None
    return None


def release_worker_lock(owner: str, *, lock_path: str | None = None) -> bool:
    path = lock_path or default_lock_path()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if data.get("owner") != owner:
            return False
    except Exception:
        pass
    try:
        os.remove(path)
        return True
    except OSError:
        return False


# ── Worker tick/loop (absorbs old watch poller when enabled) ───────────────────

def schedule_due_missions(*, now: Any | None = None, limit: int = 50) -> list[dict[str, Any]]:
    """Enqueue mission_run jobs for active while_open/interval missions whose next slot is due."""
    store.init_db()
    now_dt = clock.parse_iso(_iso(now))
    now_iso = clock.iso(now_dt)
    conn = store.connect()
    try:
        rows = conn.execute(
            "SELECT * FROM agent_missions WHERE status='active' ORDER BY created_at ASC LIMIT ?",
            (max(1, min(500, int(limit or 50))),),
        ).fetchall()
    finally:
        conn.close()
    scheduled: list[dict[str, Any]] = []
    for row in rows:
        try:
            schedule = json.loads(row["schedule_json"] or "{}")
        except Exception:
            schedule = {}
        mode = schedule.get("mode")
        if mode not in ("while_open", "interval"):
            continue
        try:
            every = int(schedule.get("everySeconds") or 0)
        except (TypeError, ValueError):
            every = 0
        if every < 300:
            continue
        try:
            if row["next_run_at"]:
                due_dt = clock.parse_iso(row["next_run_at"])
            else:
                base = row["last_run_at"] or row["created_at"]
                due_dt = clock.parse_iso(base) + timedelta(seconds=every)
        except Exception:
            continue
        if due_dt > now_dt:
            continue
        mission_id = row["id"]
        try:
            job = enqueue_job(row["trip_id"], "mission_run", payload={"missionId": mission_id},
                              due_at=now_iso, dedupe_key=f"scheduled:{mission_id}")
            next_dt = now_dt + timedelta(seconds=every)
            with store.tx() as conn:
                conn.execute("UPDATE agent_missions SET next_run_at=?, updated_at=? WHERE id=?",
                             (clock.iso(next_dt), now_iso, mission_id))
            scheduled.append({"missionId": mission_id, "jobId": job["id"],
                              "deduped": bool(job.get("deduped")), "nextRunAt": clock.iso(next_dt)})
        except Exception as exc:
            scheduled.append({"missionId": mission_id, "error": str(exc)[:160]})
    return scheduled


def tick(*, now: Any | None = None, worker_id: str | None = None,
         poll_watches: bool = False, respect_quiet: bool = True) -> dict[str, Any]:
    recovered = recover_expired_leases(now=now)
    scheduled = schedule_due_missions(now=now)
    result = process_due_jobs(now=now, worker_id=worker_id, respect_quiet=respect_quiet)
    result["recoveredLeases"] = recovered
    result["scheduledMissions"] = scheduled
    try:
        from services.agent import events as agent_events
        result["prunedEvents"] = agent_events.prune_events()
    except Exception as exc:
        result["pruneEventsError"] = str(exc)[:200]
    try:
        from services.agent import legacy_migration
        result["legacyMigration"] = legacy_migration.migrate_legacy_watches(create_backup=False)
    except Exception as exc:
        result["legacyMigrationError"] = str(exc)[:200]
    if poll_watches:
        from services import watch_service
        try:
            result["watchPoll"] = watch_service.poll_active_watches()
        except Exception as exc:
            result["watchPollError"] = str(exc)[:200]
    return result


async def _wait_or_stop(stop_event: asyncio.Event | None, seconds: float) -> None:
    if stop_event is None:
        await asyncio.sleep(max(0.0, seconds))
        return
    if stop_event.is_set():
        return
    try:
        await asyncio.wait_for(stop_event.wait(), timeout=max(0.0, seconds))
    except asyncio.TimeoutError:
        return


async def worker_loop(*, stop_event: asyncio.Event | None = None,
                      initial_delay: float | None = None,
                      interval: float | None = None,
                      poll_interval: float | None = None) -> dict[str, Any]:
    """Run scheduler jobs (and weather watch polling) until stopped. Single-worker guarded."""
    owner = acquire_worker_lock()
    if not owner:
        return {"started": False, "reason": "another_worker_active"}
    try:
        init = float(initial_delay if initial_delay is not None
                     else os.environ.get("TRIPWISE_AGENT_SCHEDULER_INITIAL_DELAY", "10"))
        step = float(interval if interval is not None
                     else os.environ.get("TRIPWISE_AGENT_SCHEDULER_INTERVAL_SEC", "30"))
        watch_every = float(poll_interval if poll_interval is not None
                            else os.environ.get("TRIPWISE_AGENT_WATCH_POLL_INTERVAL_SEC",
                                                os.environ.get("TRIPWISE_WATCH_POLL_INTERVAL_SEC", "900")))
        await _wait_or_stop(stop_event, init)
        last_poll = 0.0
        while not (stop_event and stop_event.is_set()):
            now_mono = time.monotonic()
            poll_now = (now_mono - last_poll) >= watch_every
            try:
                await asyncio.to_thread(tick, worker_id=owner, poll_watches=poll_now)
            except Exception:
                pass
            if poll_now:
                last_poll = now_mono
            await _wait_or_stop(stop_event, step)
        return {"started": True, "reason": "stopped"}
    finally:
        release_worker_lock(owner)
