"""SQLite persistence layer for TripWise 2.0 (stdlib sqlite3, local-first)."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from models.schemas import TripState
from services import clock
from services.errors import NotFoundError, NothingToUndoError, StaleRevisionError, TripWiseError

SCHEMA_VERSION = 3

DDL = """
CREATE TABLE IF NOT EXISTS schema_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','upcoming','active','past')),
  origin TEXT NOT NULL DEFAULT '',
  destination TEXT NOT NULL DEFAULT '',
  date_from TEXT,
  date_to TEXT,
  state_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trips_status_updated ON trips(status, updated_at DESC);
CREATE TABLE IF NOT EXISTS trip_revisions (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  label TEXT NOT NULL,
  source TEXT NOT NULL,
  state_json TEXT NOT NULL,
  diff_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(trip_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_revisions_trip_seq ON trip_revisions(trip_id, seq DESC);
CREATE TABLE IF NOT EXISTS trip_documents (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  mime TEXT NOT NULL,
  size INTEGER NOT NULL CHECK (size >= 0),
  text_excerpt TEXT NOT NULL DEFAULT '',
  stored_path TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_docs_trip ON trip_documents(trip_id, created_at DESC);
CREATE TABLE IF NOT EXISTS bookings (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  type TEXT NOT NULL,
  provider TEXT NOT NULL DEFAULT '',
  confirmation TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  check_in TEXT,
  check_out TEXT,
  depart_at TEXT,
  return_at TEXT,
  price REAL NOT NULL DEFAULT 0 CHECK (price >= 0),
  currency TEXT NOT NULL DEFAULT 'USD',
  status TEXT NOT NULL DEFAULT 'selected',
  source_document_id TEXT REFERENCES trip_documents(id) ON DELETE SET NULL,
  confidence REAL NOT NULL DEFAULT 1.0,
  raw_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bookings_trip ON bookings(trip_id);
CREATE TABLE IF NOT EXISTS watches (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL UNIQUE REFERENCES trips(id) ON DELETE CASCADE,
  active INTEGER NOT NULL DEFAULT 0 CHECK (active IN (0,1)),
  settings_json TEXT NOT NULL DEFAULT '{}',
  last_checked_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trip_events (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  type TEXT NOT NULL,
  severity TEXT NOT NULL DEFAULT 'warning',
  title TEXT NOT NULL,
  detail_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'open',
  created_at TEXT NOT NULL,
  resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_trip_status ON trip_events(trip_id, status, created_at DESC);
CREATE TABLE IF NOT EXISTS expenses (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  amount REAL NOT NULL CHECK (amount >= 0),
  currency TEXT NOT NULL,
  amount_base REAL NOT NULL CHECK (amount_base >= 0),
  category TEXT NOT NULL DEFAULT 'other',
  note TEXT NOT NULL DEFAULT '',
  paid_by TEXT NOT NULL DEFAULT '',
  split_with_json TEXT NOT NULL DEFAULT '[]',
  spent_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_expenses_trip ON expenses(trip_id, spent_at);
CREATE TABLE IF NOT EXISTS profile_memories (
  id TEXT PRIMARY KEY,
  key TEXT NOT NULL UNIQUE,
  value TEXT NOT NULL,
  source_trip_id TEXT,
  confidence REAL NOT NULL DEFAULT 0.7,
  user_edited INTEGER NOT NULL DEFAULT 0,
  enabled INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  field TEXT NOT NULL,
  value TEXT NOT NULL,
  source_type TEXT NOT NULL,
  source_url TEXT,
  checked_at TEXT,
  method TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  UNIQUE(trip_id, field)
);
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY,
  trip_id TEXT,
  mode TEXT NOT NULL,
  source TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at DESC);
CREATE TABLE IF NOT EXISTS shares (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  token TEXT NOT NULL UNIQUE,
  revoke_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS app_settings (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  event_id TEXT,
  channel TEXT NOT NULL,
  status TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notifications_trip ON notifications(trip_id, created_at DESC);
CREATE TABLE IF NOT EXISTS notification_outbox (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  event_id TEXT,
  channel TEXT NOT NULL,
  dedupe_key TEXT NOT NULL UNIQUE,
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  meta_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'pending',
  attempts INTEGER NOT NULL DEFAULT 0,
  next_attempt_at TEXT NOT NULL,
  last_error TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_outbox_due ON notification_outbox(status, next_attempt_at);
CREATE TABLE IF NOT EXISTS worker_locks (
  name TEXT PRIMARY KEY,
  owner TEXT NOT NULL DEFAULT '',
  expires_at TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS push_subscriptions (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  endpoint TEXT NOT NULL UNIQUE,
  p256dh TEXT NOT NULL,
  auth TEXT NOT NULL,
  user_agent TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  last_success_at TEXT NOT NULL DEFAULT '',
  last_error TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_push_sub_trip ON push_subscriptions(trip_id);
CREATE TABLE IF NOT EXISTS trip_calendar_tokens (
  trip_id TEXT PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
  token TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calendar_matches (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  confirmation TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  event_start TEXT NOT NULL DEFAULT '',
  event_end TEXT NOT NULL DEFAULT '',
  fields_json TEXT NOT NULL DEFAULT '{}',
  current_json TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'pending',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_calendar_matches_trip ON calendar_matches(trip_id, status);
CREATE TABLE IF NOT EXISTS trip_calendar_connections (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  name TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL,
  auto_refresh INTEGER NOT NULL DEFAULT 1,
  last_fetched_at TEXT NOT NULL DEFAULT '',
  last_status TEXT NOT NULL DEFAULT '',
  last_error TEXT NOT NULL DEFAULT '',
  last_events INTEGER NOT NULL DEFAULT 0,
  last_matches INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_calendar_conn_trip ON trip_calendar_connections(trip_id, created_at);
CREATE TABLE IF NOT EXISTS trip_day_notes (
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  day_index INTEGER NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  PRIMARY KEY (trip_id, day_index)
);
CREATE TABLE IF NOT EXISTS booking_handoffs (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  provider TEXT NOT NULL,
  target_url TEXT NOT NULL,
  params_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_booking_handoffs_trip ON booking_handoffs(trip_id, created_at DESC);
CREATE TABLE IF NOT EXISTS user_feedback (
  id TEXT PRIMARY KEY,
  trip_id TEXT REFERENCES trips(id) ON DELETE SET NULL,
  area TEXT NOT NULL DEFAULT 'trip',
  rating TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT '',
  context_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_user_feedback_trip ON user_feedback(trip_id, created_at DESC);
CREATE TABLE IF NOT EXISTS trip_multicity (
  trip_id TEXT PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
  plan_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS provider_quotes (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  item_ref TEXT NOT NULL,
  provider TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK (source_type IN ('live','estimate','unavailable')),
  price REAL CHECK (price IS NULL OR price >= 0),
  currency TEXT,
  deep_link TEXT,
  note TEXT NOT NULL DEFAULT '',
  fetched_at TEXT NOT NULL,
  expires_at TEXT,
  raw_json TEXT NOT NULL DEFAULT '{}',
  UNIQUE(trip_id, item_ref, provider)
);
CREATE INDEX IF NOT EXISTS idx_quotes_trip ON provider_quotes(trip_id, item_ref);
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS magic_links (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TEXT NOT NULL,
  used_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TEXT NOT NULL,
  revoked_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE TABLE IF NOT EXISTS trip_members (
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('owner','editor','viewer')),
  added_at TEXT NOT NULL,
  PRIMARY KEY (trip_id, user_id)
);
CREATE TABLE IF NOT EXISTS trip_invites (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('editor','viewer')),
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TEXT NOT NULL,
  accepted_by TEXT,
  accepted_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_invites_trip ON trip_invites(trip_id);
CREATE TABLE IF NOT EXISTS trip_inbound_tokens (
  trip_id TEXT PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
  token TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trip_comments (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_comments_trip ON trip_comments(trip_id, created_at);
CREATE TABLE IF NOT EXISTS flight_status (
  trip_id TEXT PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
  status TEXT NOT NULL,
  delay_min INTEGER NOT NULL DEFAULT 0,
  gate TEXT NOT NULL DEFAULT '',
  terminal TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'manual',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trip_votes (
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  option_ref TEXT NOT NULL,
  choice TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (trip_id, user_id, option_ref)
);
"""

# ── v3 additive migration: TripWise 4.0 agent foundation ─────────────────────
AGENT_DDL = """
CREATE TABLE IF NOT EXISTS trip_agent_briefs (
  trip_id TEXT PRIMARY KEY REFERENCES trips(id) ON DELETE CASCADE,
  autonomy_level INTEGER NOT NULL DEFAULT 1 CHECK (autonomy_level BETWEEN 0 AND 1),
  brief_json TEXT NOT NULL DEFAULT '{}',
  quiet_hours_json TEXT NOT NULL DEFAULT '{}',
  limits_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_missions (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL,
  goal_json TEXT NOT NULL DEFAULT '{}',
  schedule_json TEXT NOT NULL DEFAULT '{}',
  budget_json TEXT NOT NULL DEFAULT '{}',
  created_by TEXT,
  created_auth_mode TEXT,
  updated_by TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  last_run_at TEXT,
  next_run_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_agent_missions_trip_status ON agent_missions(trip_id, status);
CREATE TABLE IF NOT EXISTS agent_runs (
  id TEXT PRIMARY KEY,
  mission_id TEXT REFERENCES agent_missions(id) ON DELETE SET NULL,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  actor_user_id TEXT,
  actor_role TEXT,
  auth_mode TEXT,
  trigger TEXT NOT NULL,
  status TEXT NOT NULL,
  workflow TEXT NOT NULL,
  mode TEXT,
  model TEXT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  steps INTEGER NOT NULL DEFAULT 0,
  tool_calls INTEGER NOT NULL DEFAULT 0,
  tokens_in INTEGER,
  tokens_out INTEGER,
  cost_usd REAL,
  cost_reported INTEGER NOT NULL DEFAULT 0,
  error_code TEXT,
  error_message TEXT,
  trace_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_agent_runs_trip_time ON agent_runs(trip_id, started_at);
CREATE INDEX IF NOT EXISTS idx_agent_runs_mission ON agent_runs(mission_id);
CREATE TABLE IF NOT EXISTS agent_tool_calls (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  tool_name TEXT NOT NULL,
  permission TEXT NOT NULL,
  status TEXT NOT NULL,
  args_redacted_json TEXT,
  evidence_id TEXT,
  result_summary TEXT,
  duration_ms INTEGER,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_tool_calls_run ON agent_tool_calls(run_id);
CREATE INDEX IF NOT EXISTS idx_agent_tool_calls_trip ON agent_tool_calls(trip_id, created_at);
CREATE TABLE IF NOT EXISTS agent_evidence (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL,
  provider TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK (source_type IN ('live','official','estimate','unknown')),
  source_url TEXT,
  label TEXT NOT NULL DEFAULT '',
  value TEXT NOT NULL DEFAULT '',
  raw_json TEXT NOT NULL DEFAULT '{}',
  method TEXT NOT NULL,
  fetched_at TEXT NOT NULL,
  freshness_seconds INTEGER,
  expires_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agent_evidence_trip ON agent_evidence(trip_id, created_at);
CREATE TABLE IF NOT EXISTS agent_proposals (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  mission_id TEXT REFERENCES agent_missions(id) ON DELETE SET NULL,
  run_id TEXT REFERENCES agent_runs(id) ON DELETE SET NULL,
  status TEXT NOT NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  summary TEXT NOT NULL,
  why TEXT NOT NULL,
  confidence TEXT NOT NULL,
  evidence_ids_json TEXT NOT NULL DEFAULT '[]',
  patch_json TEXT NOT NULL DEFAULT '{}',
  impacts_json TEXT NOT NULL DEFAULT '{}',
  diff_json TEXT NOT NULL DEFAULT '{}',
  model_narrative TEXT,
  preview_hash TEXT NOT NULL,
  base_revision_seq INTEGER NOT NULL,
  policy_version TEXT NOT NULL DEFAULT '',
  expires_at TEXT,
  created_by TEXT,
  created_auth_mode TEXT,
  created_at TEXT NOT NULL,
  resolved_at TEXT,
  resolved_by TEXT,
  applied_revision_id TEXT,
  reject_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_agent_proposals_trip_status ON agent_proposals(trip_id, status);
CREATE INDEX IF NOT EXISTS idx_agent_proposals_hash ON agent_proposals(trip_id, preview_hash);
CREATE TABLE IF NOT EXISTS agent_jobs (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  dedupe_key TEXT,
  due_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',
  attempts INTEGER NOT NULL DEFAULT 0,
  lease_until TEXT,
  locked_by TEXT,
  payload_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(trip_id, kind, dedupe_key, due_at)
);
CREATE INDEX IF NOT EXISTS idx_agent_jobs_due ON agent_jobs(status, due_at);
CREATE INDEX IF NOT EXISTS idx_agent_jobs_trip ON agent_jobs(trip_id);
CREATE TABLE IF NOT EXISTS agent_watch_state (
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  watch_key TEXT NOT NULL,
  last_checked_at TEXT,
  last_value_json TEXT,
  last_notified_at TEXT,
  cooldown_until TEXT,
  PRIMARY KEY (trip_id, watch_key)
);
CREATE TABLE IF NOT EXISTS agent_events (
  id TEXT PRIMARY KEY,
  trip_id TEXT NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL,
  type TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(trip_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_agent_events_trip_seq ON agent_events(trip_id, seq);
"""


# Ordered additive migrations. Fresh databases start at 0 and apply every entry;
# existing v2 databases keep their tables and only apply the new agent migration.
def _migration_v2_baseline(conn: sqlite3.Connection) -> None:
    _execute_script(conn, DDL)
    for table, column, ddl in (
        ("expenses", "paid_by", "TEXT NOT NULL DEFAULT ''"),
        ("expenses", "split_with_json", "TEXT NOT NULL DEFAULT '[]'"),
        ("notification_outbox", "claimed_by", "TEXT NOT NULL DEFAULT ''"),
        ("notification_outbox", "claimed_until", "TEXT NOT NULL DEFAULT ''"),
    ):
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _migration_v3_agent(conn: sqlite3.Connection) -> None:
    _execute_script(conn, AGENT_DDL)


MIGRATIONS = [
    (2, "v2 baseline tables", _migration_v2_baseline),
    (3, "v3 agent foundation tables", _migration_v3_agent),
]


def _execute_script(conn: sqlite3.Connection, script: str) -> None:
    """Execute a DDL script statement by statement so it can run inside a transaction."""
    buffer = ""
    for line in script.splitlines(True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            stmt = buffer.strip()
            if stmt:
                conn.execute(stmt)
            buffer = ""
    tail = buffer.strip()
    if tail:
        conn.execute(tail)


def _schema_version(conn: sqlite3.Connection) -> int:
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_meta'"
    ).fetchone()
    if not exists:
        return 0
    row = conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()
    if not row:
        return 0
    try:
        return int(row["value"] if isinstance(row, sqlite3.Row) else row[0])
    except (TypeError, ValueError):
        return 0


def _backup_before_migration(conn: sqlite3.Connection, from_version: int) -> Optional[Path]:
    """Create a SQLite backup copy beside the database before an additive schema upgrade."""
    raw = os.environ.get("TRIPWISE_BACKUP_ON_MIGRATE", "1").strip().lower()
    if raw in ("0", "false", "no", "off"):
        return None
    src = db_path()
    if not src.exists():
        return None
    out_dir = src.parent / "migration_backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = re.sub(r"[^0-9A-Za-z]+", "", clock.iso())
    dest = out_dir / f"{src.name}.pre-v{SCHEMA_VERSION}-from-v{from_version}-{stamp}.bak"
    target = sqlite3.connect(str(dest))
    try:
        conn.backup(target)
    finally:
        target.close()
    return dest


def db_path() -> Path:
    raw = os.environ.get("TRIPWISE_DB", "").strip()
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parent.parent / "data" / "tripwise.db"


def uploads_dir() -> Path:
    raw = os.environ.get("TRIPWISE_UPLOADS", "").strip()
    if raw:
        return Path(raw)
    return db_path().parent / "uploads"


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        current = _schema_version(conn)
        if current < SCHEMA_VERSION:
            has_tables = bool(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT IN ('schema_meta') LIMIT 1"
            ).fetchone())
            if has_tables:
                _backup_before_migration(conn, current)
            for version, _name, migrate in MIGRATIONS:
                if current >= version:
                    continue
                conn.execute("BEGIN IMMEDIATE")
                try:
                    migrate(conn)
                    conn.execute(
                        "INSERT INTO schema_meta(key, value) VALUES('schema_version', ?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (str(version),),
                    )
                    conn.execute("COMMIT")
                    current = version
                except Exception:
                    try:
                        conn.execute("ROLLBACK")
                    except Exception:
                        pass
                    raise
        try:
            _repair_stored_trips(conn)
        except Exception:
            pass
        try:
            _migrate_legacy_data(conn)
        except Exception:
            pass
    finally:
        conn.close()


_BARCELONA_SAMPLE_HOTEL_HINTS = ("casa fuster", "hotel arts barcelona")


def _destination_is_barcelona(state: dict[str, Any]) -> bool:
    blob = f"{state.get('destination', '')} {state.get('title', '')}".lower()
    return "barcelona" in blob or "costa brava" in blob


def _hotel_from_itinerary(state: dict[str, Any]) -> dict[str, Any] | None:
    """Read the hotel actually named in the trip's own check-in item."""
    for day in (state.get("itinerary") or {}).get("days") or []:
        for item in day.get("items") or []:
            activity = str(item.get("activity") or "")
            location = str(item.get("location") or "")
            blob = f"{activity} {location}".lower()
            if item.get("kind") != "stay" and "check in" not in blob and "check-in" not in blob:
                continue
            name = ""
            match = re.search(r"(?i)check[\s-]*in(?:\s+at)?\s+(.+?)(?:\s*\(|$)", activity)
            if match:
                name = match.group(1).strip(" .,-–—")
            if not name or name.lower() in ("hotel", "the hotel", "your hotel", "a hotel"):
                first = location.split(",")[0].strip()
                if any(word in first.lower() for word in ("hotel", "riad", "hostel", "resort", "apartment", "apartments")):
                    name = first
            if not name or name.lower() in ("hotel", "the hotel", "your hotel", "check in", "check-in"):
                continue
            cost = 0.0
            try:
                cost = float(item.get("cost") or 0)
            except (TypeError, ValueError):
                cost = 0.0
            return {"name": name[:120], "pricePerNight": cost if cost > 0 else None, "location": location}
    return None


def _repair_cross_city_hotel(state: dict[str, Any]) -> dict[str, Any] | None:
    """If a non-Barcelona trip carries a bundled Barcelona sample hotel, replace it with the hotel named in the plan."""
    if _destination_is_barcelona(state):
        return None
    hotel = (state.get("selections") or {}).get("hotel") or {}
    name = str(hotel.get("name") or "").strip()
    if not name or not any(hint in name.lower() for hint in _BARCELONA_SAMPLE_HOTEL_HINTS):
        return None
    if hotel.get("confirmation"):
        return None
    candidate = _hotel_from_itinerary(state)
    if not candidate:
        return None
    try:
        from datetime import date
        nights = (date.fromisoformat(state["dateTo"]) - date.fromisoformat(state["dateFrom"])).days
    except Exception:
        nights = int(hotel.get("nights") or 0)
    nights = nights if nights > 0 else int(hotel.get("nights") or 0)
    price = float(candidate.get("pricePerNight") or hotel.get("pricePerNight") or 0)
    old_name = name
    new_hotel = {
        "name": candidate["name"],
        "neighborhood": "",
        "roomType": "Room",
        "pricePerNight": round(price, 2),
        "nights": nights,
        "total": round(price * nights, 2),
        "currency": hotel.get("currency") or state.get("currency") or "USD",
        "rating": hotel.get("rating"),
        "amenities": [],
        "checkIn": hotel.get("checkIn") or state.get("dateFrom"),
        "checkOut": hotel.get("checkOut") or state.get("dateTo"),
    }
    new_hotel = {k: v for k, v in new_hotel.items() if v is not None}
    state.setdefault("selections", {})["hotel"] = new_hotel
    snap = state.get("legacySnapshot")
    if isinstance(snap, dict) and snap:
        hotels_key = "ht" if isinstance(snap.get("ht"), list) else ("hotels" if isinstance(snap.get("hotels"), list) else None)
        sel_key = "sh" if "sh" in snap else ("selectedHotel" if "selectedHotel" in snap else None)
        if hotels_key and snap.get(hotels_key):
            idx = snap.get(sel_key) if isinstance(snap.get(sel_key), int) else 0
            hotels = snap[hotels_key]
            if 0 <= idx < len(hotels) and isinstance(hotels[idx], dict):
                entry = hotels[idx]
                if hotels_key == "ht":
                    entry.update({"nm": candidate["name"], "ty": "Room", "nb": "", "pn": new_hotel["pricePerNight"], "am": []})
                else:
                    entry.update({"name": candidate["name"], "type": "Room", "neighborhood": "", "pricePerNight": new_hotel["pricePerNight"], "amenities": []})
                entry.pop("lat", None)
                entry.pop("lng", None)
    state.pop("claims", None)
    return {"hotel": {"before": old_name, "after": candidate["name"]},
            "pricePerNight": {"before": hotel.get("pricePerNight"), "after": new_hotel["pricePerNight"]},
            "total": {"before": hotel.get("total"), "after": new_hotel["total"]}}


def _repair_stored_trips(conn: sqlite3.Connection) -> int:
    rows = conn.execute("SELECT id, state_json FROM trips").fetchall()
    repaired = 0
    for row in rows:
        try:
            state = json.loads(row["state_json"])
        except Exception:
            continue
        diff = _repair_cross_city_hotel(state)
        if not diff:
            continue
        state["updatedAt"] = clock.iso()
        seq = _latest_seq(conn, row["id"]) + 1
        _insert_revision(conn, row["id"], seq, "Fixed hotel for destination", "manual", state, diff)
        conn.execute("UPDATE trips SET state_json=?, updated_at=? WHERE id=?",
                     (json.dumps(state, ensure_ascii=False), state["updatedAt"], row["id"]))
        repaired += 1
    return repaired


def _migrate_legacy_data(conn: sqlite3.Connection) -> int:
    """Idempotent data migrations for older saved trips/expenses (currency codes, trip-base expense amounts)."""
    from services import currency_service
    rows = conn.execute("SELECT id, state_json FROM trips").fetchall()
    migrated = 0
    for row in rows:
        try:
            state = json.loads(row["state_json"])
        except Exception:
            continue
        if not isinstance(state, dict):
            continue
        tid = row["id"]
        changed = False
        budget = state.setdefault("budget", {}) if isinstance(state.get("budget"), dict) or state.get("budget") is None else {}
        trip_ccy = currency_service.normalize_code(budget.get("currency") or state.get("currency") or "USD")
        if budget.get("currency") != trip_ccy:
            budget["currency"] = trip_ccy
            changed = True
        if state.get("currency") != trip_ccy:
            state["currency"] = trip_ccy
            changed = True
        sel = state.get("selections") if isinstance(state.get("selections"), dict) else {}
        for section in ("flight", "hotel", "car"):
            item = sel.get(section)
            if isinstance(item, dict) and item.get("currency"):
                nc = currency_service.normalize_code(item.get("currency"), trip_ccy)
                if nc != item.get("currency"):
                    item["currency"] = nc
                    changed = True
        for a in sel.get("attractions") or []:
            if isinstance(a, dict) and a.get("currency"):
                nc = currency_service.normalize_code(a.get("currency"), trip_ccy)
                if nc != a.get("currency"):
                    a["currency"] = nc
                    changed = True
        exp_changed = 0
        for e in conn.execute("SELECT id, amount, currency, amount_base FROM expenses WHERE trip_id=?", (tid,)).fetchall():
            cur = currency_service.normalize_code(e["currency"], trip_ccy)
            new_base = currency_service.convert(float(e["amount"] or 0), cur, trip_ccy)
            if cur != e["currency"] or abs(float(e["amount_base"] or 0) - new_base) > 0.005:
                conn.execute("UPDATE expenses SET currency=?, amount_base=? WHERE id=?", (cur, new_base, e["id"]))
                exp_changed += 1
        if not changed and not exp_changed:
            continue
        state["updatedAt"] = clock.iso()
        seq = _latest_seq(conn, tid) + 1
        diff = {"migration": "legacy_data_normalized", "currency": trip_ccy, "expensesUpdated": exp_changed}
        _insert_revision(conn, tid, seq, "Migrated legacy data format", "manual", state, diff)
        conn.execute("UPDATE trips SET state_json=?, updated_at=? WHERE id=?",
                     (json.dumps(state, ensure_ascii=False), state["updatedAt"], tid))
        migrated += 1
    return migrated


@contextmanager
def tx() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()


def _uid() -> str:
    return uuid.uuid4().hex


def _validate_state(state: dict[str, Any], trip_id: str | None = None) -> dict[str, Any]:
    raw = dict(state or {})
    if trip_id:
        raw["id"] = trip_id
    if not raw.get("id"):
        raw["id"] = _uid()
    model = TripState.model_validate(raw)
    normalized = model.model_dump(mode="json")
    return normalized


def _revision_summary(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "tripId": row["trip_id"],
        "seq": row["seq"],
        "label": row["label"],
        "source": row["source"],
        "diff": json.loads(row["diff_json"] or "{}"),
        "createdAt": row["created_at"],
    }


def _latest_seq(conn: sqlite3.Connection, trip_id: str) -> int:
    row = conn.execute("SELECT COALESCE(MAX(seq), 0) AS s FROM trip_revisions WHERE trip_id=?", (trip_id,)).fetchone()
    return int(row["s"] if row else 0)


def _insert_revision(conn: sqlite3.Connection, trip_id: str, seq: int, label: str,
                     source: str, state: dict[str, Any], diff: dict[str, Any] | None = None) -> dict[str, Any]:
    rid = _uid()
    created = clock.iso()
    conn.execute(
        "INSERT INTO trip_revisions(id, trip_id, seq, label, source, state_json, diff_json, created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (rid, trip_id, seq, label, source, json.dumps(state, ensure_ascii=False),
         json.dumps(diff or {}, ensure_ascii=False), created),
    )
    return {"id": rid, "tripId": trip_id, "seq": seq, "label": label, "source": source,
            "diff": diff or {}, "createdAt": created}


def _upsert_trip_row(conn: sqlite3.Connection, state: dict[str, Any], created_at: str | None = None,
                     updated_at: str | None = None) -> None:
    now = clock.iso()
    created = created_at or state.get("createdAt") or now
    updated = updated_at or now
    state["createdAt"] = created
    state["updatedAt"] = updated
    conn.execute(
        "INSERT INTO trips(id, title, status, origin, destination, date_from, date_to, state_json, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET title=excluded.title, status=excluded.status, origin=excluded.origin, "
        "destination=excluded.destination, date_from=excluded.date_from, date_to=excluded.date_to, "
        "state_json=excluded.state_json, updated_at=excluded.updated_at",
        (state["id"], state["title"], state.get("status", "draft"), state.get("origin", ""),
         state.get("destination", ""), state.get("dateFrom"), state.get("dateTo"),
         json.dumps(state, ensure_ascii=False), created, updated),
    )


def create_trip(state: dict[str, Any], *, label: str = "Created", source: str = "manual") -> dict[str, Any]:
    normalized = _validate_state(state)
    with tx() as conn:
        _upsert_trip_row(conn, normalized)
        _insert_revision(conn, normalized["id"], 1, label, source, normalized, {})
    normalized["revisionSeq"] = 1
    return normalized


def list_trips(status: Optional[str] = None) -> list[dict[str, Any]]:
    conn = connect()
    try:
        if status:
            rows = conn.execute(
                "SELECT t.*, (SELECT COALESCE(MAX(seq),0) FROM trip_revisions r WHERE r.trip_id=t.id) AS rev FROM trips t "
                "WHERE t.status=? ORDER BY t.updated_at DESC", (status,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT t.*, (SELECT COALESCE(MAX(seq),0) FROM trip_revisions r WHERE r.trip_id=t.id) AS rev FROM trips t "
                "ORDER BY t.updated_at DESC"
            ).fetchall()
        out = []
        for row in rows:
            state = json.loads(row["state_json"])
            legacy = state.get("legacySnapshot") if isinstance(state.get("legacySnapshot"), dict) else {}
            planning_mode = state.get("planningMode") or legacy.get("serverMode") or legacy.get("sm") or ("sample" if (state.get("demoVariant") or row["id"] == "sample_bca_5d") else "")
            out.append({
                "id": row["id"], "title": row["title"], "status": row["status"],
                "planningMode": planning_mode,
                "origin": row["origin"], "destination": row["destination"],
                "dateFrom": row["date_from"], "dateTo": row["date_to"],
                "currency": state.get("currency", "USD"),
                "budgetTotal": (state.get("budget") or {}).get("total"),
                "travelers": state.get("travelers"),
                "createdAt": row["created_at"], "updatedAt": row["updated_at"],
                "revisionSeq": int(row["rev"] or 0),
            })
        return out
    finally:
        conn.close()


def get_trip_state(trip_id: str) -> dict[str, Any]:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM trips WHERE id=?", (trip_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Trip {trip_id} not found")
        state = json.loads(row["state_json"])
        state["id"] = row["id"]
        state["revisionSeq"] = _latest_seq(conn, trip_id)
        return state
    finally:
        conn.close()


def save_trip(trip_id: str, state: dict[str, Any], *, label: str = "Updated", source: str = "manual",
              base_revision_seq: Optional[int] = None, diff: dict[str, Any] | None = None) -> dict[str, Any]:
    normalized = _validate_state(state, trip_id)
    with tx() as conn:
        row = conn.execute("SELECT * FROM trips WHERE id=?", (trip_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Trip {trip_id} not found")
        current_seq = _latest_seq(conn, trip_id)
        if base_revision_seq is not None and int(base_revision_seq) != current_seq:
            raise StaleRevisionError(
                f"Expected revision {base_revision_seq}, current is {current_seq}",
                details={"currentRevisionSeq": current_seq, "baseRevisionSeq": base_revision_seq},
            )
        prev_state = json.loads(row["state_json"])
        normalized["createdAt"] = prev_state.get("createdAt") or row["created_at"] or clock.iso()
        _upsert_trip_row(conn, normalized, created_at=normalized["createdAt"], updated_at=clock.iso())
        rev = _insert_revision(conn, trip_id, current_seq + 1, label, source, normalized, diff)
    normalized["revisionSeq"] = rev["seq"]
    return {"trip": normalized, "revision": rev, "diff": diff or {}}


def delete_trip(trip_id: str) -> None:
    with tx() as conn:
        row = conn.execute("SELECT id FROM trips WHERE id=?", (trip_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Trip {trip_id} not found")
        conn.execute("DELETE FROM trips WHERE id=?", (trip_id,))


def duplicate_trip(trip_id: str, title: Optional[str] = None) -> dict[str, Any]:
    state = get_trip_state(trip_id)
    state.pop("revisionSeq", None)
    state["id"] = _uid()
    if title:
        state["title"] = title
    else:
        state["title"] = f"{state.get('title', 'Trip')} (copy)"
    state.pop("createdAt", None)
    state.pop("updatedAt", None)
    return create_trip(state, label="Duplicated", source="manual")


def list_revisions(trip_id: str) -> list[dict[str, Any]]:
    conn = connect()
    try:
        if not conn.execute("SELECT id FROM trips WHERE id=?", (trip_id,)).fetchone():
            raise NotFoundError(f"Trip {trip_id} not found")
        rows = conn.execute(
            "SELECT * FROM trip_revisions WHERE trip_id=? ORDER BY seq DESC", (trip_id,)
        ).fetchall()
        return [_revision_summary(r) for r in rows]
    finally:
        conn.close()


def restore_revision(trip_id: str, revision_id: str, *, base_revision_seq: Optional[int] = None) -> dict[str, Any]:
    conn = connect()
    try:
        if not conn.execute("SELECT id FROM trips WHERE id=?", (trip_id,)).fetchone():
            raise NotFoundError(f"Trip {trip_id} not found")
        row = conn.execute(
            "SELECT * FROM trip_revisions WHERE id=? AND trip_id=?", (revision_id, trip_id)
        ).fetchone()
        if not row:
            raise NotFoundError(f"Revision {revision_id} not found")
        state = json.loads(row["state_json"])
        label = f"Restored: {row['label']}"
    finally:
        conn.close()
    return save_trip(trip_id, state, label=label, source="manual", base_revision_seq=base_revision_seq)


def undo_trip(trip_id: str, *, base_revision_seq: Optional[int] = None) -> dict[str, Any]:
    conn = connect()
    try:
        if not conn.execute("SELECT id FROM trips WHERE id=?", (trip_id,)).fetchone():
            raise NotFoundError(f"Trip {trip_id} not found")
        rows = conn.execute(
            "SELECT * FROM trip_revisions WHERE trip_id=? ORDER BY seq DESC LIMIT 2", (trip_id,)
        ).fetchall()
        if len(rows) < 2:
            raise NothingToUndoError("No earlier revision to undo to")
        current, previous = rows[0], rows[1]
        state = json.loads(previous["state_json"])
        label = f"Undo: {current['label']}"
        current_seq = int(current["seq"])
    finally:
        conn.close()
    if base_revision_seq is None:
        base_revision_seq = current_seq
    return save_trip(trip_id, state, label=label, source="manual", base_revision_seq=base_revision_seq)


def export_trip(trip_id: str) -> dict[str, Any]:
    state = get_trip_state(trip_id)
    state.pop("revisionSeq", None)
    return {"version": 2, "exportedAt": clock.iso(), "trip": state}


def import_trip(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise TripWiseError("Import payload must be an object", code="invalid_export", status_code=422)
    state = payload.get("trip") if isinstance(payload.get("trip"), dict) else payload
    if not isinstance(state, dict) or not state.get("itinerary") or not state.get("title"):
        raise TripWiseError("Invalid export payload", code="invalid_export", status_code=422)
    raw = dict(state)
    raw["id"] = _uid()
    raw.pop("revisionSeq", None)
    raw.pop("createdAt", None)
    raw.pop("updatedAt", None)
    try:
        return create_trip(raw, label="Imported", source="import")
    except Exception as exc:
        if isinstance(exc, TripWiseError):
            raise
        raise TripWiseError(f"Invalid export payload: {exc}", code="invalid_export", status_code=422) from exc


_BACKUP_AGENT_TABLES = (
    "trip_agent_briefs", "agent_missions", "agent_runs", "agent_tool_calls",
    "agent_evidence", "agent_proposals", "agent_jobs", "agent_watch_state", "agent_events",
)


def export_backup() -> dict[str, Any]:
    conn = connect()
    try:
        trips = []
        for row in conn.execute("SELECT state_json FROM trips ORDER BY created_at"):
            st = json.loads(row["state_json"])
            st.pop("revisionSeq", None)
            trips.append(st)
        memories = [dict(r) for r in conn.execute("SELECT * FROM profile_memories ORDER BY key").fetchall()]
        settings = {}
        for r in conn.execute("SELECT key, value_json FROM app_settings").fetchall():
            settings[r["key"]] = json.loads(r["value_json"])
        agent = {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t}").fetchall()]
                 for t in _BACKUP_AGENT_TABLES}
        return {"version": 2, "exportedAt": clock.iso(), "trips": trips, "memories": memories,
                "settings": settings, "agent": agent}
    finally:
        conn.close()


def restore_backup(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("trips"), list):
        raise TripWiseError("Invalid backup payload", code="invalid_export", status_code=422)
    trips_restored = 0
    restored_ids: set[str] = set()
    now = clock.iso()
    for raw in payload.get("trips", []):
        try:
            normalized = _validate_state(raw)
        except Exception as exc:
            raise TripWiseError(f"Invalid trip in backup: {exc}", code="invalid_export", status_code=422) from exc
        with tx() as conn:
            exists = conn.execute("SELECT id FROM trips WHERE id=?", (normalized["id"],)).fetchone()
            if exists:
                _upsert_trip_row(conn, normalized, created_at=normalized.get("createdAt"), updated_at=now)
                seq = _latest_seq(conn, normalized["id"]) + 1
                _insert_revision(conn, normalized["id"], seq, "Restored from backup", "import", normalized, {})
            else:
                _upsert_trip_row(conn, normalized, created_at=normalized.get("createdAt") or now, updated_at=now)
                _insert_revision(conn, normalized["id"], 1, "Restored from backup", "import", normalized, {})
        trips_restored += 1
        restored_ids.add(str(normalized["id"]))
    for m in payload.get("memories", []) or []:
        upsert_memory({
            "key": m.get("key"), "value": m.get("value", ""), "source_trip_id": m.get("source_trip_id"),
            "confidence": m.get("confidence", 0.7), "user_edited": bool(m.get("user_edited", 0)),
            "enabled": bool(m.get("enabled", 1)),
        })
    for key, value in (payload.get("settings") or {}).items():
        set_setting(key, value)
    agent_payload = payload.get("agent") if isinstance(payload.get("agent"), dict) else {}
    for table in _BACKUP_AGENT_TABLES:
        rows = agent_payload.get(table)
        if not isinstance(rows, list) or not rows:
            continue
        with tx() as conn:
            cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
            for row in rows:
                if not isinstance(row, dict):
                    continue
                trip_id = row.get("trip_id")
                if trip_id is not None and str(trip_id) not in restored_ids:
                    continue
                use = [c for c in cols if c in row]
                if not use:
                    continue
                placeholders = ",".join("?" for _ in use)
                conn.execute(
                    f"INSERT OR REPLACE INTO {table} ({','.join(use)}) VALUES ({placeholders})",
                    tuple(row[c] for c in use),
                )
    return {"ok": True, "tripsRestored": trips_restored}


# ── settings ────────────────────────────────────────────────────────────────
def get_settings() -> dict[str, Any]:
    conn = connect()
    try:
        out = {}
        for r in conn.execute("SELECT key, value_json FROM app_settings").fetchall():
            out[r["key"]] = json.loads(r["value_json"])
        return out
    finally:
        conn.close()


def set_setting(key: str, value: Any) -> None:
    with tx() as conn:
        conn.execute(
            "INSERT INTO app_settings(key, value_json, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at",
            (key, json.dumps(value, ensure_ascii=False), clock.iso()),
        )


# ── memories ────────────────────────────────────────────────────────────────
def _memory_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"], "key": row["key"], "value": row["value"],
        "sourceTripId": row["source_trip_id"], "confidence": row["confidence"],
        "userEdited": bool(row["user_edited"]), "enabled": bool(row["enabled"]),
    }


def list_memories() -> list[dict[str, Any]]:
    conn = connect()
    try:
        return [_memory_dict(r) for r in conn.execute("SELECT * FROM profile_memories ORDER BY key").fetchall()]
    finally:
        conn.close()


def upsert_memory(data: dict[str, Any], memory_id: Optional[str] = None) -> dict[str, Any]:
    key = str(data.get("key") or "").strip()
    if not key:
        raise TripWiseError("Memory key is required", code="invalid_schema", status_code=422)
    now = clock.iso()
    with tx() as conn:
        existing = conn.execute("SELECT * FROM profile_memories WHERE key=?", (key,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE profile_memories SET value=?, source_trip_id=?, confidence=?, user_edited=?, enabled=?, updated_at=? WHERE key=?",
                (str(data.get("value", existing["value"])),
                 data.get("source_trip_id", existing["source_trip_id"]),
                 float(data.get("confidence", existing["confidence"])),
                 int(bool(data.get("user_edited", existing["user_edited"]))),
                 int(bool(data.get("enabled", existing["enabled"]))), now, key),
            )
            row = conn.execute("SELECT * FROM profile_memories WHERE key=?", (key,)).fetchone()
        else:
            mid = memory_id or _uid()
            conn.execute(
                "INSERT INTO profile_memories(id, key, value, source_trip_id, confidence, user_edited, enabled, created_at, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (mid, key, str(data.get("value", "")), data.get("source_trip_id"),
                 float(data.get("confidence", 0.7)), int(bool(data.get("user_edited", False))),
                 int(bool(data.get("enabled", True))), now, now),
            )
            row = conn.execute("SELECT * FROM profile_memories WHERE id=?", (mid,)).fetchone()
        return _memory_dict(row)


def delete_memory(memory_id_or_key: str) -> None:
    with tx() as conn:
        cur = conn.execute("DELETE FROM profile_memories WHERE id=? OR key=?", (memory_id_or_key, memory_id_or_key))
        if cur.rowcount == 0:
            raise NotFoundError("Memory not found")


def insert_run(run: dict[str, Any]) -> dict[str, Any]:
    """Persist a RunMetrics row (tokens/cost stay null when not reported)."""
    rid = run.get("id") or _uid()
    created = run.get("createdAt") or clock.iso()
    with tx() as conn:
        conn.execute(
            "INSERT INTO runs(id, trip_id, mode, source, metrics_json, created_at) VALUES(?,?,?,?,?,?)",
            (rid, run.get("tripId"), run.get("mode", "sample"), run.get("source", "sample"),
             json.dumps({**run, "id": rid, "createdAt": created}, ensure_ascii=False), created),
        )
    return {**run, "id": rid, "createdAt": created}


def add_notification(trip_id: str, channel: str, status: str, title: str, body: str,
                     event_id: Optional[str] = None, detail: str = "") -> dict[str, Any]:
    import uuid as _uuid
    nid = _uuid.uuid4().hex
    now = clock.iso()
    with tx() as conn:
        conn.execute(
            "INSERT INTO notifications(id, trip_id, event_id, channel, status, title, body, detail, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (nid, trip_id, event_id, channel, status, title, body, detail or "", now),
        )
    return {"id": nid, "tripId": trip_id, "eventId": event_id, "channel": channel, "status": status,
            "title": title, "body": body, "detail": detail or "", "createdAt": now}


def list_notifications(trip_id: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
    conn = connect()
    try:
        if trip_id:
            rows = conn.execute("SELECT * FROM notifications WHERE trip_id=? ORDER BY created_at DESC LIMIT ?",
                                (trip_id, int(limit))).fetchall()
        else:
            rows = conn.execute("SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?",
                                (int(limit),)).fetchall()
        return [{
            "id": r["id"], "tripId": r["trip_id"], "eventId": r["event_id"], "channel": r["channel"],
            "status": r["status"], "title": r["title"], "body": r["body"], "detail": r["detail"],
            "createdAt": r["created_at"],
        } for r in rows]
    finally:
        conn.close()


def list_runs(trip_id: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
    conn = connect()
    try:
        if trip_id:
            rows = conn.execute("SELECT metrics_json FROM runs WHERE trip_id=? ORDER BY created_at DESC LIMIT ?",
                                (trip_id, limit)).fetchall()
        else:
            rows = conn.execute("SELECT metrics_json FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(r["metrics_json"]) for r in rows]
    finally:
        conn.close()


def row_count(table: str) -> int:
    allowed = {"trips", "trip_revisions", "trip_documents", "bookings", "watches",
               "trip_events", "expenses", "profile_memories", "claims", "runs", "shares", "notifications"}
    if table not in allowed:
        raise ValueError("invalid table")
    conn = connect()
    try:
        return int(conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"])
    finally:
        conn.close()

def _quote_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"], "tripId": row["trip_id"], "itemRef": row["item_ref"],
        "provider": row["provider"], "sourceType": row["source_type"],
        "price": row["price"], "currency": row["currency"],
        "deepLink": row["deep_link"], "note": row["note"],
        "fetchedAt": row["fetched_at"], "expiresAt": row["expires_at"],
    }


def list_provider_quotes(trip_id: str) -> list[dict[str, Any]]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM provider_quotes WHERE trip_id=? ORDER BY item_ref, provider", (trip_id,)
        ).fetchall()
        return [_quote_dict(r) for r in rows]
    finally:
        conn.close()


def upsert_provider_quote(trip_id: str, quote: dict[str, Any]) -> dict[str, Any]:
    item_ref = str(quote.get("itemRef") or "").strip()
    provider = str(quote.get("provider") or "").strip()
    if not item_ref or not provider:
        raise TripWiseError("Quote requires itemRef and provider", code="invalid_schema", status_code=422)
    now = clock.iso()
    with tx() as conn:
        row = conn.execute(
            "SELECT id FROM provider_quotes WHERE trip_id=? AND item_ref=? AND provider=?",
            (trip_id, item_ref, provider),
        ).fetchone()
        if row:
            qid = row["id"]
            conn.execute(
                "UPDATE provider_quotes SET source_type=?, price=?, currency=?, deep_link=?, note=?, "
                "fetched_at=?, expires_at=?, raw_json=? WHERE id=?",
                (quote.get("sourceType") or "live", quote.get("price"), quote.get("currency"),
                 quote.get("deepLink"), quote.get("note") or "", quote.get("fetchedAt") or now,
                 quote.get("expiresAt"), json.dumps(quote.get("raw") or {}, ensure_ascii=False), qid),
            )
        else:
            qid = _uid()
            conn.execute(
                "INSERT INTO provider_quotes(id, trip_id, item_ref, provider, source_type, price, currency, "
                "deep_link, note, fetched_at, expires_at, raw_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (qid, trip_id, item_ref, provider, quote.get("sourceType") or "live", quote.get("price"),
                 quote.get("currency"), quote.get("deepLink"), quote.get("note") or "",
                 quote.get("fetchedAt") or now, quote.get("expiresAt"),
                 json.dumps(quote.get("raw") or {}, ensure_ascii=False)),
            )
        saved = conn.execute("SELECT * FROM provider_quotes WHERE id=?", (qid,)).fetchone()
    return _quote_dict(saved)
