"""Trip Patch Engine — the single path for all validated, lock-aware, undoable plan edits."""
from __future__ import annotations

import re

import copy
import uuid
from datetime import date
from typing import Any, Optional

from models.schemas import ActivityItem, Day, Patch
from services import checker, clock, store
from services.errors import LockedConflictError, NotFoundError, PatchError, TripWiseError

ALLOWED_ITEM_FIELDS = {
    "time", "endTime", "durationMin", "activity", "location", "lat", "lng", "cost",
    "kind", "tags", "notes", "placeKey", "walkingKm", "locked", "booked", "doneAt", "source",
}
ALLOWED_DAY_FIELDS = {"date", "title", "startTime"}
ALLOWED_BUDGET_FIELDS = {"total", "currency", "city_tax", "onsite", "notes"}


def _locked(affected: str, message: str, details: Optional[dict[str, Any]] = None) -> None:
    raise LockedConflictError(message, details={"affected": affected, **(details or {})})


def _trip_nights(state: dict[str, Any]) -> int:
    try:
        d1 = date.fromisoformat(state["dateFrom"])
        d2 = date.fromisoformat(state["dateTo"])
        return (d2 - d1).days
    except Exception:
        return 0


def _trip_days(state: dict[str, Any]) -> int:
    return len((state.get("itinerary") or {}).get("days") or [])


def _days(state: dict[str, Any]) -> list[dict[str, Any]]:
    return state.setdefault("itinerary", {}).setdefault("days", [])


def _find_item(state: dict[str, Any], item_id: str, day_index: Optional[int] = None):
    days = _days(state)
    rng = [day_index] if day_index is not None else range(len(days))
    for di in rng:
        if di is None or di < 0 or di >= len(days):
            continue
        for idx, item in enumerate(days[di].get("items") or []):
            if item.get("id") == item_id:
                return di, idx, item
    return None


def _check_item_lock(state: dict[str, Any], di: int, item: dict[str, Any]) -> None:
    locks = state.get("locks") or {}
    if item.get("locked") or item.get("id") in (locks.get("items") or []):
        _locked("item", f"Item {item.get('activity', item.get('id'))} is locked", {"itemId": item.get("id")})
    if di in (locks.get("days") or []):
        _locked("day", f"Day {di + 1} is locked", {"dayIndex": di})


def _check_day_lock(state: dict[str, Any], di: int) -> None:
    if di in ((state.get("locks") or {}).get("days") or []):
        _locked("day", f"Day {di + 1} is locked", {"dayIndex": di})


def _validate_coords(lat: Any, lng: Any) -> None:
    if lat is not None and not (-90 <= float(lat) <= 90):
        raise PatchError("lat out of range", details={"field": "lat"})
    if lng is not None and not (-180 <= float(lng) <= 180):
        raise PatchError("lng out of range", details={"field": "lng"})


_SAMPLE_BARCELONA_HOTELS = ("casa fuster", "hotel arts barcelona")


def _destination_is_barcelona(state: dict[str, Any]) -> bool:
    blob = f"{state.get('destination', '')} {state.get('title', '')}".lower()
    return "barcelona" in blob or "costa brava" in blob


def _validate_hotel_destination(state: dict[str, Any], data: dict[str, Any]) -> None:
    """Reject hotel swaps that leak the bundled Barcelona sample hotel into another destination."""
    if _destination_is_barcelona(state):
        return
    name = str(data.get("name") or "").lower()
    if any(hint in name for hint in _SAMPLE_BARCELONA_HOTELS):
        raise PatchError(
            "Hotel option belongs to Barcelona, not this trip's destination",
            details={"destination": state.get("destination", ""), "hotel": data.get("name")},
        )
    try:
        lat = data.get("lat")
        lng = data.get("lng")
        if lat is not None and lng is not None and 41.2 <= float(lat) <= 41.5 and 2.0 <= float(lng) <= 2.3:
            raise PatchError(
                "Hotel location belongs to Barcelona, not this trip's destination",
                details={"destination": state.get("destination", "")},
            )
    except (TypeError, ValueError):
        pass


def _validate_time(value: Any, field: str = "time") -> str:
    try:
        clock.parse_hhmm(value)
    except Exception as exc:
        raise PatchError(f"Invalid {field}: {value!r}") from exc
    h, m = str(value).split(":")
    return f"{int(h):02d}:{int(m):02d}"


def _apply_op(state: dict[str, Any], op: dict[str, Any]) -> bool:
    name = op.get("op")
    fields = dict(op.get("fields") or {})
    value = op.get("value")
    di = op.get("dayIndex")
    locks = state.setdefault("locks", {"flights": True, "hotel": False, "car": False, "items": [], "days": []})
    sel = state.setdefault("selections", {})
    changed = False

    if name in ("swap_hotel", "update_hotel"):
        if locks.get("hotel"):
            _locked("hotel", "Hotel is locked and cannot be changed")
        data = dict(value or {}) if isinstance(value, dict) and value else fields
        if not data:
            raise PatchError("swap_hotel/update_hotel requires fields")
        _validate_hotel_destination(state, data)
        hotel = sel.setdefault("hotel", {})
        old = copy.deepcopy(hotel)
        hotel.update(data)
        if "pricePerNight" in data and float(data["pricePerNight"]) < 0:
            raise PatchError("pricePerNight must be >= 0")
        nights = int(hotel.get("nights") or _trip_nights(state) or 0)
        if nights < 0 or nights > 60:
            raise PatchError("Hotel nights must be between 0 and 60")
        hotel["nights"] = nights
        if "total" not in data:
            if "pricePerNight" in data or "nights" in data:
                hotel["total"] = round(float(hotel.get("pricePerNight") or 0) * nights, 2)
        if float(hotel.get("total") or 0) < 0:
            raise PatchError("Hotel total must be >= 0")
        trip_nights = _trip_nights(state)
        if nights != trip_nights:
            hotel["_warning"] = f"Hotel covers {nights} of {trip_nights} trip night(s)"
        else:
            hotel.pop("_warning", None)
        return old != hotel

    if name in ("swap_flight", "update_flight"):
        if locks.get("flights"):
            _locked("flights", "Flights are locked and cannot be changed")
        data = dict(value or {}) if isinstance(value, dict) and value else fields
        if not data:
            raise PatchError("swap_flight/update_flight requires fields")
        flight = sel.setdefault("flight", {})
        old = copy.deepcopy(flight)
        flight.update(data)
        if "price" in data and float(data["price"]) < 0:
            raise PatchError("Flight price must be >= 0")
        return old != flight

    if name in ("swap_car", "update_car"):
        if locks.get("car"):
            _locked("car", "Car rental is locked and cannot be changed")
        data = dict(value or {}) if isinstance(value, dict) and value else fields
        if not data:
            raise PatchError("swap_car/update_car requires fields")
        car = sel.setdefault("car", {})
        old = copy.deepcopy(car)
        car.update(data)
        if "pricePerDay" in data and float(data["pricePerDay"]) < 0:
            raise PatchError("pricePerDay must be >= 0")
        if "days" in data:
            d = int(data["days"])
            if d < 1 or d > _trip_days(state):
                raise PatchError("Car rental days out of range")
            car["days"] = d
        if "total" not in data and ("pricePerDay" in data or "days" in data):
            car["total"] = round(float(car.get("pricePerDay") or 0) * int(car.get("days") or 0), 2)
        return old != car

    if name == "add_item":
        if not isinstance(value, dict):
            raise PatchError("add_item requires value object")
        if di is None or not isinstance(di, int) or not (0 <= di < len(_days(state))):
            raise PatchError("add_item requires valid dayIndex")
        _check_day_lock(state, di)
        try:
            item = ActivityItem.model_validate(value).model_dump(mode="json")
        except Exception as exc:
            raise PatchError(f"Invalid item: {exc}") from exc
        if _find_item(state, item["id"]):
            raise PatchError(f"Duplicate item id {item['id']}")
        _days(state)[di].setdefault("items", []).append(item)
        return True

    if name == "update_item":
        item_id = op.get("itemId")
        found = _find_item(state, item_id, di if isinstance(di, int) else None)
        if not found:
            raise PatchError(f"Item {item_id} not found")
        fdi, idx, item = found
        _check_item_lock(state, fdi, item)
        if not fields:
            raise PatchError("update_item requires fields")
        bad = set(fields) - ALLOWED_ITEM_FIELDS
        if bad:
            raise PatchError(f"Fields not allowed on item: {sorted(bad)}")
        candidate = copy.deepcopy(item)
        candidate.update(fields)
        if "time" in fields:
            candidate["time"] = _validate_time(fields["time"], "time")
        if fields.get("endTime") is not None:
            candidate["endTime"] = _validate_time(fields["endTime"], "endTime")
        if "cost" in fields and float(fields["cost"]) < 0:
            raise PatchError("Item cost must be >= 0")
        _validate_coords(candidate.get("lat"), candidate.get("lng"))
        if candidate.get("time") and candidate.get("endTime"):
            if clock.parse_hhmm(candidate["endTime"]) < clock.parse_hhmm(candidate["time"]):
                raise PatchError("endTime must be after time")
        if "durationMin" in fields and candidate["durationMin"] is not None:
            if int(candidate["durationMin"]) < 0:
                raise PatchError("durationMin must be >= 0")
        # keep durationMin in sync when both times supplied and duration absent
        if ("time" in fields or "endTime" in fields) and "durationMin" not in fields:
            if candidate.get("time") and candidate.get("endTime"):
                candidate["durationMin"] = (clock.parse_hhmm(candidate["endTime"])
                                            - clock.parse_hhmm(candidate["time"]))
        changed = candidate != item
        _days(state)[fdi]["items"][idx] = candidate
        return changed

    if name == "remove_item":
        found = _find_item(state, op.get("itemId"), di if isinstance(di, int) else None)
        if not found:
            raise PatchError(f"Item {op.get('itemId')} not found")
        fdi, idx, item = found
        _check_item_lock(state, fdi, item)
        _days(state)[fdi]["items"].pop(idx)
        return True

    if name == "move_item":
        found = _find_item(state, op.get("itemId"))
        if not found:
            raise PatchError(f"Item {op.get('itemId')} not found")
        fdi, idx, item = found
        _check_item_lock(state, fdi, item)
        target = op.get("toDayIndex")
        if target is None:
            target = di
        if not isinstance(target, int) or not (0 <= target < len(_days(state))):
            raise PatchError("move_item requires valid toDayIndex")
        _check_day_lock(state, target)
        item = copy.deepcopy(item)
        if fields:
            bad = set(fields) - ALLOWED_ITEM_FIELDS
            if bad:
                raise PatchError(f"Fields not allowed on item: {sorted(bad)}")
            item.update(fields)
            if "time" in fields:
                item["time"] = _validate_time(fields["time"])
            if fields.get("endTime") is not None:
                item["endTime"] = _validate_time(fields["endTime"], "endTime")
        _days(state)[fdi]["items"].pop(idx)
        _days(state)[target].setdefault("items", []).append(item)
        return fdi != target or bool(fields)

    if name == "reorder_items":
        if isinstance(di, int) and di in (locks.get("days") or []):
            _locked("day", f"Day {di + 1} is locked and cannot be reordered")
        if not isinstance(di, int) or not (0 <= di < len(_days(state))):
            raise PatchError("reorder_items requires valid dayIndex")
        day = _days(state)[di]
        items = day.get("items") or []
        order = value if isinstance(value, list) else None
        if not order:
            raise PatchError("reorder_items requires a list of item ids in value")
        cur_ids = [it.get("id") for it in items]
        if len(order) != len(cur_ids) or sorted(str(x) for x in order) != sorted(str(x) for x in cur_ids):
            raise PatchError("reorder_items must list every item id exactly once")
        by_id = {it.get("id"): it for it in items}
        new_items = [by_id[i] for i in order]
        for old, new in zip(items, new_items):
            if (old.get("locked") or old.get("booked")) and old.get("id") != new.get("id"):
                raise PatchError("Locked or booked items cannot be reordered")
        changed = [it.get("id") for it in items] != list(order)
        day["items"] = new_items
        return changed

    if name == "remove_attraction":
        atts = sel.get("attractions") or []
        if not isinstance(atts, list) or not atts:
            raise PatchError("No selected attractions to remove")
        payload = value if isinstance(value, dict) else {}
        aid = op.get("itemId") or payload.get("id") or ""
        nm = payload.get("name") or fields.get("name") or ""
        idx = None
        for i, a in enumerate(atts):
            if not isinstance(a, dict):
                continue
            if (aid and str(a.get("id") or "") == str(aid)) or (nm and a.get("name") == nm):
                idx = i
                break
        if idx is None:
            raise PatchError("Attraction not found in selections")
        atts.pop(idx)
        return True

    if name == "apply_plan":
        data = value if isinstance(value, dict) and value else fields
        if not isinstance(data, dict) or not data:
            raise PatchError("apply_plan requires fields")
        old_sel = copy.deepcopy(sel)
        old_dest = state.get("destination")
        old_itin = copy.deepcopy(state.get("itinerary") or {})
        new_dest = data.get("destination")
        if new_dest is not None and str(new_dest).strip():
            state["destination"] = str(new_dest).strip()[:160]
        for kind, lock_key in (("flight", "flights"), ("hotel", "hotel"), ("car", "car")):
            item = data.get(kind)
            if item is None:
                continue
            if locks.get(lock_key) and sel.get(kind):
                continue
            if not isinstance(item, dict):
                raise PatchError(f"apply_plan {kind} must be an object")
            sel[kind] = copy.deepcopy(item)
        if isinstance(data.get("attractions"), list):
            sel["attractions"] = copy.deepcopy(data["attractions"])
        itin_in = data.get("itinerary")
        if isinstance(itin_in, dict) and isinstance(itin_in.get("days"), list) and itin_in.get("days"):
            if (locks.get("days") or locks.get("items")) and old_itin.get("days"):
                raise PatchError("Trip has locked days/items; end-to-end draft would overwrite them")
            days = []
            seen_ids = set()
            for raw_day in itin_in["days"]:
                if not isinstance(raw_day, dict):
                    raise PatchError("apply_plan itinerary day must be an object")
                day_payload = dict(raw_day)
                items = []
                for idx, it in enumerate(day_payload.get("items") or []):
                    if not isinstance(it, dict):
                        raise PatchError("apply_plan itinerary item must be an object")
                    item = dict(it)
                    item_id = str(item.get("id") or f"d{day_payload.get('day', len(days) + 1)}-item{idx + 1}")
                    if item_id in seen_ids:
                        item_id = f"{item_id}-{len(days) + 1}-{idx + 1}"
                    seen_ids.add(item_id)
                    item["id"] = item_id
                    items.append(ActivityItem.model_validate(item).model_dump(mode="json"))
                try:
                    validated = Day.model_validate({**day_payload, "items": items}).model_dump(mode="json")
                except Exception as exc:
                    raise PatchError(f"Invalid apply_plan day: {exc}") from exc
                days.append(validated)
            new_itin = {k: copy.deepcopy(v) for k, v in itin_in.items() if k != "days"}
            new_itin["days"] = days
            state["itinerary"] = new_itin
        skipped = data.get("skipped")
        if isinstance(skipped, dict) and isinstance(state.get("selections"), dict):
            sel["skipped"] = {k: bool(v) for k, v in skipped.items() if k in ("flights", "hotels", "car", "attractions")}
        return (old_sel != sel or old_dest != state.get("destination") or old_itin != (state.get("itinerary") or {}))

    if name == "translate_content":
        updates = fields.get("updates") if isinstance(fields, dict) else None
        if updates is None and isinstance(value, dict):
            updates = value.get("updates")
        if not isinstance(updates, dict) or not updates:
            raise PatchError("translate_content requires fields.updates")
        changed = False
        day_re = re.compile(r"^itinerary\.days\.(\d+)\.(title)$")
        item_re = re.compile(r"^itinerary\.days\.(\d+)\.items\.(\d+)\.(activity|location|notes)$")
        attr_re = re.compile(r"^selections\.attractions\.(\d+)\.(description|tips)$")
        for path, text_value in updates.items():
            if not isinstance(path, str) or not isinstance(text_value, str):
                continue
            text_value = text_value.strip()[:2000]
            if not text_value:
                continue
            if path in ("itinerary.title", "itinerary.summary"):
                itin = state.setdefault("itinerary", {})
                if not isinstance(itin, dict):
                    continue
                if itin.get(path.split(".", 1)[1]) != text_value:
                    itin[path.split(".", 1)[1]] = text_value
                    changed = True
            elif day_re.match(path):
                m = day_re.match(path)
                di = int(m.group(1))
                days = _days(state)
                if 0 <= di < len(days) and isinstance(days[di].get("title"), str) and days[di]["title"] != text_value:
                    days[di]["title"] = text_value
                    changed = True
            elif item_re.match(path):
                m = item_re.match(path)
                di, ii, key = int(m.group(1)), int(m.group(2)), m.group(3)
                days = _days(state)
                if 0 <= di < len(days):
                    items = days[di].get("items") or []
                    if 0 <= ii < len(items) and isinstance(items[ii].get(key), str) and items[ii][key] != text_value:
                        items[ii][key] = text_value
                        changed = True
            elif attr_re.match(path):
                m = attr_re.match(path)
                ai, key = int(m.group(1)), m.group(2)
                atts = sel.get("attractions") or []
                if 0 <= ai < len(atts) and isinstance(atts[ai], dict) and isinstance(atts[ai].get(key), str) and atts[ai][key] != text_value:
                    atts[ai][key] = text_value
                    changed = True
            elif path in ("selections.hotel.description", "selections.flight.pros"):
                parts = path.split(".")
                obj = sel.get(parts[1])
                if isinstance(obj, dict) and isinstance(obj.get(parts[2]), str) and obj[parts[2]] != text_value:
                    obj[parts[2]] = text_value
                    changed = True
        if not changed:
            raise PatchError("No-op translation patch (nothing changed)", code="noop")
        return changed

    if name == "record_group_choice":
        data = value if isinstance(value, dict) and value else fields
        if not isinstance(data, dict) or not data:
            raise PatchError("record_group_choice requires fields")
        ref = str(data.get("optionRef") or "").strip()[:120]
        choice = str(data.get("choice") or "").strip()[:120]
        if not ref or not choice:
            raise PatchError("record_group_choice requires optionRef and choice")
        groups = state.setdefault("groupChoices", {})
        if not isinstance(groups, dict):
            groups = {}
            state["groupChoices"] = groups
        entry: dict[str, Any] = {"optionRef": ref, "choice": choice}
        if isinstance(data.get("votes"), int):
            entry["votes"] = data["votes"]
        if isinstance(data.get("totalVotes"), int):
            entry["totalVotes"] = data["totalVotes"]
        changed = groups.get(ref) != entry
        groups[ref] = entry
        return changed

    if name == "add_day":
        if not isinstance(value, dict):
            raise PatchError("add_day requires value object")
        try:
            day = Day.model_validate(value).model_dump(mode="json")
        except Exception as exc:
            raise PatchError(f"Invalid day: {exc}") from exc
        days = _days(state)
        if any(d.get("date") == day["date"] for d in days):
            raise PatchError("Duplicate day date")
        if days and day["date"] <= days[-1].get("date", ""):
            raise PatchError("New day date must be after last day")
        days.append(day)
        return True

    if name == "update_day":
        if not isinstance(di, int) or not (0 <= di < len(_days(state))):
            raise PatchError("update_day requires valid dayIndex")
        _check_day_lock(state, di)
        if not fields:
            raise PatchError("update_day requires fields")
        bad = set(fields) - ALLOWED_DAY_FIELDS
        if bad:
            raise PatchError(f"Fields not allowed on day: {sorted(bad)}")
        day = _days(state)[di]
        candidate = copy.deepcopy(day)
        candidate.update(fields)
        if "date" in fields:
            try:
                date.fromisoformat(str(fields["date"]))
            except Exception as exc:
                raise PatchError("Invalid day date") from exc
            if any(i != di and d.get("date") == fields["date"] for i, d in enumerate(_days(state))):
                raise PatchError("Duplicate day date")
        if "startTime" in fields:
            candidate["startTime"] = _validate_time(fields["startTime"], "startTime")
        changed = candidate != day
        _days(state)[di] = candidate
        return changed

    if name == "update_dates":
        if not fields:
            raise PatchError("update_dates requires fields")
        df = fields.get("dateFrom", state.get("dateFrom"))
        dt = fields.get("dateTo", state.get("dateTo"))
        try:
            d1, d2 = date.fromisoformat(str(df)), date.fromisoformat(str(dt))
        except Exception as exc:
            raise PatchError("Invalid dates") from exc
        if d2 < d1:
            raise PatchError("dateTo must be >= dateFrom")
        changed = df != state.get("dateFrom") or dt != state.get("dateTo")
        state["dateFrom"], state["dateTo"] = str(df), str(dt)
        return changed

    if name == "update_budget":
        if not fields:
            raise PatchError("update_budget requires fields")
        bad = set(fields) - ALLOWED_BUDGET_FIELDS
        if bad:
            raise PatchError(f"Fields not allowed on budget: {sorted(bad)}")
        budget = state.setdefault("budget", {})
        candidate = copy.deepcopy(budget)
        candidate.update(fields)
        if float(candidate.get("total") or 0) <= 0:
            raise PatchError("Budget total must be > 0")
        if float(candidate.get("city_tax") or 0) < 0 or float(candidate.get("onsite") or 0) < 0:
            raise PatchError("Budget components must be >= 0")
        changed = candidate != budget
        state["budget"] = candidate
        return changed

    raise PatchError(f"Unsupported patch op: {name}")


def _summary_snapshot(state: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
    sel = state.get("selections") or {}
    return {
        "hotel": (sel.get("hotel") or {}).get("name"),
        "flight": (sel.get("flight") or {}).get("flightNo"),
        "car": (sel.get("car") or {}).get("model"),
        "days": len(_days(state)),
        "dateFrom": state.get("dateFrom"),
        "dateTo": state.get("dateTo"),
        "budget": summary,
    }


def apply_patch(trip_id: str, patch: dict[str, Any] | Patch, *,
                base_revision_seq: Optional[int] = None,
                legacy_snapshot: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    store.init_db()
    if isinstance(patch, Patch):
        patch_data = patch.model_dump(mode="json")
    elif isinstance(patch, dict):
        try:
            patch_data = Patch.model_validate(patch).model_dump(mode="json")
        except Exception as exc:
            raise PatchError(f"Invalid patch schema: {exc}") from exc
    else:
        raise PatchError("Patch must be an object")
    if not patch_data.get("ops"):
        raise PatchError("Patch has no ops")
    if len(patch_data["ops"]) > 20:
        raise PatchError("Patch exceeds 20 ops limit")

    state = store.get_trip_state(trip_id)
    state.pop("revisionSeq", None)
    before = copy.deepcopy(state)
    before_summary = checker.compute_budget_summary(before)
    state["id"] = trip_id
    changed = False
    for op in patch_data["ops"]:
        try:
            if _apply_op(state, op):
                changed = True
        except TripWiseError:
            raise
        except Exception as exc:
            raise PatchError(f"Op {op.get('op')} failed: {exc}") from exc
    if not changed:
        raise PatchError("No-op patch (nothing changed)", code="noop")

    after_summary = checker.compute_budget_summary(state)
    diff = {
        "before": _summary_snapshot(before, before_summary),
        "after": _summary_snapshot(state, after_summary),
        "moneyDelta": round(after_summary["allIn"] - before_summary["allIn"], 2),
        "opsCount": len(patch_data["ops"]),
        "changes": patch_data.get("changes") or [],
    }
    warnings = list(patch_data.get("warnings") or [])
    if (state.get("selections", {}).get("hotel") or {}).get("_warning"):
        warnings.append(state["selections"]["hotel"]["_warning"])

    if isinstance(legacy_snapshot, dict) and legacy_snapshot:
        state["legacySnapshot"] = legacy_snapshot
    label = patch_data.get("label") or "Plan updated"
    source = patch_data.get("source") or "manual"
    result = store.save_trip(
        trip_id, state, label=label, source=source,
        base_revision_seq=base_revision_seq, diff=diff,
    )
    return {
        "status": "applied",
        "revisionId": result["revision"]["id"],
        "revisionSeq": result["revision"]["seq"],
        "trip": result["trip"],
        "diff": diff,
        "warnings": warnings,
        "findingsChanged": [],
        "message": patch_data.get("summary") or label,
    }


def preview_patch(trip_id: str, patch: dict[str, Any] | Patch) -> dict[str, Any]:
    """Validate/apply in memory (no revision) and return hypothetical trip + diff."""
    store.init_db()
    patch_data = patch.model_dump(mode="json") if isinstance(patch, Patch) else Patch.model_validate(patch).model_dump(mode="json")
    state = store.get_trip_state(trip_id)
    state.pop("revisionSeq", None)
    before = copy.deepcopy(state)
    before_summary = checker.compute_budget_summary(before)
    changed = False
    for op in patch_data["ops"]:
        changed = _apply_op(state, op) or changed
    if not changed:
        raise PatchError("No-op patch (nothing changed)", code="noop")
    after_summary = checker.compute_budget_summary(state)
    diff = {
        "before": _summary_snapshot(before, before_summary),
        "after": _summary_snapshot(state, after_summary),
        "moneyDelta": round(after_summary["allIn"] - before_summary["allIn"], 2),
        "changes": patch_data.get("changes") or [],
    }
    return {"status": "preview", "trip": state, "diff": diff, "patch": patch_data}
