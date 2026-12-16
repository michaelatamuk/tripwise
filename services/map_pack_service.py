"""TW 4.1a safe local-first region offline map pack manifest.

We do not bundle third-party map tiles by default: downloading tiles requires a
licensed tile provider. This service builds a deterministic, self-contained
region manifest (bounds, stops, license/status fields) that works offline with
the schematic route in the Offline Pack. When an operator configures
TRIPWISE_MAP_TILE_PROVIDER + TRIPWISE_MAP_TILE_LICENSE, the manifest records that
tile packs are enabled, while tile files still require a future adapter.
"""
from __future__ import annotations

import io
import json
import math
import os
import zipfile
from typing import Any

from services import clock, store
from services.errors import TripWiseError

MANIFEST_FORMAT = "tripwise-region-manifest-v1"
TILE_PACK_FORMAT = "tripwise-tile-pack-v1"
MAX_TILE_PACK_BYTES = 5 * 1024 * 1024
MAX_TILE_BYTES = 2 * 1024 * 1024


def _env(name: str) -> str:
    return str(os.environ.get(name, "") or "").strip()


def _max_tiles() -> int:
    try:
        value = int(_env("TRIPWISE_MAP_TILE_MAX_TILES") or 24)
    except ValueError:
        value = 24
    return max(1, min(64, value))


def _tile_timeout() -> float:
    try:
        value = float(_env("TRIPWISE_MAP_TILE_TIMEOUT_SEC") or 10)
    except ValueError:
        value = 10.0
    return max(1.0, min(30.0, value))


def _valid_url_template(template: str) -> bool:
    text = str(template or "").strip()
    return text.startswith("https://") and "{z}" in text and "{x}" in text and "{y}" in text


def _tile_api_key() -> str:
    return _env("TRIPWISE_MAP_TILE_API_KEY")


def _fetch_tile_bytes(url: str, timeout: float) -> bytes:
    """Single HTTP boundary for optional licensed tile downloads (monkeypatched in tests)."""
    import httpx
    resp = httpx.get(url, timeout=timeout, follow_redirects=True)
    resp.raise_for_status()
    return resp.content


def provider_status() -> dict[str, Any]:
    tile_provider = _env("TRIPWISE_MAP_TILE_PROVIDER")[:80]
    license_name = _env("TRIPWISE_MAP_TILE_LICENSE")[:120]
    template = _env("TRIPWISE_MAP_TILE_URL_TEMPLATE")
    configured = bool(tile_provider and license_name)
    download_available = bool(configured and _valid_url_template(template))
    return {
        "configured": configured,
        "tileProvider": tile_provider or None,
        "license": license_name or None,
        "sourceType": "tile_provider" if configured else "schematic",
        "tilesIncluded": False,
        "downloadAvailable": download_available,
        "schematicAvailable": True,
        "note": (
            "Region manifests include saved stops and a schematic route. "
            "Tile packs download only when a licensed tile provider URL template is configured; "
            "no external tiles are bundled by default."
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
            "tilePackDownloadAvailable": bool(provider.get("downloadAvailable")),
            "schematicRouteAvailable": True,
            "note": (
                "This manifest is a region descriptor, not third-party map tiles. "
                "A licensed tile provider is required for downloadable tile packs; "
                "the Offline Pack schematic route works without network access."
            ),
        },
    }


def _lon_to_tile_x(lon: float, z: int) -> int:
    n = 2 ** z
    return max(0, min(n - 1, int((lon + 180.0) / 360.0 * n)))


def _lat_to_tile_y(lat: float, z: int) -> int:
    n = 2 ** z
    lat_rad = math.radians(max(-85.05112878, min(85.05112878, lat)))
    value = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return max(0, min(n - 1, int(value)))


def _tiles_for_bounds(bounds: dict[str, Any], z: int) -> list[tuple[int, int, int]]:
    x0 = _lon_to_tile_x(float(bounds["west"]), z)
    x1 = _lon_to_tile_x(float(bounds["east"]), z)
    y0 = _lat_to_tile_y(float(bounds["north"]), z)
    y1 = _lat_to_tile_y(float(bounds["south"]), z)
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    return [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def build_tile_pack(trip_id: str, *, language: str = "en") -> dict[str, Any]:
    """Build an optional licensed region tile ZIP (never runs without provider config)."""
    status = provider_status()
    template = _env("TRIPWISE_MAP_TILE_URL_TEMPLATE")
    if not status.get("downloadAvailable") or not _valid_url_template(template):
        raise TripWiseError(
            "Tile pack download requires a licensed tile provider configured via "
            "TRIPWISE_MAP_TILE_PROVIDER, TRIPWISE_MAP_TILE_LICENSE and a HTTPS "
            "TRIPWISE_MAP_TILE_URL_TEMPLATE containing {z}/{x}/{y}.",
            code="tile_provider_not_configured", status_code=409,
        )
    manifest = build_region_manifest(trip_id, language=language)
    bounds = (manifest.get("region") or {}).get("bounds")
    if not bounds:
        raise TripWiseError("This trip has no mapped stops for a tile pack.", code="no_map_coordinates", status_code=422)
    max_tiles = _max_tiles()
    chosen: list[tuple[int, int, int]] = []
    for z in range(14, 0, -1):
        tiles = _tiles_for_bounds(bounds, z)
        if len(tiles) <= max_tiles:
            chosen = tiles
            break
    if not chosen:
        raise TripWiseError("Region is too large for the configured tile pack limit.", code="tile_pack_too_large", status_code=413)
    api_key = _tile_api_key()
    timeout = _tile_timeout()
    tile_entries: list[dict[str, Any]] = []
    files: dict[str, bytes] = {}
    total = 0
    for (z, x, y) in chosen:
        url = template.replace("{z}", str(z)).replace("{x}", str(x)).replace("{y}", str(y))
        if api_key:
            url += ("&" if "?" in url else "?") + "key=" + api_key
        data = _fetch_tile_bytes(url, timeout)
        if not isinstance(data, (bytes, bytearray)) or not data:
            raise TripWiseError("Tile provider returned an empty tile.", code="tile_provider_error", status_code=502)
        if len(data) > MAX_TILE_BYTES:
            raise TripWiseError("Tile provider returned a tile above the safe size limit.", code="tile_pack_too_large", status_code=413)
        total += len(data)
        if total > MAX_TILE_PACK_BYTES:
            raise TripWiseError("Tile pack exceeds the 5 MB limit.", code="tile_pack_too_large", status_code=413)
        path = f"tiles/{z}/{x}/{y}.png"
        files[path] = bytes(data)
        tile_entries.append({"z": z, "x": x, "y": y, "path": path, "bytes": len(data)})
    tile_manifest = {
        "schemaVersion": TILE_PACK_FORMAT,
        "generatedAt": clock.iso(),
        "tripId": str(manifest.get("tripId") or trip_id),
        "language": str(language or "en")[:12],
        "region": manifest.get("region"),
        "map": {
            "tileProvider": status.get("tileProvider"),
            "license": status.get("license"),
            "attribution": _env("TRIPWISE_MAP_TILE_ATTRIBUTION")[:200],
            "sourceType": "tile_provider",
            "tileCount": len(chosen),
            "maxTiles": max_tiles,
            "zoom": chosen[0][0] if chosen else None,
            "totalBytes": total,
            "note": "Generated only because a licensed tile provider was configured. Attribution must be shown when using these tiles.",
        },
        "tiles": tile_entries,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(tile_manifest, ensure_ascii=False, indent=2))
        for path, data in sorted(files.items()):
            zf.writestr(path, data)
    raw = buf.getvalue()
    if len(raw) > MAX_TILE_PACK_BYTES:
        raise TripWiseError("Tile pack exceeds the 5 MB limit.", code="tile_pack_too_large", status_code=413)
    return {
        "ok": True,
        "filename": f"tripwise-{trip_id}-tiles.zip",
        "zipBytes": raw,
        "manifest": tile_manifest,
    }
