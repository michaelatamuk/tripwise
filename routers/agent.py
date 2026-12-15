"""TW 4.0 agent foundation APIs: capabilities, trip brief and verified proposals."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Request

from services import store
from services.errors import TripWiseError
from services.agent import access, brief as brief_service, config, proposals as proposal_service

router = APIRouter(prefix="/api")


def _actor_id(actor: dict[str, Any]) -> str:
    return str(actor.get("userId") or actor.get("authMode") or "local")


@router.get("/agent/capabilities")
def get_agent_capabilities(request: Request):
    store.init_db()
    actor = access.resolve_actor(request)
    enabled = config.agent_enabled_for(actor["authMode"])
    return config.build_capabilities(enabled, actor["authMode"])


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
    res = proposal_service.approve_proposal(
        proposal_id,
        preview_hash=str(body.get("previewHash")),
        base_revision_seq=int(body.get("baseRevisionSeq")),
        idempotency_key=body.get("idempotencyKey"),
        actor=_actor_id(actor),
    )
    return res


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
