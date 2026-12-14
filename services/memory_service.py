"""Travel Memory — inspectable, editable, opt-in local profile (Phase F3)."""
from __future__ import annotations

from typing import Any

from services import store
from services.errors import NotFoundError, TripWiseError

SEED_MEMORIES = [
    {"key": "avoid_rental_car", "value": "Prefer trains, taxis and walkable neighbourhoods over rental cars", "confidence": 0.9},
    {"key": "no_activities_before_0930", "value": "No activities before 09:30", "confidence": 0.85},
    {"key": "walkable_neighborhoods", "value": "Prefer walkable central neighbourhoods", "confidence": 0.8},
    {"key": "vegetarian_friendly_dining", "value": "Prefer vegetarian-friendly restaurants", "confidence": 0.9},
]


def seed_memories() -> list[dict[str, Any]]:
    store.init_db()
    if not store.list_memories():
        for m in SEED_MEMORIES:
            store.upsert_memory({"key": m["key"], "value": m["value"], "confidence": m["confidence"], "enabled": True})
    return store.list_memories()


def list_memories() -> list[dict[str, Any]]:
    store.init_db()
    return store.list_memories()


def create_memory(data: dict[str, Any]) -> dict[str, Any]:
    if not data.get("key") or not data.get("value"):
        raise TripWiseError("Memory requires key and value (opt-in only)", code="invalid_schema", status_code=422)
    return store.upsert_memory(data)


def update_memory(memory_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    memories = store.list_memories()
    cur = next((m for m in memories if m["id"] == memory_id or m["key"] == memory_id), None)
    if not cur:
        raise NotFoundError("Memory not found")
    data = {
        "key": cur["key"],
        "value": fields.get("value", cur["value"]),
        "source_trip_id": fields.get("sourceTripId", cur.get("sourceTripId")),
        "confidence": fields.get("confidence", cur["confidence"]),
        "user_edited": True if "value" in fields or "userEdited" in fields else cur["userEdited"],
        "enabled": fields.get("enabled", cur["enabled"]),
    }
    return store.upsert_memory(data, memory_id=cur["id"])


def delete_memory(memory_id: str) -> None:
    store.delete_memory(memory_id)


def apply_to_defaults(defaults: dict[str, Any] | None = None) -> dict[str, Any]:
    """Apply enabled memories to wizard defaults; disabled/deleted memories are ignored."""
    out = dict(defaults or {})
    enabled = [m for m in store.list_memories() if m.get("enabled")]
    keys = {m["key"]: m["value"] for m in enabled}
    if "avoid_rental_car" in keys:
        out["skipCarRental"] = True
        out.setdefault("preferTransport", "trains/taxis")
    if "no_activities_before_0930" in keys:
        out["earliestActivityTime"] = "09:30"
    if "walkable_neighborhoods" in keys:
        out["neighborhoodPreference"] = "walkable central"
    if "vegetarian_friendly_dining" in keys:
        dietary = list(out.get("dietary") or [])
        if "vegetarian" not in dietary:
            dietary.append("vegetarian")
        out["dietary"] = dietary
    out["memoryKeysApplied"] = [m["key"] for m in enabled]
    return out
