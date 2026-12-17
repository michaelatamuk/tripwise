"""Trip Brief schema validation and persistence (TW 4.0 M1.2 start)."""
from __future__ import annotations

import json
import os
import re
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from services import clock, store
from services.errors import NotFoundError, TripWiseError

SCHEMA_VERSION = "1.0"
AUTONOMY_MAX = 1
LIMIT_CAPS = {"maxSteps": (1, 10), "maxToolCalls": (0, 12), "maxSeconds": (5, 120), "modelCallQuotaPerDay": (0, 100)}
DEFAULT_LIMITS = {"maxSteps": 6, "maxToolCalls": 8, "maxSeconds": 30, "modelCallQuotaPerDay": 8}
ALLOWED_KEYS = {
    "schemaVersion", "tripId", "autonomyLevel", "goal", "origin", "dates", "travelers",
    "budget", "pace", "walkingLimitKmPerDay", "interests", "mustSee", "avoid",
    "lockedItemIds", "lockedDays", "quietHours", "limits", "memoryIds",
    "updatedAt", "createdAt", "expectedUpdatedAt",
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
CURRENCY_RE = re.compile(r"^[A-Za-z]{3}$")


def _invalid(message: str, field: str | None = None) -> TripWiseError:
    return TripWiseError(message, code="invalid_brief", status_code=422,
                         details={"field": field} if field else {})


def _clamp(value: Any, low: int, high: int, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _invalid(f"{field} must be a whole number", field)
    return max(low, min(high, value))


def _str_list(value: Any, field: str, max_items: int = 30) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise _invalid(f"{field} must be a list", field)
    if len(value) > max_items:
        raise _invalid(f"{field} is too long", field)
    out = []
    for item in value:
        if not isinstance(item, str):
            raise _invalid(f"{field} items must be text", field)
        text = item.strip()
        if text:
            out.append(text[:200])
    return out


def _validate_date(value: Any, field: str) -> str | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str) or not DATE_RE.match(value):
        raise _invalid(f"{field} must be YYYY-MM-DD", field)
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise _invalid(f"{field} is not a valid date", field) from exc
    return value


def default_quiet_hours() -> dict[str, str]:
    tz = os.environ.get("TRIPWISE_DEFAULT_TZ", "UTC").strip() or "UTC"
    try:
        ZoneInfo(tz)
    except ZoneInfoNotFoundError:
        tz = "UTC"
    return {"timezone": tz, "start": "22:00", "end": "07:00"}


def _validate_quiet_hours(value: Any) -> dict[str, str]:
    if value is None:
        return default_quiet_hours()
    if not isinstance(value, dict):
        raise _invalid("quietHours must be an object", "quietHours")
    unknown = set(value.keys()) - {"timezone", "start", "end"}
    if unknown:
        raise _invalid("Unknown quietHours field", "quietHours")
    tz = str(value.get("timezone") or "").strip()
    if not tz:
        raise _invalid("quietHours.timezone is required", "quietHours.timezone")
    try:
        ZoneInfo(tz)
    except ZoneInfoNotFoundError as exc:
        raise _invalid("Unknown timezone", "quietHours.timezone") from exc
    start = str(value.get("start") or "22:00").strip()
    end = str(value.get("end") or "07:00").strip()
    if not TIME_RE.match(start) or not TIME_RE.match(end):
        raise _invalid("Quiet hours must use HH:MM", "quietHours")
    return {"timezone": tz, "start": start, "end": end}


def _validate_limits(value: Any) -> dict[str, int]:
    if value is None:
        return dict(DEFAULT_LIMITS)
    if not isinstance(value, dict):
        raise _invalid("limits must be an object", "limits")
    unknown = set(value.keys()) - set(LIMIT_CAPS)
    if unknown:
        raise _invalid("Unknown limits field", "limits")
    out = dict(DEFAULT_LIMITS)
    for key, (low, high) in LIMIT_CAPS.items():
        if key in value and value[key] is not None:
            out[key] = _clamp(value[key], low, high, f"limits.{key}")
    return out


PREF_SETTING_KEY = "assistant_preferences"
PREF_FIELDS = ("goal", "pace", "walkingLimitKmPerDay", "quietHours")


def default_preferences() -> dict[str, Any]:
    return {
        "goal": "",
        "pace": "balanced",
        "walkingLimitKmPerDay": 6.0,
        "quietHours": default_quiet_hours(),
    }


def get_preferences() -> dict[str, Any]:
    """App-wide assistant defaults (work even when no trip is open)."""
    store.init_db()
    saved = store.get_settings().get(PREF_SETTING_KEY)
    out = default_preferences()
    if isinstance(saved, dict):
        if isinstance(saved.get("goal"), str):
            out["goal"] = saved["goal"].strip()[:2000]
        if saved.get("pace") in ("relaxed", "balanced", "full"):
            out["pace"] = saved["pace"]
        wl = saved.get("walkingLimitKmPerDay")
        if isinstance(wl, (int, float)) and not isinstance(wl, bool) and 0.5 <= wl <= 50:
            out["walkingLimitKmPerDay"] = float(wl)
        try:
            out["quietHours"] = _validate_quiet_hours(saved.get("quietHours"))
        except TripWiseError:
            pass
    return out


def _apply_preferences_to_existing(prefs: dict[str, Any]) -> None:
    """Keep existing trip briefs in sync with global assistant defaults."""
    store.init_db()
    now = clock.iso()
    with store.tx() as conn:
        rows = conn.execute("SELECT trip_id, brief_json FROM trip_agent_briefs").fetchall()
        for raw in rows:
            row = dict(raw)
            try:
                body = json.loads(row.get("brief_json") or "{}")
            except Exception:
                body = {}
            if not isinstance(body, dict):
                body = {}
            body["goal"] = prefs["goal"]
            body["pace"] = prefs["pace"]
            body["walkingLimitKmPerDay"] = prefs["walkingLimitKmPerDay"]
            body["updatedAt"] = now
            conn.execute(
                "UPDATE trip_agent_briefs SET brief_json=?, quiet_hours_json=?, updated_at=? WHERE trip_id=?",
                (json.dumps(body, ensure_ascii=False), json.dumps(prefs["quietHours"], ensure_ascii=False), now, row["trip_id"]),
            )


def put_preferences(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise _invalid("Preferences must be an object")
    unknown = set(payload.keys()) - set(PREF_FIELDS)
    if unknown:
        raise _invalid(f"Unknown preference field: {sorted(unknown)[0]}")
    base = {
        "autonomyLevel": 1,
        "goal": "",
        "origin": "",
        "dates": {"from": None, "to": None, "flexible": "none"},
        "travelers": {"adults": 1, "children": 0},
        "budget": {"total": 0, "currency": "USD", "hardCap": False},
        "pace": "balanced",
        "walkingLimitKmPerDay": 6.0,
        "interests": [],
        "mustSee": [],
        "avoid": [],
        "lockedItemIds": [],
        "lockedDays": [],
        "quietHours": dict(prefs["quietHours"]),
        "limits": dict(DEFAULT_LIMITS),
        "memoryIds": [],
    }
    validated = validate_brief("__global__", payload, base)
    out = {key: validated[key] for key in PREF_FIELDS}
    store.set_setting(PREF_SETTING_KEY, out)
    _apply_preferences_to_existing(out)
    return out


def delete_preferences() -> dict[str, Any]:
    out = default_preferences()
    store.set_setting(PREF_SETTING_KEY, out)
    _apply_preferences_to_existing(out)
    return out


def default_brief_from_trip(state: dict[str, Any]) -> dict[str, Any]:
    prefs = get_preferences()
    travelers = state.get("travelers") if isinstance(state.get("travelers"), dict) else {}
    budget = state.get("budget") if isinstance(state.get("budget"), dict) else {}
    locks = state.get("locks") if isinstance(state.get("locks"), dict) else {}
    now = clock.iso()
    return {
        "schemaVersion": SCHEMA_VERSION,
        "tripId": state.get("id", ""),
        "autonomyLevel": 1,
        "goal": prefs["goal"],
        "origin": str(state.get("origin") or ""),
        "dates": {"from": state.get("dateFrom"), "to": state.get("dateTo"), "flexible": "none"},
        "travelers": {"adults": int(travelers.get("adults") or 1), "children": int(travelers.get("children") or 0)},
        "budget": {
            "total": float(budget.get("total") or 0),
            "currency": str(budget.get("currency") or state.get("currency") or "USD").upper()[:3],
            "hardCap": False,
        },
        "pace": prefs["pace"],
        "walkingLimitKmPerDay": prefs["walkingLimitKmPerDay"],
        "interests": [],
        "mustSee": [],
        "avoid": [],
        "lockedItemIds": [str(x) for x in (locks.get("items") or [])],
        "lockedDays": [str(x) for x in (locks.get("days") or [])],
        "quietHours": default_quiet_hours(),
        "limits": dict(DEFAULT_LIMITS),
        "memoryIds": [],
        "createdAt": now,
        "updatedAt": now,
    }


def validate_brief(trip_id: str, payload: Any, base: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise _invalid("Brief must be an object")
    unknown = set(payload.keys()) - ALLOWED_KEYS
    if unknown:
        raise _invalid(f"Unknown brief field: {sorted(unknown)[0]}")
    if payload.get("schemaVersion") not in (None, SCHEMA_VERSION):
        raise _invalid("Unsupported schemaVersion", "schemaVersion")
    if payload.get("tripId") not in (None, trip_id):
        raise _invalid("tripId does not match the URL", "tripId")

    out = dict(base)
    if "autonomyLevel" in payload:
        value = payload["autonomyLevel"]
        if isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1):
            raise _invalid("autonomyLevel must be 0 or 1", "autonomyLevel")
        out["autonomyLevel"] = min(AUTONOMY_MAX, value)
    if "goal" in payload:
        value = payload["goal"]
        if value is None:
            value = ""
        if not isinstance(value, str) or len(value) > 2000:
            raise _invalid("goal must be text up to 2000 characters", "goal")
        out["goal"] = value.strip()
    if "origin" in payload:
        value = payload["origin"]
        if value is None:
            value = ""
        if not isinstance(value, str) or len(value) > 200:
            raise _invalid("origin must be text up to 200 characters", "origin")
        out["origin"] = value.strip()
    if "dates" in payload:
        dates = payload["dates"]
        if not isinstance(dates, dict):
            raise _invalid("dates must be an object", "dates")
        if set(dates.keys()) - {"from", "to", "flexible"}:
            raise _invalid("Unknown dates field", "dates")
        d_from = _validate_date(dates.get("from", out["dates"].get("from")), "dates.from")
        d_to = _validate_date(dates.get("to", out["dates"].get("to")), "dates.to")
        flexible = dates.get("flexible", out["dates"].get("flexible", "none"))
        if flexible not in ("none", "3d", "1w", "month"):
            raise _invalid("Invalid dates.flexible", "dates.flexible")
        if d_from and d_to and d_to < d_from:
            raise _invalid("dates.to must be on or after dates.from", "dates.to")
        out["dates"] = {"from": d_from, "to": d_to, "flexible": flexible}
    if "travelers" in payload:
        travellers = payload["travelers"]
        if not isinstance(travellers, dict):
            raise _invalid("travelers must be an object", "travelers")
        if set(travellers.keys()) - {"adults", "children"}:
            raise _invalid("Unknown travelers field", "travelers")
        adults = travellers.get("adults", out["travelers"].get("adults", 1))
        children = travellers.get("children", out["travelers"].get("children", 0))
        if isinstance(adults, bool) or not isinstance(adults, int) or not (1 <= adults <= 30):
            raise _invalid("travelers.adults must be 1–30", "travelers.adults")
        if isinstance(children, bool) or not isinstance(children, int) or not (0 <= children <= 20):
            raise _invalid("travelers.children must be 0–20", "travelers.children")
        out["travelers"] = {"adults": adults, "children": children}
    if "budget" in payload:
        budget = payload["budget"]
        if not isinstance(budget, dict):
            raise _invalid("budget must be an object", "budget")
        if set(budget.keys()) - {"total", "currency", "hardCap"}:
            raise _invalid("Unknown budget field", "budget")
        cur = budget.get("currency", out["budget"].get("currency", "USD"))
        if not isinstance(cur, str) or not CURRENCY_RE.match(cur.strip()):
            raise _invalid("budget.currency must be a 3-letter code", "budget.currency")
        total = budget.get("total", out["budget"].get("total", 0))
        if isinstance(total, bool) or not isinstance(total, (int, float)) or total < 0 or total > 10**12:
            raise _invalid("budget.total must be a positive number", "budget.total")
        hard_cap = budget.get("hardCap", out["budget"].get("hardCap", False))
        if not isinstance(hard_cap, bool):
            raise _invalid("budget.hardCap must be true or false", "budget.hardCap")
        out["budget"] = {"total": float(total), "currency": cur.strip().upper(), "hardCap": hard_cap}
    if "pace" in payload:
        if payload["pace"] not in ("relaxed", "balanced", "full"):
            raise _invalid("pace must be relaxed, balanced or full", "pace")
        out["pace"] = payload["pace"]
    if "walkingLimitKmPerDay" in payload:
        value = payload["walkingLimitKmPerDay"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not (0.5 <= value <= 50):
            raise _invalid("walkingLimitKmPerDay must be between 0.5 and 50", "walkingLimitKmPerDay")
        out["walkingLimitKmPerDay"] = float(value)
    for key in ("interests", "mustSee", "avoid", "lockedItemIds", "lockedDays", "memoryIds"):
        if key in payload:
            if key == "lockedDays":
                values = _str_list(payload[key], key)
                for item in values:
                    _validate_date(item, key)
                out[key] = values
            else:
                out[key] = _str_list(payload[key], key)
    if "quietHours" in payload:
        out["quietHours"] = _validate_quiet_hours(payload["quietHours"])
    if "limits" in payload:
        out["limits"] = _validate_limits(payload["limits"])
    out["schemaVersion"] = SCHEMA_VERSION
    out["tripId"] = trip_id
    out["updatedAt"] = clock.iso()
    return out


def _row_to_brief(row: dict[str, Any]) -> dict[str, Any]:
    base = json.loads(row["brief_json"] or "{}")
    out = {
        "schemaVersion": SCHEMA_VERSION,
        "tripId": row["trip_id"],
        "autonomyLevel": int(row["autonomy_level"] if row["autonomy_level"] is not None else 1),
        **base,
        "quietHours": json.loads(row["quiet_hours_json"] or "{}") or default_quiet_hours(),
        "limits": json.loads(row["limits_json"] or "{}") or dict(DEFAULT_LIMITS),
    }
    out["schemaVersion"] = SCHEMA_VERSION
    out["tripId"] = row["trip_id"]
    out.setdefault("createdAt", row["created_at"])
    out["updatedAt"] = row["updated_at"]
    return out


def _split_brief(brief: dict[str, Any]) -> tuple[str, int, str, str]:
    body_keys = (
        "goal", "origin", "dates", "travelers", "budget", "pace", "walkingLimitKmPerDay",
        "interests", "mustSee", "avoid", "lockedItemIds", "lockedDays", "memoryIds",
        "createdAt", "updatedAt",
    )
    body = {k: brief.get(k) for k in body_keys}
    return (
        json.dumps(body, ensure_ascii=False),
        int(brief.get("autonomyLevel", 1)),
        json.dumps(brief.get("quietHours") or default_quiet_hours(), ensure_ascii=False),
        json.dumps(brief.get("limits") or DEFAULT_LIMITS, ensure_ascii=False),
    )


def get_brief(trip_id: str) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    conn = store.connect()
    try:
        row = conn.execute("SELECT * FROM trip_agent_briefs WHERE trip_id=?", (trip_id,)).fetchone()
    finally:
        conn.close()
    if row:
        return _row_to_brief(dict(row))
    brief = default_brief_from_trip(state)
    body_json, autonomy, quiet_json, limits_json = _split_brief(brief)
    with store.tx() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO trip_agent_briefs(trip_id, autonomy_level, brief_json, quiet_hours_json, limits_json, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (trip_id, autonomy, body_json, quiet_json, limits_json, brief["createdAt"], brief["updatedAt"]),
        )
        row = conn.execute("SELECT * FROM trip_agent_briefs WHERE trip_id=?", (trip_id,)).fetchone()
    return _row_to_brief(dict(row))


def put_brief(trip_id: str, payload: Any) -> dict[str, Any]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    existing = get_brief(trip_id)
    if isinstance(payload, dict) and payload.get("expectedUpdatedAt"):
        if str(payload["expectedUpdatedAt"]) != existing.get("updatedAt"):
            raise TripWiseError("Brief changed since you loaded it", code="conflict", status_code=409)
    brief = validate_brief(trip_id, payload, existing)
    body_json, autonomy, quiet_json, limits_json = _split_brief(brief)
    with store.tx() as conn:
        conn.execute(
            "UPDATE trip_agent_briefs SET autonomy_level=?, brief_json=?, quiet_hours_json=?, limits_json=?, updated_at=? WHERE trip_id=?",
            (autonomy, body_json, quiet_json, limits_json, brief["updatedAt"], trip_id),
        )
    return get_brief(trip_id)


def delete_brief(trip_id: str) -> None:
    with store.tx() as conn:
        conn.execute("DELETE FROM trip_agent_briefs WHERE trip_id=?", (trip_id,))
