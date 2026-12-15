"""TW 4.0 agent foundation APIs: capabilities + trip brief."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Request

from services import store
from services.agent import access, brief as brief_service, config

router = APIRouter(prefix="/api")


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
    access.require_trip_access(trip_id, request, write=True, owner=True, allow_disabled=False)
    brief = brief_service.put_brief(trip_id, body if isinstance(body, dict) else {})
    actor = access.resolve_actor(request)
    return {"brief": brief, "role": actor.get("role"), "authMode": actor.get("authMode")}
