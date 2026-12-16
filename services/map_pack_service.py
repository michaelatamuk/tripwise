"""TW 4.1a safe local-first region offline map pack manifest.

We do not bundle third-party map tiles by default: downloading tiles requires a
licensed tile provider. This service builds a deterministic, self-contained
region manifest (bounds, stops, license/status fields) that works offline with
the schematic route in the Offline Pack. When an operator configures
TRIPWISE_MAP_TILE_PROVIDER + TRIPWISE_MAP_TILE_LICENSE, the manifest records that
tile packs are enabled, while tile files still require a future adapter.
"""
from __future__ import annotations

import os
from typing import Any

from services import clock, store

MANIFEST_FORMAT = "tripwise-region-manifest-v1"


def provider_status() -> dict[str, Any]:
    tile_provider = str(os.environ.get("TRIPWISE_MAP_TILE_PROVIDER", "") or "").strip()[:80]
    license_name = str(os.environ.get("TRIPWISE_MAP_TILE_LICENSE", "") or "").strip()[:120]
    configured = bool(tile_provider and license_name)
    return {
        "configured": configured,
        "tileProvider": tile_provider or None,
        "license": license_name or None,
        "sourceType": "tile_provider" if configured else "schematic",
        "tilesIncluded": False,
        "schematicAvailable": True,
        "note": (
            "Region manifests include saved stops and a schematic route. "
            "Live map tiles are not bundled without a licensed tile provider."
        ),
    }


def _stops(state: dict[str, Any]) -> list[dict[str, Any]]:
    stops: list[dict[str, Any]] = []
    for di, day in enumerate(((state.get("itinerary") or {}).get("days") or [])):
        for item in day.get("items") or []:
            lat, lng = item.get("lat"), item.get("lng")
            if lat is None or lng is None:
                continue
            try:
                lat_f, lng_f = float(lat), float(lng)
            except (TypeError, ValueError):
                continue
            stops.append({
                "day": di + 1,
                "date": day.get("date") or "",
                "time": item.get("time") or "",
                "activity": str(item.get("activity") or "")[:160],
                "location": str(item.get("location") or "")[:160],
                "lat": round(lat_f, 6),
                "lng": round(lng_f, 6),
            })
    return stops


def _bounds(stops: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not stops:
        return None
    pad = 0.02
    min_lat = min(s["lat"] for s in stops) - pad
    max_lat = max(s["lat"] for s in stops) + pad
    min_lng = min(s["lng"] for s in stops) - pad
    max_lng = max(s["lng"] for s in stops) + pad
    return {
        "south": round(max(-90.0, min_lat), 6),
        "west": round(max(-180.0, min_lng), 6),
        "north": round(min(90.0, max_lat), 6),
        "east": round(min(180.0, max_lng), 6),
    }


def build_region_manifest(trip_id: str, *, language: str = "en", state: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a region map-pack manifest for a trip without external fetches."""
    store.init_db()
    trip_state = state if isinstance(state, dict) else store.get_trip_state(trip_id)
    stops = _stops(trip_state)
    bounds = _bounds(stops)
    provider = provider_status()
    region_label = str(trip_state.get("destination") or trip_state.get("title") or "Trip")[:160]
    center = None
    if stops:
        center = {
            "lat": round(sum(s["lat"] for s in stops) / len(stops), 6),
            "lng": round(sum(s["lng"] for s in stops) / len(stops), 6),
        }
    return {
        "schemaVersion": MANIFEST_FORMAT,
        "tripId": str(trip_state.get("id") or trip_id),
        "generatedAt": clock.iso(),
        "language": str(language or "en")[:12],
        "region": {
            "label": region_label,
            "bounds": bounds,
            "center": center,
            "stopCount": len(stops),
            "stops": stops,
        },
        "map": provider,
        "offline": {
            "selfContainedManifest": True,
            "externalTilesRequiredForTiles": not provider["configured"],
            "schematicRouteAvailable": True,
            "note": (
                "This manifest is a region descriptor, not third-party map tiles. "
                "A licensed tile provider is required for downloadable tile packs; "
                "the Offline Pack schematic route works without network access."
            ),
        },
    }
