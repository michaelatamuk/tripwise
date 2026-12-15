"""Deterministic verifier for agent proposals (TW 4.0 M1.6 start).

Wraps existing patch_engine preview/validation + checker without mutating the trip.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from services import checker, clock, patch_engine, store
from services.errors import TripWiseError
from services.agent import evidence as evidence_service

POLICY_VERSION = "2026-12"


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_preview_hash(*, proposal_kind: str, base_revision_seq: int,
                         patch: dict[str, Any], evidence_ids: list[str],
                         impacts: dict[str, Any], policy_version: str = POLICY_VERSION) -> str:
    payload = {
        "proposalKind": proposal_kind,
        "baseRevisionSeq": int(base_revision_seq),
        "patch": patch,
        "evidenceIds": sorted(evidence_ids),
        "impacts": impacts,
        "policyVersion": policy_version,
    }
    return "sha256:" + hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def _walking_total(state: dict[str, Any]) -> float:
    total = 0.0
    for day in ((state.get("itinerary") or {}).get("days") or []):
        try:
            total += float(checker.walking_km_day(state, day))
        except Exception:
            pass
    return round(total, 2)


def _minutes_total(state: dict[str, Any]) -> int:
    total = 0
    for day in ((state.get("itinerary") or {}).get("days") or []):
        for item in (day.get("items") or []):
            try:
                if item.get("durationMin") is not None:
                    total += int(item.get("durationMin") or 0)
                elif item.get("time") and item.get("endTime"):
                    total += max(0, checker._minutes(item["endTime"]) - checker._minutes(item["time"]))
            except Exception:
                pass
    return total


def _days_changed(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    b_days = {d.get("date"): d for d in ((before.get("itinerary") or {}).get("days") or [])}
    a_days = {d.get("date"): d for d in ((after.get("itinerary") or {}).get("days") or [])}
    keys = sorted(set(b_days) | set(a_days))
    return [k for k in keys if canonical_json(b_days.get(k)) != canonical_json(a_days.get(k)) and k]


def verify_patch(trip_id: str, patch: dict[str, Any], *,
                 base_revision_seq: int | None = None,
                 evidence_ids: list[str] | None = None) -> dict[str, Any]:
    """Validate a candidate patch against the current trip, locks and evidence.

    Returns deterministic patch/diff/impacts. Raises TripWiseError on any failure.
    Never mutates stored trip state.
    """
    store.init_db()
    state = store.get_trip_state(trip_id)
    current_seq = int(state.get("revisionSeq") or 0)
    if base_revision_seq is not None and int(base_revision_seq) != current_seq:
        raise TripWiseError("The trip changed since this proposal was prepared", code="stale_proposal",
                            status_code=409, details={"currentRevisionSeq": current_seq,
                                                       "expectedRevisionSeq": int(base_revision_seq)})
    if not isinstance(patch, dict) or not isinstance(patch.get("ops"), list) or not patch.get("ops"):
        raise TripWiseError("Patch must include at least one op", code="invalid_patch", status_code=422)
    ev_list = evidence_service.get_evidence_many(trip_id, evidence_ids or [])
    before = dict(state)
    before.pop("revisionSeq", None)

    try:
        preview = patch_engine.preview_patch(trip_id, patch)
    except TripWiseError:
        raise
    except Exception as exc:
        raise TripWiseError(f"Patch verification failed: {exc}", code="invalid_patch", status_code=422) from exc

    after = preview["trip"]
    money_delta = round(float(preview["diff"].get("moneyDelta") or 0), 2)
    walking_before = _walking_total(before)
    walking_after = _walking_total(after)
    minutes_before = _minutes_total(before)
    minutes_after = _minutes_total(after)
    impacts = {
        "moneyDelta": money_delta,
        "timeDeltaMin": int(minutes_after - minutes_before),
        "walkingDeltaKm": round(walking_after - walking_before, 2),
        "lockedItemsTouched": [],
        "daysChanged": _days_changed(before, after),
        "requiresApproval": True,
    }
    patch_norm = preview.get("patch") or patch
    patch_norm = dict(patch_norm)
    patch_norm.setdefault("source", "agent")
    patch_norm["source"] = "agent"
    # Keep canonical patch deterministic for hashing.
    patch_for_hash = {
        "label": patch_norm.get("label", ""),
        "summary": patch_norm.get("summary", ""),
        "ops": patch_norm.get("ops", []),
    }
    conf, warnings = _confidence_for(ev_list, patch_norm)
    return {
        "tripId": trip_id,
        "baseRevisionSeq": current_seq,
        "patch": patch_norm,
        "patchForHash": patch_for_hash,
        "preview": preview["diff"],
        "afterTrip": after,
        "impacts": impacts,
        "evidence": ev_list,
        "confidence": conf,
        "warnings": warnings,
        "policyVersion": POLICY_VERSION,
    }


def _confidence_for(ev_list: list[dict[str, Any]], patch: dict[str, Any]) -> tuple[str, list[str]]:
    warnings = list(patch.get("warnings") or [])
    if not ev_list:
        return ("low", warnings)
    if all(e.get("sourceType") == "unknown" for e in ev_list):
        return ("low", warnings)
    stale = [e for e in ev_list if not evidence_service.is_fresh(e)]
    if stale:
        warnings.append("Some evidence is past its freshness window.")
        return ("low", warnings)
    if not warnings and all(e.get("sourceType") in ("live", "official") for e in ev_list):
        return ("high", warnings)
    if any(e.get("sourceType") == "live" for e in ev_list):
        return ("medium", warnings)
    return ("medium", warnings)
