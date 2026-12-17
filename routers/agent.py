"""TW 4.0 agent foundation APIs: capabilities, brief, proposals, missions, runs and events."""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Body, Request
from fastapi.responses import StreamingResponse

from services import clock, store
from services.errors import TripWiseError
from services.agent import (
    access, brief as brief_service, config, events as events_service,
    missions as mission_service, planning_guard, proposals as proposal_service,
    translation as translation_service, watch_state as watch_state_service, workflows,
)

router = APIRouter(prefix="/api")


def _actor_id(actor: dict[str, Any]) -> str:
    return str(actor.get("userId") or actor.get("authMode") or "local")


@router.get("/agent/capabilities")
def get_agent_capabilities(request: Request):
    store.init_db()
    actor = access.resolve_actor(request)
    enabled = config.agent_enabled_for(actor["authMode"])
    return config.build_capabilities(enabled, actor["authMode"])


@router.get("/agent/preferences")
def get_agent_preferences(request: Request):
    store.init_db()
    access.resolve_actor(request)
    return {"preferences": brief_service.get_preferences()}


@router.put("/agent/preferences")
def put_agent_preferences(request: Request, body: dict[str, Any] = Body(...)):
    store.init_db()
    access.resolve_actor(request)
    prefs = brief_service.put_preferences(body if isinstance(body, dict) else {})
    return {"preferences": prefs}


@router.delete("/agent/preferences")
def delete_agent_preferences(request: Request):
    store.init_db()
    access.resolve_actor(request)
    return {"preferences": brief_service.delete_preferences()}


@router.get("/trips/{trip_id}/agent/brief")
def get_agent_brief(trip_id: str, request: Request):
    store.init_db()
    actor = access.require_trip_access(trip_id, request)
    return {
        "brief": brief_service.get_brief(trip_id),
        "role": actor.get("role"),
        "authMode": actor.get("authMode"),
    }


@router.put("/trips/{trip_id}/agent/brief")
def put_agent_brief(trip_id: str, request: Request, body: dict[str, Any] = Body(...)):
    store.init_db()
    actor = access.require_trip_access(trip_id, request, write=True, owner=True, allow_disabled=False)
    brief = brief_service.put_brief(trip_id, body if isinstance(body, dict) else {})
    return {"brief": brief, "role": actor.get("role"), "authMode": actor.get("authMode")}


@router.delete("/trips/{trip_id}/agent/brief")
def delete_agent_brief(trip_id: str, request: Request):
    store.init_db()
    actor = access.require_trip_access(trip_id, request, write=True, owner=True, allow_disabled=False)
    brief_service.delete_brief(trip_id)
    return {"deleted": True, "role": actor.get("role")}


@router.get("/trips/{trip_id}/agent/brief/export")
def export_agent_brief(trip_id: str, request: Request):
    store.init_db()
    access.require_trip_access(trip_id, request)
    return {"schemaVersion": "1.0", "exportedAt": clock.iso(), "tripId": trip_id,
            "brief": brief_service.get_brief(trip_id)}


@router.post("/trips/{trip_id}/agent/brief/import")
def import_agent_brief(trip_id: str, request: Request, body: dict[str, Any] = Body(...)):
    store.init_db()
    actor = access.require_trip_access(trip_id, request, write=True, owner=True, allow_disabled=False)
    data = body.get("brief") if isinstance(body, dict) and "brief" in body else body
    if not isinstance(data, dict):
        raise TripWiseError("Provide a brief object", code="invalid_request", status_code=422)
    allowed = ("autonomyLevel", "goal", "origin", "dates", "travelers", "budget", "pace",
               "walkingLimitKmPerDay", "interests", "mustSee", "avoid", "lockedItemIds",
               "lockedDays", "quietHours", "limits", "memoryIds", "expectedUpdatedAt")
    payload = {k: data[k] for k in allowed if k in data}
    brief = brief_service.put_brief(trip_id, payload)
    return {"brief": brief, "role": actor.get("role"), "authMode": actor.get("authMode")}


@router.get("/trips/{trip_id}/agent/proposals")
def list_agent_proposals(trip_id: str, request: Request, status: str | None = None):
    store.init_db()
    access.require_trip_access(trip_id, request)
    return {"proposals": proposal_service.list_proposals(trip_id, status),
            "counts": {
                "pending": len(proposal_service.list_proposals(trip_id, "pending")),
            }}


@router.post("/agent/proposals/{proposal_id}/approve")
def approve_agent_proposal(proposal_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    existing = proposal_service.get_proposal(proposal_id)
    actor = access.require_trip_access(existing["tripId"], request, write=True, allow_disabled=False)
    if not body.get("previewHash") or body.get("baseRevisionSeq") is None:
        raise TripWiseError("previewHash and baseRevisionSeq are required", code="invalid_request", status_code=422)
    return proposal_service.approve_proposal(
        proposal_id,
        preview_hash=str(body.get("previewHash")),
        base_revision_seq=int(body.get("baseRevisionSeq")),
        idempotency_key=body.get("idempotencyKey"),
        actor=_actor_id(actor),
    )


@router.post("/agent/proposals/{proposal_id}/reject")
def reject_agent_proposal(proposal_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    existing = proposal_service.get_proposal(proposal_id)
    actor = access.require_trip_access(existing["tripId"], request, write=True, allow_disabled=False)
    return proposal_service.reject_proposal(proposal_id, reason=body.get("reason"), actor=_actor_id(actor))


@router.post("/agent/proposals/{proposal_id}/undo")
def undo_agent_proposal(proposal_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    existing = proposal_service.get_proposal(proposal_id)
    actor = access.require_trip_access(existing["tripId"], request, write=True, allow_disabled=False)
    return proposal_service.undo_proposal(proposal_id, idempotency_key=body.get("idempotencyKey"), actor=_actor_id(actor))


@router.post("/trips/{trip_id}/agent/chat")
def chat_agent_edit(trip_id: str, request: Request, body: dict[str, Any] = Body(...)):
    """One-off free-text request from Assistant chat (does not create a reusable mission)."""
    store.init_db()
    actor = access.require_trip_access(trip_id, request, write=True, allow_disabled=False)
    instruction = str((body or {}).get("instruction") or "").strip()
    if not instruction:
        raise TripWiseError("Tell the agent what to change.", code="invalid_request", status_code=422)
    return workflows.run_edit_trip(trip_id, instruction, actor=_actor_id(actor), auth_mode=actor.get("authMode"))


@router.post("/trips/{trip_id}/agent/missions")
def create_agent_mission(trip_id: str, request: Request, body: dict[str, Any] = Body(...)):
    store.init_db()
    actor = access.require_trip_access(trip_id, request, write=True, allow_disabled=False)
    mission = mission_service.create_mission(
        trip_id,
        kind=body.get("kind"),
        goal=body.get("goal"),
        title=body.get("title"),
        schedule=body.get("schedule"),
        budget=body.get("budget"),
        actor=_actor_id(actor),
        auth_mode=actor.get("authMode"),
    )
    return {"mission": mission}


@router.get("/trips/{trip_id}/agent/missions")
def list_agent_missions(trip_id: str, request: Request):
    store.init_db()
    access.require_trip_access(trip_id, request)
    return {"missions": mission_service.list_missions(trip_id)}


@router.patch("/agent/missions/{mission_id}")
def update_agent_mission(mission_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    mission = mission_service.get_mission(mission_id)
    actor = access.require_trip_access(mission["tripId"], request, write=True, allow_disabled=False)
    updated = mission_service.update_mission(
        mission_id, status=body.get("status"), title=body.get("title"), actor=_actor_id(actor),
    )
    return {"mission": updated}


@router.delete("/agent/missions/{mission_id}")
def delete_agent_mission(mission_id: str, request: Request):
    store.init_db()
    mission = mission_service.get_mission(mission_id)
    actor = access.require_trip_access(mission["tripId"], request, write=True, allow_disabled=False)
    return mission_service.delete_mission(mission_id, actor=_actor_id(actor))


@router.post("/agent/missions/{mission_id}/run")
def run_agent_mission(mission_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    mission = mission_service.get_mission(mission_id)
    trip_id = mission["tripId"]
    actor = access.require_trip_access(trip_id, request, write=True, allow_disabled=False)
    manual_check = bool(body.get("manualCheck"))
    check_key = f"manual_check:{mission_id}"
    if manual_check:
        until = watch_state_service.cooldown_remaining(trip_id, check_key)
        if until:
            remaining = (clock.parse_iso(until) - clock.now()).total_seconds()
            retry = max(1, int(remaining + 0.999))
            raise TripWiseError("Please wait before checking this mission again.",
                                code="manual_check_rate_limited", status_code=429,
                                details={"retryAfterSec": retry, "cooldownUntil": until})
    res = mission_service.run_mission(mission_id, actor=_actor_id(actor))
    if manual_check:
        try:
            sec = max(0, int(os.environ.get("TRIPWISE_AGENT_MANUAL_CHECK_COOLDOWN_SEC", "30")))
        except (TypeError, ValueError):
            sec = 30
        watch_state_service.start_cooldown(
            trip_id, check_key,
            value={"missionId": mission_id, "runId": (res.get("run") or {}).get("runId")},
            cooldown_sec=sec,
        )
    return res


@router.get("/agent/runs/{run_id}")
def get_agent_run(run_id: str, request: Request):
    store.init_db()
    run = workflows.get_run(run_id)
    access.require_trip_access(run["tripId"], request)
    return {"run": run}


@router.get("/trips/{trip_id}/agent/events")
def get_agent_events(trip_id: str, request: Request, afterSeq: int = 0, limit: int = 100):
    store.init_db()
    access.require_trip_access(trip_id, request)
    return events_service.list_events(trip_id, after_seq=afterSeq, limit=limit)


@router.get("/trips/{trip_id}/agent/events/stream")
async def stream_agent_events(trip_id: str, request: Request, afterSeq: int = 0):
    store.init_db()
    access.require_trip_access(trip_id, request)
    # Reconnect via Last-Event-ID header when present; query fallback supported too.
    header_cursor = request.headers.get("last-event-id")
    cursor = afterSeq
    if header_cursor is not None:
        try:
            cursor = max(cursor, int(header_cursor))
        except ValueError:
            pass

    async def gen():
        async for chunk in events_service.stream_events(trip_id, after_seq=cursor, request=request):
            yield chunk

    return StreamingResponse(gen(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache, no-transform",
        "X-Accel-Buffering": "no",
    })


@router.post("/trips/{trip_id}/translate")
def translate_saved_trip(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    store.init_db()
    actor = access.require_trip_access(trip_id, request, write=True, allow_disabled=False)
    prop = translation_service.create_translation_proposal(
        trip_id, str(body.get("language") or "en"),
        actor=_actor_id(actor), auth_mode=actor.get("authMode"),
    )
    return {"status": "proposal_created", "proposal": prop}


@router.get("/trips/{trip_id}/providers")
def get_trip_providers(trip_id: str, request: Request):
    from services import provider_hub
    store.init_db()
    access.require_trip_access(trip_id, request)
    data = provider_hub.get_capabilities()
    data["tripId"] = trip_id
    return data


@router.get("/trips/{trip_id}/offline-map-pack")
def get_offline_map_pack(trip_id: str, request: Request, language: str = "en"):
    from services import map_pack_service
    store.init_db()
    access.require_trip_access(trip_id, request)
    return {"manifest": map_pack_service.build_region_manifest(trip_id, language=language)}


@router.get("/trips/{trip_id}/offline-map-pack/tiles")
def get_offline_map_pack_tiles(trip_id: str, request: Request, language: str = "en"):
    from fastapi.responses import Response
    from services import map_pack_service
    store.init_db()
    access.require_trip_access(trip_id, request)
    pack = map_pack_service.build_tile_pack(trip_id, language=language)
    return Response(pack["zipBytes"], media_type="application/zip", headers={
        "Content-Disposition": f'attachment; filename="{pack["filename"]}"',
    })


@router.get("/trips/{trip_id}/debrief")
def get_trip_debrief(trip_id: str, request: Request):
    from services import post_trip_debrief
    store.init_db()
    access.require_trip_access(trip_id, request)
    return {"debrief": post_trip_debrief.build_debrief(trip_id)}


@router.post("/trips/{trip_id}/debrief/memory")
def propose_debrief_memory(trip_id: str, request: Request, body: dict[str, Any] = Body(default_factory=dict)):
    from services import post_trip_debrief
    store.init_db()
    actor = access.require_trip_access(trip_id, request, write=True, allow_disabled=False)
    key = str((body or {}).get("key") or "").strip()
    result = post_trip_debrief.create_memory_proposal(
        trip_id, key, actor=_actor_id(actor), auth_mode=actor.get("authMode"),
    )
    return {"status": "proposal_created", **result}


@router.post("/travel/planning-advisories")
def post_planning_advisories(body: dict[str, Any] = Body(default_factory=dict)):
    """Deterministic pre-trip guardrails over a draft planning state (no persistence)."""
    return planning_guard.advisories_for_draft(body)
