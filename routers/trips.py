"""Trip Library, revisions, patching, backup and settings APIs (Phase A foundation)."""
from __future__ import annotations

import json
import os
import secrets
from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Body, Request, Response

from models.schemas import TripState
from services import auth_service, clock, evidence, patch_engine, sample_v2, store
from services.errors import NotFoundError, TripWiseError

SESSION_COOKIE = "tw_session"
CSRF_COOKIE = "tw_csrf"

router = APIRouter(prefix="/api")

SECRET_SETTING_KEYS = {"openjiuwen_api_key", "anthropic_api_key", "deepseek_api_key", "smtp_password", "notify_webhook_token", "vapid_private_key"}


def _account_actor(request: Request | None):
    """Return the signed-in actor in account mode, or None for local-first mode."""
    from services.agent import access as agent_access
    if agent_access.accounts_present():
        return agent_access.require_authenticated_actor(request)
    return None


def _assign_trip_owner(trip_id: str, actor) -> None:
    if not actor or not actor.get("userId") or not trip_id:
        return
    with store.tx() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?)",
            (trip_id, actor["userId"], "owner", clock.iso()),
        )


def _require_body_trip_access(trip_id: Any, request: Request | None, *, write: bool = False, owner: bool = False):
    from services.agent import access as agent_access
    if agent_access.accounts_present():
        return agent_access.require_trip_access(str(trip_id), request, write=write, owner=owner)
    return None


@router.get("/trips")
def list_trips(status: Optional[str] = None, request: Request = None):
    store.init_db()
    trips = store.list_trips(status)
    actor = _account_actor(request)
    if actor:
        conn = store.connect()
        try:
            mine = {r["trip_id"] for r in conn.execute(
                "SELECT trip_id FROM trip_members WHERE user_id=?", (actor["userId"],)
            ).fetchall()}
            claimed = {r["trip_id"] for r in conn.execute(
                "SELECT DISTINCT trip_id FROM trip_members"
            ).fetchall()}
        finally:
            conn.close()
        # Show own trips plus unowned legacy/sample trips that can still be claimed.
        trips = [t for t in trips if t["id"] in mine or t["id"] not in claimed]
    return {"trips": trips}


def _draft_state(body: dict[str, Any]) -> dict[str, Any]:
    now = clock.iso()
    start = clock.next_saturday_trip_start()
    end = start + timedelta(days=2)
    adults = int((body.get("travelers") or {}).get("adults", 1)) if isinstance(body.get("travelers"), dict) else 1
    total = float(body.get("budget", 2000) or 2000)
    cur = body.get("currency", "USD")
    return {
        "version": 2, "id": body.get("id") or "",
        "title": body.get("title") or "New trip",
        "status": body.get("status") or "draft",
        "origin": body.get("origin") or body.get("from") or "",
        "destination": body.get("destination") or "",
        "dateFrom": body.get("dateFrom") or start.isoformat(),
        "dateTo": body.get("dateTo") or end.isoformat(),
        "travelers": {"adults": adults, "children": int((body.get("travelers") or {}).get("children", 0)) if isinstance(body.get("travelers"), dict) else 0},
        "currency": cur,
        "budget": {"total": total, "currency": cur, "city_tax": 0, "onsite": 0, "notes": ""},
        "selections": {"flight": {}, "hotel": {}, "car": {}, "attractions": []},
        "itinerary": {"days": []},
        "locks": {"flights": True, "hotel": False, "car": False, "items": [], "days": []},
        "bookings": [], "documents": [], "claims": [], "expenses": [], "memoriesApplied": [],
        "preferences": {}, "weatherSnapshot": {}, "demoClock": None,
        "createdAt": now, "updatedAt": now,
    }


@router.post("/trips", status_code=201)
def create_trip(body: dict[str, Any] = Body(default_factory=dict), request: Request = None):
    store.init_db()
    raw = body.get("state") if isinstance(body.get("state"), dict) else _draft_state(body or {})
    if isinstance(body.get("state"), dict):
        raw = dict(raw)
        for k in ("id",):
            raw.pop(k, None)
        raw["id"] = ""
    try:
        trip = store.create_trip(raw, label="Created", source="manual")
    except TripWiseError:
        raise
    except Exception as exc:
        raise TripWiseError(f"Invalid trip state: {exc}", code="invalid_schema", status_code=422) from exc
    actor = _account_actor(request)
    _assign_trip_owner(trip["id"], actor)
    return {"trip": trip}


@router.post("/trips/sample", status_code=201)
def create_sample_trip(clean: bool = False):
    from services import legacy_view
    store.init_db()
    trip = sample_v2.ensure_sample_trip(store, clean=clean)
    return {"trip": legacy_view.attach_legacy_view(trip)}


@router.get("/sample/v2")
def sample_v2_preview():
    """Preview canonical sample v2 state without writing to the DB."""
    from services import legacy_view
    return {"trip": legacy_view.attach_legacy_view(sample_v2.build_sample_state())}


@router.get("/trips/{trip_id}")
def get_trip(trip_id: str):
    from services import legacy_view
    store.init_db()
    trip = store.get_trip_state(trip_id)
    trip = legacy_view.attach_legacy_view(trip)
    return {"trip": trip, "revisionsCount": trip.get("revisionSeq", 0)}


@router.put("/trips/{trip_id}")
def put_trip(trip_id: str, body: dict[str, Any] = Body(...)):
    store.init_db()
    state = body.get("state")
    if not isinstance(state, dict):
        raise TripWiseError("Body must include state object", code="invalid_schema", status_code=422)
    try:
        res = store.save_trip(
            trip_id, state,
            label=body.get("label") or "Updated",
            source=body.get("source") or "manual",
            base_revision_seq=body.get("baseRevisionSeq"),
            diff=body.get("diff") or {},
        )
    except TripWiseError:
        raise
    except Exception as exc:
        raise TripWiseError(f"Invalid trip state: {exc}", code="invalid_schema", status_code=422) from exc
    return {"trip": res["trip"], "revision": res["revision"], "diff": res["diff"]}


@router.delete("/trips/{trip_id}", status_code=204)
def delete_trip(trip_id: str):
    store.init_db()
    store.delete_trip(trip_id)
    return None


@router.post("/trips/{trip_id}/duplicate", status_code=201)
def duplicate_trip(trip_id: str, body: dict[str, Any] = Body(default_factory=dict), request: Request = None):
    store.init_db()
    trip = store.duplicate_trip(trip_id, (body or {}).get("title"))
    _assign_trip_owner(trip["id"], _account_actor(request))
    return {"trip": trip}


@router.get("/trips/{trip_id}/revisions")
def get_revisions(trip_id: str):
    store.init_db()
    return {"revisions": store.list_revisions(trip_id)}


@router.post("/trips/{trip_id}/restore/{revision_id}")
def restore_revision(trip_id: str, revision_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    res = store.restore_revision(trip_id, revision_id, base_revision_seq=(body or {}).get("baseRevisionSeq"))
    return {"trip": res["trip"], "revision": res["revision"], "diff": res["diff"]}


@router.post("/trips/{trip_id}/undo")
def undo_trip(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    res = store.undo_trip(trip_id, base_revision_seq=(body or {}).get("baseRevisionSeq"))
    return {"trip": res["trip"], "revision": res["revision"], "diff": res["diff"]}


@router.get("/trips/{trip_id}/export")
def export_trip(trip_id: str):
    store.init_db()
    return store.export_trip(trip_id)


@router.post("/trips/import", status_code=201)
def import_trip(body: dict[str, Any] = Body(...), request: Request = None):
    store.init_db()
    trip = store.import_trip(body)
    _assign_trip_owner(trip.get("id"), _account_actor(request))
    return {"trip": trip, "warnings": []}


@router.get("/backup")
def backup():
    store.init_db()
    return store.export_backup()


@router.post("/restore")
def restore(body: dict[str, Any] = Body(...)):
    store.init_db()
    return store.restore_backup(body)


@router.post("/trips/{trip_id}/patches/apply")
def apply_patch(trip_id: str, body: dict[str, Any] = Body(...)):
    store.init_db()
    patch = body.get("patch")
    if not isinstance(patch, dict):
        raise TripWiseError("Body must include patch object", code="invalid_patch", status_code=422)
    res = patch_engine.apply_patch(
        trip_id, patch, base_revision_seq=body.get("baseRevisionSeq"),
        legacy_snapshot=body.get("legacySnapshot"),
    )
    return res


@router.post("/travel/replan/stream")
async def replan_stream(body: dict[str, Any] = Body(...), request: Request = None):
    """Re-plan Copilot SSE: deterministic Sample intents (same Patch Engine contract)."""
    from fastapi.responses import StreamingResponse
    from services import replan_service
    store.init_db()
    trip_id = body.get("tripId")
    instruction = body.get("instruction") or ""
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    # ensures 404 for unknown trip before opening stream
    store.get_trip_state(trip_id)
    return StreamingResponse(
        replan_service.stream_replan(trip_id, instruction, mode=body.get("mode") or "sample",
                                     language=str((body or {}).get("language") or "en")),
        media_type="text/event-stream",
    )


@router.post("/trips/{trip_id}/patches/preview")
def preview_patch(trip_id: str, body: dict[str, Any] = Body(...)):
    store.init_db()
    patch = body.get("patch")
    if not isinstance(patch, dict):
        raise TripWiseError("Body must include patch object", code="invalid_patch", status_code=422)
    return patch_engine.preview_patch(trip_id, patch)


@router.post("/travel/review/stream")
async def review_stream(body: dict[str, Any] = Body(...), request: Request = None):
    from fastapi.responses import StreamingResponse
    from services import review_service
    store.init_db()
    trip_id = body.get("tripId")
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    store.get_trip_state(trip_id)
    return StreamingResponse(
        review_service.stream_review(trip_id, mode=body.get("mode"),
                                     language=str((body or {}).get("language") or "en")),
        media_type="text/event-stream",
    )


@router.post("/travel/review")
def review_json(body: dict[str, Any] = Body(...), request: Request = None):
    """Deterministic trip check without SSE, used by the View trip health card."""
    from services import review_service
    store.init_db()
    trip_id = body.get("tripId")
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    state = store.get_trip_state(trip_id)
    return review_service.build_review(state, mode=body.get("mode"))


@router.post("/trips/{trip_id}/review/apply")
def review_apply(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import review_service
    store.init_db()
    finding_ids = body.get("findingIds") or []
    if not isinstance(finding_ids, list):
        raise TripWiseError("findingIds must be a list", code="invalid_schema", status_code=422)
    return review_service.apply_review_fixes(
        trip_id, finding_ids,
        base_revision_seq=body.get("baseRevisionSeq"),
        legacy_snapshot=body.get("legacySnapshot"),
    )


@router.post("/travel/arena/stream")
async def arena_stream(body: dict[str, Any] = Body(default_factory=dict), request: Request = None):
    from fastapi.responses import StreamingResponse
    from services import arena_service
    store.init_db()
    trip_id = (body or {}).get("tripId")
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    store.get_trip_state(trip_id)
    return StreamingResponse(
        arena_service.stream_arena(trip_id, language=str((body or {}).get("language") or "en")),
        media_type="text/event-stream",
    )


@router.get("/trips/{trip_id}/arena")
def arena_get(trip_id: str):
    store.init_db()
    store.get_trip_state(trip_id)
    return {"source": "live", "storedRuns": store.list_runs(trip_id)}


@router.post("/trips/{trip_id}/arena/merge")
def arena_merge(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import arena_service
    store.init_db()
    return arena_service.merge_arena(
        trip_id, body.get("pickByDay") or {},
        base_run_id=body.get("baseRunId"),
        base_revision_seq=body.get("baseRevisionSeq"),
        legacy_snapshot=body.get("legacySnapshot"),
    )


@router.post("/trips/{trip_id}/documents", status_code=201)
def upload_document(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import booking_service
    store.init_db()
    import base64
    b64 = body.get("contentBase64")
    if isinstance(b64, str) and b64.strip():
        try:
            raw = base64.b64decode(b64, validate=True)
        except Exception as exc:
            raise TripWiseError("Invalid base64 document content", code="invalid_schema", status_code=422) from exc
        return booking_service.ingest_document_bytes(
            trip_id, raw,
            filename=body.get("filename") or "confirmation.pdf",
            mime=body.get("mime"),
        )
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        raise TripWiseError("Body must include non-empty text", code="invalid_schema", status_code=422)
    return booking_service.ingest_document(
        trip_id, text,
        filename=body.get("filename") or "confirmation.txt",
        mime=body.get("mime"),
    )


@router.get("/trips/{trip_id}/documents")
def get_documents(trip_id: str):
    from services import booking_service
    store.init_db()
    return {"documents": booking_service.list_documents(trip_id)}


@router.delete("/trips/{trip_id}/documents/{doc_id}", status_code=204)
def remove_document(trip_id: str, doc_id: str):
    from services import booking_service
    store.init_db()
    booking_service.delete_document(trip_id, doc_id)
    return None


@router.post("/trips/{trip_id}/bookings/reconcile")
def reconcile_booking(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import booking_service
    store.init_db()
    booking = body.get("booking")
    if not isinstance(booking, dict):
        raise TripWiseError("Body must include booking object", code="invalid_schema", status_code=422)
    return booking_service.reconcile_booking(trip_id, booking)


@router.post("/trips/{trip_id}/bookings/apply")
def apply_booking(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import booking_service
    store.init_db()
    booking = body.get("booking")
    if not isinstance(booking, dict):
        raise TripWiseError("Body must include booking object", code="invalid_schema", status_code=422)
    return booking_service.apply_booking(
        trip_id, booking,
        base_revision_seq=body.get("baseRevisionSeq"),
        legacy_snapshot=body.get("legacySnapshot"),
    )


@router.get("/trips/{trip_id}/today")
def get_today(trip_id: str, at: Optional[str] = None, demoDay: Optional[int] = None, demoTime: Optional[str] = None):
    from services import today_service
    return today_service.get_today(trip_id, at=at, demo_day=demoDay, demo_time=demoTime)


@router.post("/travel/replan-day/stream")
async def replan_day_stream(body: dict[str, Any] = Body(...), request: Request = None):
    from fastapi.responses import StreamingResponse
    from services import today_service
    store.init_db()
    trip_id = body.get("tripId")
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    store.get_trip_state(trip_id)
    try:
        day_index = int(body.get("dayIndex", 0))
    except Exception:
        raise TripWiseError("dayIndex must be an integer", code="invalid_schema", status_code=422)
    return StreamingResponse(
        today_service.stream_replan_day(trip_id, day_index, body.get("reason") or "", body.get("instruction") or "",
                                        delay_min=body.get("delayMin")),
        media_type="text/event-stream",
    )


@router.get("/trips/{trip_id}/watch")
def get_watch(trip_id: str):
    from services import watch_service
    return watch_service.get_watch(trip_id)


@router.put("/trips/{trip_id}/watch")
def put_watch(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import watch_service
    return watch_service.set_watch(trip_id, bool(body.get("active", False)), body.get("settings"))


@router.post("/trips/{trip_id}/watch/check")
def check_watch_live(trip_id: str):
    from services import watch_service
    return watch_service.run_live_check(trip_id)


@router.post("/trips/{trip_id}/watch/simulate")
def simulate_watch(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import watch_service
    ev = watch_service.simulate_alert(trip_id, int(body.get("dayIndex", 1)), body.get("type") or "rain")
    return {"event": ev}


@router.get("/trips/{trip_id}/notifications")
def get_notifications(trip_id: str, limit: int = 50):
    from services import notify_service
    store.get_trip_state(trip_id)
    return {"notifications": notify_service.list_notifications(trip_id, limit),
            "channels": notify_service.channels_status()}


@router.get("/trips/{trip_id}/events")
def get_events(trip_id: str, status: Optional[str] = None):
    from services import watch_service
    return {"events": watch_service.list_events(trip_id, status)}


@router.post("/trips/{trip_id}/events/{event_id}/apply")
def apply_event(trip_id: str, event_id: str, body: dict[str, Any] = Body(...)):
    from services import watch_service
    store.init_db()
    return watch_service.apply_event_option(
        trip_id, event_id, body.get("optionId") or "",
        base_revision_seq=body.get("baseRevisionSeq"),
        legacy_snapshot=body.get("legacySnapshot"),
    )


@router.post("/trips/{trip_id}/events/{event_id}/dismiss")
def dismiss_event(trip_id: str, event_id: str):
    from services import watch_service
    return {"event": watch_service.dismiss_event(trip_id, event_id)}


@router.post("/trips/{trip_id}/offline-pack")
def offline_pack(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from fastapi.responses import HTMLResponse
    from services import offline_pack_service
    language = str((body or {}).get("language") or "en")
    html = offline_pack_service.generate_offline_pack(trip_id, language=language)
    return HTMLResponse(html, headers={
        "Content-Disposition": f'attachment; filename="tripwise-{trip_id}-offline.html"',
    })


@router.post("/trips/{trip_id}/offline-queue/replay")
def replay_offline_queue(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services.agent import offline_queue
    return offline_queue.replay_offline_queue(trip_id, (body or {}).get("items"))


@router.get("/trips/{trip_id}/calendar.ics")
def calendar_ics(trip_id: str):
    from fastapi.responses import Response
    from services import offline_pack_service
    ics = offline_pack_service.generate_ics(trip_id)
    return Response(ics, media_type="text/calendar; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="tripwise-{trip_id}.ics"',
    })


@router.get("/trips/{trip_id}/expenses")
def get_expenses(trip_id: str):
    from services import spend_service
    store.init_db()
    return {"expenses": spend_service.list_expenses(trip_id), "budgetSummary": spend_service.budget_summary(trip_id)}


@router.get("/trips/{trip_id}/expenses/split")
def get_expense_split(trip_id: str):
    from services import spend_service
    return spend_service.split_summary(trip_id)


@router.post("/trips/{trip_id}/expenses", status_code=201)
def create_expense(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import spend_service
    store.init_db()
    e = spend_service.add_expense(
        trip_id, float(body.get("amount") or 0), body.get("currency") or "USD",
        body.get("category") or "other", body.get("note") or "", body.get("spentAt"),
        body.get("paidBy") or "", body.get("splitWith"),
    )
    return {"expense": e, "budgetSummary": spend_service.budget_summary(trip_id)}


@router.post("/trips/{trip_id}/expenses/quick-add")
def quick_add_expense(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import spend_service
    store.init_db()
    return spend_service.quick_add(trip_id, body.get("text") or "", body.get("spentAt"))


@router.patch("/trips/{trip_id}/expenses/{expense_id}")
def patch_expense(trip_id: str, expense_id: str, body: dict[str, Any] = Body(...)):
    from services import spend_service
    store.init_db()
    return {"expense": spend_service.update_expense(trip_id, expense_id, body), "budgetSummary": spend_service.budget_summary(trip_id)}


@router.delete("/trips/{trip_id}/expenses/{expense_id}", status_code=204)
def remove_expense(trip_id: str, expense_id: str):
    from services import spend_service
    store.init_db()
    spend_service.delete_expense(trip_id, expense_id)
    return None


@router.get("/trips/{trip_id}/expenses.csv")
def expenses_csv(trip_id: str):
    from fastapi.responses import Response
    from services import spend_service
    csv_text = spend_service.expenses_csv(trip_id)
    return Response(csv_text, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="tripwise-{trip_id}-expenses.csv"',
    })


@router.get("/memories")
def get_memories():
    from services import memory_service
    return {"memories": memory_service.seed_memories()}


@router.get("/memories/defaults")
def get_memory_defaults():
    from services import memory_service
    memory_service.seed_memories()
    defaults = memory_service.apply_to_defaults({})
    return {"defaults": defaults, "appliedKeys": defaults.get("memoryKeysApplied", [])}


@router.post("/memories", status_code=201)
def post_memory(body: dict[str, Any] = Body(...)):
    from services import memory_service
    return {"memory": memory_service.create_memory(body)}


@router.patch("/memories/{memory_id}")
def patch_memory(memory_id: str, body: dict[str, Any] = Body(...)):
    from services import memory_service
    return {"memory": memory_service.update_memory(memory_id, body)}


@router.delete("/memories/{memory_id}", status_code=204)
def remove_memory(memory_id: str):
    from services import memory_service
    memory_service.delete_memory(memory_id)
    return None


@router.post("/travel/decision-demo/stream")
async def decision_demo_stream(body: dict[str, Any] = Body(default_factory=dict), request: Request = None):
    from fastapi.responses import StreamingResponse
    from services import decisions
    store.init_db()
    trip_id = (body or {}).get("tripId")
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    store.get_trip_state(trip_id)
    return StreamingResponse(decisions.stream_decision_demo(trip_id, int((body or {}).get("gates") or 2)), media_type="text/event-stream")


@router.post("/travel/decisions")
def resolve_decision(body: dict[str, Any] = Body(...), request: Request = None):
    from services import decisions
    did = body.get("id")
    choice = body.get("choiceId")
    if not did or not choice:
        raise TripWiseError("Body must include id and choiceId", code="invalid_schema", status_code=422)
    entry = decisions.registry.get(str(did))
    if not entry:
        raise TripWiseError("Unknown decision", code="unknown_decision", status_code=404)
    _require_body_trip_access(entry.get("tripId") or "", request)
    res = decisions.registry.resolve(str(did), str(choice))
    return {"ok": True, "decision": res}


@router.post("/travel/scenarios")
async def get_scenarios(body: dict[str, Any] = Body(...), request: Request = None):
    from services import scenario_service
    store.init_db()
    trip_id = body.get("tripId")
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    mode = (body or {}).get("mode") or "sample"
    if mode in ("ai", "auto"):
        return await scenario_service.build_scenarios_with_ai(
            trip_id, language=str((body or {}).get("language") or "en"))
    return scenario_service.build_scenarios(trip_id)


@router.post("/trips/{trip_id}/scenarios/choose")
def choose_scenario(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import scenario_service
    store.init_db()
    return scenario_service.choose_scenario(
        trip_id, body.get("variantId") or "",
        base_revision_seq=body.get("baseRevisionSeq"), legacy_snapshot=body.get("legacySnapshot"),
    )


@router.post("/travel/simulate-day")
def simulate_day(body: dict[str, Any] = Body(...), request: Request = None):
    from services import simulator_service
    store.init_db()
    trip_id = body.get("tripId")
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    _require_body_trip_access(trip_id, request)
    try:
        day_index = int(body.get("dayIndex", 0))
    except Exception:
        raise TripWiseError("dayIndex must be an integer", code="invalid_schema", status_code=422)
    return simulator_service.simulate_day(trip_id, day_index)


@router.post("/trips/{trip_id}/simulate-day/fix")
def fix_simulated_day(trip_id: str, body: dict[str, Any] = Body(...)):
    from services import simulator_service
    store.init_db()
    try:
        day_index = int(body.get("dayIndex", 0))
    except Exception:
        raise TripWiseError("dayIndex must be an integer", code="invalid_schema", status_code=422)
    return simulator_service.fix_day(
        trip_id, day_index, body.get("findingIds"),
        base_revision_seq=body.get("baseRevisionSeq"), legacy_snapshot=body.get("legacySnapshot"),
    )


@router.post("/trips/{trip_id}/claims/recheck")
def recheck_claims(trip_id: str):
    from services import evidence
    store.init_db()
    trip = store.get_trip_state(trip_id)
    claims = evidence.build_claims(trip)
    cov = evidence.coverage(claims)
    return {"claims": claims, "updated": len(claims), "coverage": cov}


@router.post("/trips/{trip_id}/share")
def create_share_link(trip_id: str):
    from services import share_service
    return share_service.create_share(trip_id)


@router.delete("/trips/{trip_id}/share/{token}")
def revoke_share_link(trip_id: str, token: str):
    from services import share_service
    share_service.revoke_share(trip_id, token)
    return {"ok": True}


@router.get("/evals")
def list_evals(tripId: Optional[str] = None, limit: int = 50):
    from services import eval_service, store as _store
    store.init_db()
    runs = store.list_runs(tripId, limit)
    summary = {
        "count": len(runs),
        "live": sum(1 for r in runs if r.get("source") == "live"),
        "replayed": sum(1 for r in runs if r.get("source") == "replayed"),
        "sample": sum(1 for r in runs if r.get("source") == "sample"),
    }
    return {"runs": runs, "summary": summary}


@router.get("/evals.csv")
def evals_csv(tripId: Optional[str] = None, limit: int = 50):
    import csv as _csv
    import io as _io
    from fastapi.responses import Response
    store.init_db()
    runs = store.list_runs(tripId, limit)
    buf = _io.StringIO()
    w = _csv.writer(buf)
    w.writerow(["id", "trip_id", "mode", "source", "elapsed_ms", "tokens_in", "tokens_out", "cost_usd",
                "tokens_reported", "critic_revisions", "json_valid", "constraints_met", "created_at"])
    for r in runs:
        w.writerow([r.get("id"), r.get("tripId"), r.get("mode"), r.get("source"), r.get("elapsedMs"),
                    r.get("tokensIn"), r.get("tokensOut"), r.get("costUsd"), r.get("tokensReported"),
                    r.get("criticRevisions"), r.get("jsonValid"), json.dumps(r.get("constraintsMet") or {}), r.get("createdAt")])
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="tripwise-evals.csv"'})


@router.get("/trips/{trip_id}/claims")
def get_claims(trip_id: str):
    store.init_db()
    trip = store.get_trip_state(trip_id)
    claims = evidence.build_claims(trip)
    return {"claims": claims, "coverage": evidence.coverage(claims)}


@router.get("/trips/{trip_id}/checks")
def get_checks(trip_id: str):
    from services import checker
    store.init_db()
    trip = store.get_trip_state(trip_id)
    findings = checker.run_checks(trip)
    return {"findings": findings, "score": checker.score_findings(findings)}


def _mask_settings(raw: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for k, v in raw.items():
        if k in SECRET_SETTING_KEYS:
            s = str(v or "")
            out[k] = {"set": bool(s), "masked": ("••••" + s[-4:]) if len(s) >= 4 else ("••••" if s else "")}
        else:
            out[k] = v
    return out


@router.get("/settings")
def get_settings():
    store.init_db()
    return {"settings": _mask_settings(store.get_settings())}


@router.put("/settings")
def put_settings(body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    data = body.get("settings") if isinstance(body.get("settings"), dict) else body
    if not isinstance(data, dict):
        raise TripWiseError("Invalid settings", code="invalid_schema", status_code=422)
    allowed = {
        "homeCity", "currency", "travelers", "pace", "dietary", "mobility",
        "openjiuwen_model", "openjiuwen_base_url", "jiuwenswarm_ws_url",
        "show_agent_timer", "openjiuwen_api_key", "anthropic_api_key",
        "smtp_host", "smtp_port", "smtp_user", "smtp_password", "smtp_from", "smtp_starttls",
        "notify_email_to", "notify_webhook_url", "notify_webhook_token",
        "affiliate_hotel_tag", "affiliate_flight_tag", "affiliate_car_tag", "unit_system",
    }
    for k, v in data.items():
        if k in allowed and v is not None:
            # ignore masked placeholder values from the UI
            if k in SECRET_SETTING_KEYS and isinstance(v, dict):
                continue
            store.set_setting(k, v)
    return {"settings": _mask_settings(store.get_settings())}


def _probe_quick_connection(base_url: str, api_key: str, model: str) -> tuple[bool, int, str]:
    """One tiny real request to check model connectivity (mocked in tests)."""
    import time as _time
    import httpx
    from services.openjiuwen_service import _model_endpoint_and_headers
    started = _time.time()
    kind, url, headers = _model_endpoint_and_headers(base_url, api_key)
    try:
        if kind == "anthropic":
            r = httpx.post(url, headers=headers,
                           json={"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]}, timeout=8.0)
        else:
            r = httpx.post(url, headers=headers,
                           json={"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]}, timeout=8.0)
        ms = int((_time.time() - started) * 1000)
        if r.status_code == 200:
            return True, ms, "Connection OK"
        if r.status_code in (401, 403):
            return False, ms, f"API key rejected ({r.status_code})"
        return False, ms, f"Model endpoint returned HTTP {r.status_code}"
    except Exception as exc:
        ms = int((_time.time() - started) * 1000)
        return False, ms, f"Could not reach model endpoint: {str(exc)[:120]}"


@router.post("/settings/test-connection")
def test_connection(body: dict[str, Any] = Body(default_factory=dict)):
    from models.schemas import TripState  # noqa: F401 (keeps schema import side effects)
    settings = store.get_settings()
    body = body or {}
    mode = body.get("mode") or "quick"
    if mode == "deep":
        ok = bool(settings.get("jiuwenswarm_ws_url") or body.get("jiuwenswarm_ws_url"))
        return {"ok": ok, "latencyMs": 0, "reportedModel": None,
                "message": "Gateway URL configured — start the local JiuwenSwarm gateway to plan" if ok else "No gateway URL"}
    if mode == "sample":
        return {"ok": True, "latencyMs": 0, "reportedModel": None,
                "message": "Instant Preview needs no key or gateway"}
    key = settings.get("openjiuwen_api_key") or settings.get("anthropic_api_key") or body.get("openjiuwen_api_key") or ""
    if isinstance(key, dict):
        key = ""
    model = settings.get("openjiuwen_model") or body.get("openjiuwen_model") or "deepseek-chat"
    base = settings.get("openjiuwen_base_url") or body.get("openjiuwen_base_url") or "https://api.deepseek.com/anthropic"
    if not str(key).strip():
        return {"ok": False, "latencyMs": 0, "reportedModel": model, "message": "No API key configured"}
    ok, ms, message = _probe_quick_connection(str(base), str(key), str(model))
    return {"ok": ok, "latencyMs": ms, "reportedModel": model, "message": message}


@router.post("/notifications/test")
def send_test_notification(body: dict[str, Any] = Body(default_factory=dict)):
    from services import notify_service
    store.init_db()
    body = body or {}
    trip_id = body.get("tripId")
    if not trip_id:
        trips = store.list_trips()
        if trips:
            trip_id = trips[0]["id"]
    if not trip_id:
        raise TripWiseError("Open or save a trip first, then send a test notification.", code="not_found", status_code=409)
    rows = notify_service.notify_event(
        trip_id, None, "TripWise test notification",
        "This is a test alert from Settings — your Trip Watch notifications are working.",
        {"source": "test"},
    )
    return {"ok": True, "notifications": rows, "channels": notify_service.channels_status()}


@router.get("/trips/{trip_id}/quotes")
def get_trip_quotes(trip_id: str):
    from services import providers
    store.init_db()
    store.get_trip_state(trip_id)
    return {"quotes": store.list_provider_quotes(trip_id), "providers": providers.list_providers()}


@router.post("/trips/{trip_id}/quotes/refresh")
def refresh_trip_quotes(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import providers
    store.init_db()
    store.get_trip_state(trip_id)
    body = body or {}
    refs = body.get("itemRefs")
    if refs is not None:
        if not isinstance(refs, list) or len(refs) > 20 or not all(isinstance(x, str) and len(x) <= 80 for x in refs):
            raise TripWiseError("itemRefs must be a list of up to 20 strings", code="invalid_schema", status_code=422)
    return providers.refresh_quotes(trip_id, refs, force=bool(body.get("force")))


def _auth_session_token(request: Request) -> str:
    cookie = request.cookies.get(SESSION_COOKIE) if request is not None else None
    if cookie:
        return cookie
    header = request.headers.get("authorization", "") if request is not None else ""
    if header.lower().startswith("bearer "):
        return header.split(None, 1)[1].strip()
    return ""


def _set_auth_cookie(response: Response, token: str, csrf_token: str) -> None:
    secure = os.environ.get("TRIPWISE_HTTPS", "").strip().lower() in ("1", "true", "yes", "on")
    max_age = auth_service.SESSION_TTL_DAYS * 86400
    response.set_cookie(key=SESSION_COOKIE, value=token, max_age=max_age,
                        httponly=True, samesite="lax", secure=secure, path="/")
    response.set_cookie(key=CSRF_COOKIE, value=csrf_token, max_age=max_age,
                        httponly=False, samesite="lax", secure=secure, path="/")


def _local_dev_auth_allowed(request: Request | None = None) -> bool:
    """Return a one-time dev sign-in token only for explicit local development."""
    flag = os.environ.get("TRIPWISE_DEV_AUTH", "").strip().lower()
    if flag in ("1", "true", "yes", "on"):
        return True
    try:
        host = (request.client.host if request is not None and request.client is not None else "") or ""
        return host in ("127.0.0.1", "::1", "localhost", "testclient")
    except Exception:
        return False


@router.post("/auth/magic-link")
def auth_request_magic_link(request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    body = body or {}
    return auth_service.request_magic_link(str(body.get("email") or ""), allow_dev_token=_local_dev_auth_allowed(request))


@router.post("/auth/verify")
def auth_verify_magic_link(response: Response, body: dict[str, Any] = Body(default_factory=dict)):
    body = body or {}
    res = auth_service.verify_magic_link(str(body.get("token") or ""))
    csrf_token = secrets.token_urlsafe(24)
    _set_auth_cookie(response, res["sessionToken"], csrf_token)
    return {"user": res["user"], "expiresAt": res["expiresAt"], "csrfToken": csrf_token}


@router.get("/auth/me")
def auth_me(request: Request):
    user = auth_service.get_user_by_session(_auth_session_token(request))
    return {"authenticated": bool(user), "user": user}


@router.post("/auth/logout")
def auth_logout(request: Request, response: Response):
    auth_service.logout(_auth_session_token(request))
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@router.delete("/auth/account")
def auth_delete_account(request: Request, response: Response):
    user = auth_service.get_user_by_session(_auth_session_token(request))
    if not user:
        raise TripWiseError("Sign in required", code="unauthorized", status_code=401)
    auth_service.delete_account(user["id"])
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


def _require_auth_user(request: Request) -> dict[str, Any]:
    user = auth_service.get_user_by_session(_auth_session_token(request))
    if not user:
        raise TripWiseError("Sign in required", code="unauthorized", status_code=401)
    return user


@router.get("/trips/{trip_id}/members")
def list_trip_members(trip_id: str, request: Request):
    from services import collab_service
    _require_auth_user(request)
    return collab_service.list_members(trip_id)


@router.post("/trips/{trip_id}/invites")
def create_trip_invite(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import collab_service
    user = _require_auth_user(request)
    body = body or {}
    return collab_service.invite_member(trip_id, user, str(body.get("email") or ""), str(body.get("role") or "editor"), allow_dev_token=_local_dev_auth_allowed(request))


@router.post("/invites/accept")
def accept_trip_invite(request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import collab_service
    user = _require_auth_user(request)
    body = body or {}
    return collab_service.accept_invite(user, str(body.get("token") or ""))


@router.patch("/trips/{trip_id}/members/{user_id}")
def change_trip_member_role(trip_id: str, user_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import collab_service
    user = _require_auth_user(request)
    body = body or {}
    return collab_service.update_member_role(trip_id, user, user_id, str(body.get("role") or ""))


@router.delete("/trips/{trip_id}/members/{user_id}")
def remove_trip_member(trip_id: str, user_id: str, request: Request):
    from services import collab_service
    user = _require_auth_user(request)
    collab_service.remove_member(trip_id, user, user_id)
    return {"ok": True}


@router.get("/trips/{trip_id}/comments")
def get_trip_comments(trip_id: str, request: Request):
    from services import collab_service
    user = _require_auth_user(request)
    return {"comments": collab_service.list_comments(trip_id, user)}


@router.post("/trips/{trip_id}/comments", status_code=201)
def create_trip_comment(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import collab_service
    user = _require_auth_user(request)
    return {"comment": collab_service.add_comment(trip_id, user, str((body or {}).get("body") or ""))}


@router.delete("/trips/{trip_id}/comments/{comment_id}", status_code=204)
def remove_trip_comment(trip_id: str, comment_id: str, request: Request):
    from services import collab_service
    user = _require_auth_user(request)
    collab_service.delete_comment(trip_id, user, comment_id)
    return None


@router.get("/trips/{trip_id}/votes")
def get_trip_votes(trip_id: str, request: Request):
    from services import collab_service
    user = _require_auth_user(request)
    return {"topics": collab_service.list_votes(trip_id, user)}


@router.post("/trips/{trip_id}/votes")
def post_trip_vote(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import collab_service
    user = _require_auth_user(request)
    body = body or {}
    return collab_service.cast_vote(trip_id, user, str(body.get("optionRef") or ""), str(body.get("choice") or ""))


@router.get("/trips/{trip_id}/group/negotiation")
def get_group_negotiation(trip_id: str, request: Request):
    from services import group_negotiation_service
    user = _require_auth_user(request)
    return group_negotiation_service.summarize(trip_id, user)


@router.post("/trips/{trip_id}/group/negotiation/propose")
def propose_group_choice(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import group_negotiation_service
    user = _require_auth_user(request)
    body = body or {}
    return group_negotiation_service.create_group_choice_proposal(
        trip_id, user, str(body.get("optionRef") or ""), str(body.get("choice") or ""),
    )


def _sync_actor_role(trip_id: str, user: dict[str, Any]) -> str:
    from services import collab_service
    conn = store.connect()
    try:
        row = conn.execute("SELECT role FROM trip_members WHERE trip_id=? AND user_id=?", (trip_id, user["id"])).fetchone()
        any_member = conn.execute("SELECT 1 FROM trip_members WHERE trip_id=? LIMIT 1", (trip_id,)).fetchone()
        if not row and any_member:
            raise TripWiseError("You do not have permission to sync this trip", code="forbidden", status_code=403)
        if not row and not any_member:
            with store.tx() as wc:
                wc.execute(
                    "INSERT INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?) "
                    "ON CONFLICT(trip_id, user_id) DO UPDATE SET role='owner'",
                    (trip_id, user["id"], "owner", clock.iso()),
                )
            return "owner"
        return row["role"]
    finally:
        conn.close()


@router.get("/trips/{trip_id}/sync")
def get_trip_sync(trip_id: str, request: Request, sinceSeq: int = 0):
    user = _require_auth_user(request)
    store.init_db()
    trip = store.get_trip_state(trip_id)
    role = _sync_actor_role(trip_id, user)
    revisions = [r for r in store.list_revisions(trip_id) if int(r.get("seq") or 0) > int(sinceSeq or 0)]
    return {
        "tripId": trip_id, "revisionSeq": trip.get("revisionSeq", 1), "role": role,
        "changes": [{"seq": r["seq"], "label": r["label"], "source": r["source"], "createdAt": r.get("createdAt"), "diff": r.get("diff") or {}} for r in revisions],
    }


@router.post("/trips/{trip_id}/sync")
def post_trip_sync(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services.errors import StaleRevisionError
    user = _require_auth_user(request)
    store.init_db()
    current = store.get_trip_state(trip_id)
    role = _sync_actor_role(trip_id, user)
    if role not in ("owner", "editor"):
        raise TripWiseError("Viewers cannot sync changes to this trip", code="forbidden", status_code=403)
    body = body or {}
    state = body.get("state")
    if not isinstance(state, dict):
        raise TripWiseError("Sync requires a trip state object", code="invalid_schema", status_code=422)
    base_seq = body.get("baseRevisionSeq")
    try:
        res = store.save_trip(trip_id, state, label=str(body.get("label") or "Synced from device"),
                              source="manual", base_revision_seq=int(base_seq) if base_seq is not None else None,
                              diff=body.get("diff") if isinstance(body.get("diff"), dict) else None)
    except StaleRevisionError as exc:
        raise TripWiseError(
            "Another device changed this trip first. Review the latest version and try again.",
            code="sync_conflict", status_code=409,
            details={"serverRevisionSeq": current.get("revisionSeq", 1), "serverState": current},
        ) from exc
    trip = res["trip"]
    seq = (res.get("revision") or {}).get("seq") or res.get("revisionSeq")
    return {"status": "synced", "revisionSeq": seq, "trip": trip}


@router.get("/trips/{trip_id}/flight-status")
def get_flight_status(trip_id: str):
    from services import flight_status_service
    return flight_status_service.get_status(trip_id)


@router.put("/trips/{trip_id}/flight-status")
def put_flight_status(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import flight_status_service
    body = body or {}
    return flight_status_service.set_status(
        trip_id, str(body.get("status") or ""), body.get("delayMin") or 0,
        str(body.get("gate") or ""), str(body.get("terminal") or ""), str(body.get("note") or ""),
    )


@router.post("/trips/{trip_id}/flight-status/refresh")
def refresh_flight_status(trip_id: str):
    from services import flight_status_service
    return flight_status_service.refresh_live_status(trip_id)


@router.get("/trips/{trip_id}/inbound-token")
def get_inbound_token(trip_id: str, request: Request):
    from services import inbound_service
    _require_auth_user(request)
    token = inbound_service.ensure_token(trip_id)
    return {"token": token, "path": f"/api/inbound/email/{token}"}


@router.post("/trips/{trip_id}/inbound-token/rotate")
def rotate_inbound_token(trip_id: str, request: Request):
    from services import inbound_service
    _require_auth_user(request)
    token = inbound_service.rotate_token(trip_id)
    return {"token": token, "path": f"/api/inbound/email/{token}"}


@router.post("/inbound/email/{token}")
def receive_inbound_email(token: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import inbound_service
    return inbound_service.handle_inbound(token, body or {})


@router.get("/push/public-key")
def get_push_public_key():
    from services import push_service
    keys = push_service.vapid_keys()
    return {"publicKey": keys["publicKey"], "configured": True}


@router.get("/trips/{trip_id}/push/status")
def get_push_status(trip_id: str):
    from services import push_service
    store.init_db()
    store.get_trip_state(trip_id)
    subs = push_service.list_subscriptions(trip_id)
    return {
        "count": len(subs),
        "subscriptions": [{"id": s["id"], "createdAt": s["createdAt"], "updatedAt": s["updatedAt"],
                           "lastSuccessAt": s["lastSuccessAt"], "lastError": s["lastError"]} for s in subs],
    }


@router.post("/trips/{trip_id}/push/subscribe")
def post_push_subscribe(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import push_service
    body = body or {}
    sub = body.get("subscription") if isinstance(body.get("subscription"), dict) else body
    return push_service.subscribe(trip_id, sub, request.headers.get("user-agent", ""))


@router.post("/trips/{trip_id}/push/unsubscribe")
def post_push_unsubscribe(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import push_service
    body = body or {}
    endpoint = body.get("endpoint")
    if not endpoint and isinstance(body.get("subscription"), dict):
        endpoint = body["subscription"].get("endpoint")
    return push_service.unsubscribe(trip_id, str(endpoint or ""))


@router.post("/trips/{trip_id}/push/test")
def post_push_test(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import push_service
    body = body or {}
    title = str(body.get("title") or "TripWise test push")
    message = str(body.get("body") or "Web Push is working — this test alert came from Settings.")
    res = push_service.send_to_trip(trip_id, title, message, "/")
    return res


@router.get("/trips/{trip_id}/calendar-token")
def get_calendar_token(trip_id: str):
    from services import calendar_service
    token = calendar_service.ensure_feed_token(trip_id)
    return {"token": token, "path": f"/api/calendar/{token}.ics"}


@router.post("/trips/{trip_id}/calendar-token/rotate")
def rotate_calendar_token(trip_id: str):
    from services import calendar_service
    token = calendar_service.rotate_feed_token(trip_id)
    return {"token": token, "path": f"/api/calendar/{token}.ics"}


@router.get("/calendar/{token}.ics")
def calendar_feed(token: str):
    from fastapi.responses import Response
    from services import calendar_service, offline_pack_service
    trip_id = calendar_service.resolve_feed_token(token)
    if not trip_id:
        raise TripWiseError("Unknown calendar link", code="not_found", status_code=404)
    ics = offline_pack_service.generate_ics(trip_id)
    return Response(ics, media_type="text/calendar; charset=utf-8", headers={
        "Content-Disposition": f'inline; filename="tripwise-{trip_id}.ics"',
        "Cache-Control": "max-age=300",
    })


@router.get("/trips/{trip_id}/calendar/matches")
def get_calendar_matches(trip_id: str, status: Optional[str] = None):
    from services import calendar_service
    store.init_db()
    store.get_trip_state(trip_id)
    return {"matches": calendar_service.list_matches(trip_id, status)}


@router.post("/trips/{trip_id}/calendar/import")
def post_calendar_import(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import calendar_service
    body = body or {}
    return calendar_service.import_ics(trip_id, str(body.get("icsText") or body.get("text") or ""))


@router.post("/trips/{trip_id}/calendar/matches/{match_id}/apply")
def post_calendar_match_apply(trip_id: str, match_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import calendar_service
    body = body or {}
    return calendar_service.apply_match(
        trip_id, match_id,
        base_revision_seq=body.get("baseRevisionSeq"),
        legacy_snapshot=body.get("legacySnapshot"),
    )


@router.post("/trips/{trip_id}/calendar/matches/{match_id}/dismiss")
def post_calendar_match_dismiss(trip_id: str, match_id: str):
    from services import calendar_service
    return calendar_service.dismiss_match(trip_id, match_id)


@router.put("/trips/{trip_id}/today/note")
def put_today_note(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import today_service
    body = body or {}
    return today_service.set_transit_note(trip_id, body.get("dayIndex", 0), str(body.get("note") or ""))


@router.get("/trips/{trip_id}/booking-links")
def get_booking_links(trip_id: str):
    from services import handoff_service
    return handoff_service.build_links(trip_id)


@router.get("/trips/{trip_id}/booking-links/audit")
def get_booking_links_audit(trip_id: str):
    from services import handoff_service
    return {"handoffs": handoff_service.list_audit(trip_id)}


@router.get("/trips/{trip_id}/booking-links/{kind}/go")
def go_booking_link(trip_id: str, kind: str):
    from fastapi.responses import RedirectResponse
    from services import handoff_service
    res = handoff_service.go(trip_id, kind)
    return RedirectResponse(url=res["url"], status_code=302, headers={
        "X-TripWise-Handoff-Id": res["handoffId"],
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer-when-downgrade",
    })


@router.post("/feedback", status_code=201)
def post_feedback(body: dict[str, Any] = Body(default_factory=dict), request: Request = None):
    from services import feedback_service
    body = body or {}
    if body.get("tripId"):
        _require_body_trip_access(body.get("tripId"), request)
    fb = feedback_service.add_feedback(
        str(body.get("rating") or ""),
        str(body.get("message") or ""),
        trip_id=body.get("tripId"),
        area=str(body.get("area") or "trip"),
        context=body.get("context") if isinstance(body.get("context"), dict) else None,
    )
    return {"feedback": fb, "summary": feedback_service.summary()}


@router.get("/feedback")
def get_feedback(tripId: Optional[str] = None, limit: int = 100):
    from services import feedback_service
    return {"feedback": feedback_service.list_feedback(tripId, limit),
            "summary": feedback_service.summary(tripId)}


@router.delete("/feedback/{feedback_id}")
def delete_feedback(feedback_id: str):
    from services import feedback_service
    return feedback_service.delete_feedback(feedback_id)


@router.post("/trips/{trip_id}/optimize/route/preview")
def post_optimize_route_preview(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import optimizer_service
    body = body or {}
    try:
        day_index = int(body.get("dayIndex", 0))
    except Exception as exc:
        raise TripWiseError("dayIndex must be an integer", code="invalid_schema", status_code=422) from exc
    return optimizer_service.preview_route(trip_id, day_index)


@router.post("/trips/{trip_id}/optimize/budget/preview")
def post_optimize_budget_preview(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import optimizer_service
    return optimizer_service.preview_budget(trip_id)


@router.get("/routing/status")
def get_routing_status():
    from services import routing_service
    adapters = routing_service.list_adapters()
    return {"liveConfigured": bool(adapters), "providers": adapters,
            "fallback": "estimate (straight-line distance, clearly labelled)",
            "supportedModes": list(routing_service.SUPPORTED_MODES)}


@router.get("/currency/snapshot")
def get_currency_snapshot():
    from services import currency_service
    return currency_service.snapshot()


@router.post("/multicity/plan")
def post_multicity_plan(body: dict[str, Any] = Body(default_factory=dict)):
    from services import multicity_service
    return multicity_service.plan_multicity(body or {})


@router.get("/trips/{trip_id}/multicity")
def get_multicity_plan(trip_id: str):
    from services import multicity_service
    return {"plan": multicity_service.get_plan(trip_id)}


@router.post("/trips/{trip_id}/multicity")
def post_multicity_save(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import multicity_service
    return multicity_service.save_plan(trip_id, body or {})


@router.delete("/trips/{trip_id}/multicity")
def delete_multicity_plan(trip_id: str):
    from services import multicity_service
    return multicity_service.delete_plan(trip_id)


@router.post("/currency/refresh")
def post_currency_refresh():
    from services import currency_service
    return currency_service.refresh_rates()


@router.get("/trips/{trip_id}/calendar/connections")
def get_calendar_connections(trip_id: str):
    from services import calendar_service
    store.init_db()
    store.get_trip_state(trip_id)
    return {"connections": calendar_service.list_connections(trip_id)}


@router.post("/trips/{trip_id}/calendar/connections", status_code=201)
def post_calendar_connection(trip_id: str, body: dict[str, Any] = Body(default_factory=dict)):
    from services import calendar_service
    body = body or {}
    return calendar_service.add_connection(trip_id, str(body.get("url") or ""), str(body.get("name") or ""),
                                           bool(body.get("autoRefresh", True)))


@router.post("/trips/{trip_id}/calendar/connections/{conn_id}/sync")
def post_calendar_connection_sync(trip_id: str, conn_id: str):
    from services import calendar_service
    return calendar_service.sync_connection(trip_id, conn_id)


@router.delete("/trips/{trip_id}/calendar/connections/{conn_id}")
def delete_calendar_connection(trip_id: str, conn_id: str):
    from services import calendar_service
    return calendar_service.delete_connection(trip_id, conn_id)


@router.get("/travel-info")
def get_travel_info(destination: str = "", title: str = ""):
    from services import travel_info_service
    return travel_info_service.destination_info(destination, title)


@router.post("/multicity/create-trip", status_code=201)
def post_multicity_create_trip(body: dict[str, Any] = Body(default_factory=dict), request: Request = None):
    from services import multicity_service
    res = multicity_service.create_trip_from_plan(body or {})
    actor = _account_actor(request)
    _assign_trip_owner((res.get("trip") or {}).get("id"), actor)
    return res
