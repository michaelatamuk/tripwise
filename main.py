import asyncio
import base64
import hmac
import os
import re
import secrets
import sys
import time
from collections import deque

# Windows consoles default to cp1252, which cannot encode the emoji / box-drawing
# characters used in the service log lines — force UTF-8 so startup doesn't crash.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from config import settings
from routers.travel import router as travel_router
from routers.trips import router as trips_router
from routers.agent import router as agent_router
from services import store
from services.errors import TripWiseError
from fastapi.responses import JSONResponse

app = FastAPI(title="TripWise", version="2.0.0", description="Multi-Agent Travel Planner — Python/FastAPI port")

app.include_router(travel_router)
app.include_router(trips_router)
app.include_router(agent_router)


_watch_poller_task = None
_agent_scheduler_task = None


async def _watch_poller_loop():
    """Periodically check active Trip Watch trips with the live Open-Meteo adapter."""
    await asyncio.sleep(float(os.environ.get("TRIPWISE_WATCH_POLL_INITIAL_DELAY", "90")))
    while True:
        try:
            from services import watch_service
            await asyncio.to_thread(watch_service.poll_active_watches)
        except Exception:
            pass
        await asyncio.sleep(float(os.environ.get("TRIPWISE_WATCH_POLL_INTERVAL_SEC", "900")))


async def _agent_scheduler_loop():
    """Single TW 4.0 scheduler; owns agent jobs and replaces the old watch poller."""
    from services.agent import scheduler
    await scheduler.worker_loop()


@app.on_event("startup")
async def _init_foundation_db():
    global _watch_poller_task, _agent_scheduler_task
    try:
        store.init_db()
    except Exception:
        pass
    try:
        from services import live_providers
        live_providers.register_configured_live_adapters()
    except Exception:
        pass
    try:
        from services.agent import legacy_migration
        legacy_migration.migrate_legacy_watches(create_backup=True)
    except Exception:
        pass
    try:
        from services.agent import config as agent_config
        scheduler_on = agent_config.scheduler_enabled_for(agent_config.agent_enabled_for("local_anonymous"))
    except Exception:
        scheduler_on = False
    if scheduler_on:
        # One scheduler owns background work; old poller must not run in parallel.
        _agent_scheduler_task = asyncio.create_task(_agent_scheduler_loop())
    elif os.environ.get("TRIPWISE_DISABLE_WATCH_POLLER", "").strip().lower() not in ("1", "true", "yes", "on"):
        _watch_poller_task = asyncio.create_task(_watch_poller_loop())


@app.on_event("shutdown")
async def _stop_watch_poller():
    global _watch_poller_task, _agent_scheduler_task
    if _watch_poller_task is not None:
        _watch_poller_task.cancel()
        try:
            await _watch_poller_task
        except BaseException:
            pass
        _watch_poller_task = None
    if _agent_scheduler_task is not None:
        _agent_scheduler_task.cancel()
        try:
            await _agent_scheduler_task
        except BaseException:
            pass
        _agent_scheduler_task = None


@app.exception_handler(TripWiseError)
async def _tripwise_error_handler(_request, exc: TripWiseError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


@app.middleware("http")
async def _revalidate_static(request, call_next):
    """Make browsers revalidate static assets so UI updates are never stale."""
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


_READ_METHODS = ("GET", "HEAD", "OPTIONS")


def _access_error_response(exc: TripWiseError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


@app.middleware("http")
async def _trip_access_guard(request, call_next):
    """M1.1 hardening: once accounts exist, protect existing trip/settings routes.

    Local-first databases with no accounts keep anonymous loopback trust and
    shared-password/Basic deployments keep workspace-admin behaviour. Public
    share links, auth endpoints and static assets remain outside this guard.
    """
    path = request.url.path
    if not path.startswith("/api/"):
        return await call_next(request)
    try:
        from services.agent import access as agent_access
        if not agent_access.accounts_present():
            return await call_next(request)
        if path.startswith("/api/auth/") or (path == "/api/sample/v2" and request.method.upper() in _READ_METHODS):
            return await call_next(request)
        # Shared-password deployments are already validated by _access_guard (Basic auth).
        if os.environ.get("TRIPWISE_ACCESS_PASSWORD", "").strip() and \
                request.headers.get("authorization", "").lower().startswith("basic "):
            return await call_next(request)
        method = request.method.upper()
        read = method in _READ_METHODS
        if path == "/api/trips/import":
            agent_access.require_workspace_admin(request)
        elif path in ("/api/backup", "/api/restore") or path == "/api/settings" or \
                path.startswith("/api/settings/") or path == "/api/notifications/test":
            agent_access.require_workspace_admin(request)
        elif path == "/api/trips" or path == "/api/trips/sample" or path == "/api/invites/accept":
            agent_access.require_authenticated_actor(request)
        elif path.startswith("/api/memories"):
            if read:
                agent_access.require_authenticated_actor(request)
            else:
                agent_access.require_workspace_admin(request)
        elif path == "/api/currency/refresh" or path == "/api/health/detail":
            agent_access.require_workspace_admin(request)
        elif path.startswith("/api/evals") or path.startswith("/api/feedback"):
            if path == "/api/feedback" and method == "POST":
                agent_access.require_authenticated_actor(request)
            else:
                agent_access.require_workspace_admin(request)
        else:
            m = re.match(r"^/api/trips/([^/]+)(/.*)?$", path)
            if m:
                trip_id = m.group(1)
                if trip_id in ("sample", "import"):
                    agent_access.require_authenticated_actor(request)
                else:
                    rest = m.group(2) or ""
                    owner = False
                    if method == "DELETE" and rest in ("", "/"):
                        owner = True
                    elif (rest.startswith("/members") or rest.startswith("/invites")) and not read:
                        owner = True
                    elif rest.startswith("/share") and not read:
                        owner = True
                    agent_access.require_trip_access(trip_id, request, write=not read, owner=owner)
            else:
                public_exact = {
                    "/api/config", "/api/geocode", "/api/push/public-key",
                    "/api/currency/snapshot", "/api/routing/status",
                }
                public_prefix = ("/api/calendar/", "/api/inbound/email/")
                public_remaining = path in public_exact and read or path.startswith(public_prefix)
                if not public_remaining:
                    # Hosted/account modes default-deny unmapped API routes for anonymous callers.
                    agent_access.require_authenticated_actor(request)
    except TripWiseError as exc:
        return _access_error_response(exc)
    except Exception:
        # Fail closed: never let an unexpected guard error bypass authorization.
        return JSONResponse(status_code=503, content={
            "error": {"code": "guard_unavailable", "message": "Could not verify access right now. Please retry.", "details": {}}})
    return await call_next(request)


def _same_origin(value: str, host: str) -> bool:
    try:
        rest = value.split("://", 1)[1]
        netloc = rest.split("/", 1)[0]
        return bool(host) and netloc.lower() == host.lower()
    except Exception:
        return False


@app.middleware("http")
async def _csrf_guard(request, call_next):
    """M1.9 CSRF protection for cookie-authenticated account-mode API mutations.

    Every cookie-authenticated mutation must carry the double-submit
    X-CSRF-Token header matching the tw_csrf cookie — including non-browser
    clients that omit Origin/Referer. Same-origin is additionally verified when
    Origin/Referer is present. Bearer-token clients do not use cookies and are
    outside CSRF scope; sign-in endpoints are exempt because no session exists yet.
    """
    path = request.url.path
    method = request.method.upper()
    if (not path.startswith("/api/") or method in _READ_METHODS
            or path in ("/api/auth/magic-link", "/api/auth/verify")):
        return await call_next(request)
    try:
        from services.agent import access as agent_access
        if not agent_access.accounts_present() or not request.cookies.get("tw_session"):
            return await call_next(request)
    except Exception:
        # Fail closed if account state cannot be verified for a cookie mutation.
        return JSONResponse(status_code=503, content={
            "error": {"code": "guard_unavailable", "message": "Could not verify CSRF state right now. Please retry.", "details": {}}})
    origin = (request.headers.get("origin") or "").strip()
    referer = (request.headers.get("referer") or "").strip()
    host = request.headers.get("host", "")
    if origin and not _same_origin(origin, host):
        return JSONResponse(status_code=403, content={
            "error": {"code": "csrf_required", "message": "Cross-site request blocked", "details": {}}})
    if not origin and referer and not _same_origin(referer, host):
        return JSONResponse(status_code=403, content={
            "error": {"code": "csrf_required", "message": "Cross-site request blocked", "details": {}}})
    cookie_token = request.cookies.get("tw_csrf", "")
    header_token = request.headers.get("x-csrf-token", "")
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        return JSONResponse(status_code=403, content={
            "error": {"code": "csrf_required", "message": "Missing or invalid CSRF token", "details": {}}})
    return await call_next(request)


@app.middleware("http")
async def _access_guard(request, call_next):
    """Optional HTTP Basic login for public deployments (TRIPWISE_ACCESS_PASSWORD).

    Empty password keeps the local-first open behaviour. /health stays public for
    hosting checks and /s/{token} read-only share links stay available to guests.
    """
    password = os.environ.get("TRIPWISE_ACCESS_PASSWORD", "")
    path = request.url.path
    if not password or path == "/health" or path.startswith("/s/"):
        return await call_next(request)
    username = (os.environ.get("TRIPWISE_ACCESS_USER") or "tripwise").strip()
    header = request.headers.get("authorization", "")
    allowed = False
    if header.lower().startswith("basic "):
        try:
            raw = base64.b64decode(header.split(None, 1)[1]).decode("utf-8")
            user, supplied = raw.split(":", 1)
            allowed = hmac.compare_digest(user, username) and hmac.compare_digest(supplied, password)
        except Exception:
            allowed = False
    if not allowed:
        headers = {"WWW-Authenticate": 'Basic realm="TripWise"'}
        if path.startswith("/api/"):
            return JSONResponse(
                status_code=401, headers=headers,
                content={"error": {"code": "unauthorized", "message": "Login required", "details": {}}},
            )
        return Response(status_code=401, content="Login required", headers=headers)
    return await call_next(request)


_RATE_BUCKETS: dict[tuple[str, str], deque] = {}


def _rate_limit_for_path(path: str, rate: int) -> tuple[int, str]:
    strict = (
        path.startswith(("/api/settings/test-connection", "/api/notifications/test", "/api/auth/", "/api/inbound/"))
        or "/quotes/refresh" in path
    )
    if strict:
        return max(1, rate // 10), "strict"
    return rate, "normal"


@app.middleware("http")
async def _rate_limit(request, call_next):
    """Optional simple in-memory rate limit (TRIPWISE_RATE_LIMIT_PER_MIN; 0 = off)."""
    try:
        rate = int(os.environ.get("TRIPWISE_RATE_LIMIT_PER_MIN", "0") or 0)
    except ValueError:
        rate = 0
    path = request.url.path
    if rate <= 0 or path == "/health":
        return await call_next(request)
    limit, bucket = _rate_limit_for_path(path, rate)
    host = request.client.host if request.client else "unknown"
    key = (host, bucket)
    now = time.monotonic()
    q = _RATE_BUCKETS.setdefault(key, deque())
    while q and now - q[0] >= 60:
        q.popleft()
    if len(q) >= limit:
        retry = max(1, int(60 - (now - q[0])))
        return JSONResponse(
            status_code=429, headers={"Retry-After": str(retry)},
            content={"error": {"code": "rate_limited", "message": "Too many requests. Please wait a moment.",
                               "details": {"retryAfterSec": retry}}},
        )
    q.append(now)
    return await call_next(request)


def _cors_origins() -> list[str]:
    return [o.strip() for o in os.environ.get("TRIPWISE_CORS_ORIGINS", "").split(",") if o.strip()]


@app.middleware("http")
async def _security_headers_and_cors(request, call_next):
    """Same-origin by default; explicit CORS allowlist via TRIPWISE_CORS_ORIGINS + security headers."""
    origin = request.headers.get("origin", "")
    allowed = _cors_origins()
    allow_origin = ""
    if origin and allowed:
        if "*" in allowed:
            allow_origin = "*"
        elif origin in allowed:
            allow_origin = origin
    if request.method == "OPTIONS" and allow_origin:
        return Response(status_code=204, headers={
            "Access-Control-Allow-Origin": allow_origin,
            "Access-Control-Allow-Methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
            "Access-Control-Allow-Headers": request.headers.get("access-control-request-headers", "Content-Type, Authorization"),
            "Vary": "Origin",
        })
    response = await call_next(request)
    if allow_origin:
        response.headers["Access-Control-Allow-Origin"] = allow_origin
        if allow_origin != "*":
            response.headers["Vary"] = "Origin"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(), geolocation=(self)")
    if os.environ.get("TRIPWISE_HTTPS", "").strip().lower() in ("1", "true", "yes", "on"):
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

# Serve static assets (logo image, etc.)
_static_dir = os.path.join(os.path.dirname(__file__), "static")
_sw_path = os.path.join(_static_dir, "sw.js")


@app.get("/sw.js")
async def service_worker():
    return FileResponse(_sw_path, media_type="application/javascript", headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"})
if os.path.isdir(_static_dir):
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")


@app.get("/api/config")
async def get_config():
    try:
        from services import jiuwenswarm_service
        gateway_ok = await jiuwenswarm_service.is_available()
    except Exception:
        gateway_ok = False
    try:
        from services import openjiuwen_service
        quick_ok = openjiuwen_service.model_key_configured()
    except Exception:
        quick_ok = False
    modes = {
        "jiuwenswarm": {"available": bool(gateway_ok)},
        "openjiuwen": {"available": bool(quick_ok)},
        "sample": {"available": True},
    }
    default_mode = "jiuwenswarm" if gateway_ok else ("openjiuwen" if quick_ok else "sample")
    return {
        "show_agent_timer": settings.show_agent_timer,
        "jiuwenswarm_mode": settings.default_jiuwenswarm_mode,
        "modes": modes,
        "default_server_mode": default_mode,
    }


@app.get("/api/geocode")
async def geocode(q: str = ""):
    """Same-origin geocoding proxy for weather, clocks and the hotel pin.

    Uses Open-Meteo's geocoding API (same provider as weather, no key, reliable
    CORS and rate limits). Falls back to the city part before a comma when the
    full query (e.g. a street address) has no match.
    """
    raw = q.strip()
    if not raw:
        return {"ok": False, "results": []}
    queries = [raw]
    head = raw.split(",")[0].strip()
    if head and head not in queries:
        queries.append(head)
    try:
        import httpx

        async with httpx.AsyncClient(timeout=8.0) as client:
            for query in queries:
                res = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": query, "count": 1, "language": "en", "format": "json"},
                )
                if res.status_code != 200:
                    continue
                results = []
                for item in res.json().get("results") or []:
                    try:
                        results.append({
                            "lat": float(item["latitude"]),
                            "lon": float(item["longitude"]),
                            "name": item.get("name", ""),
                        })
                    except (KeyError, TypeError, ValueError):
                        continue
                if results:
                    return {"ok": True, "results": results}
    except Exception:
        pass
    return {"ok": False, "results": []}


@app.get("/health")
async def health():
    """Minimal public health payload for hosting checks (no internal endpoints/keys leaked)."""
    return {"status": "ok"}


@app.get("/api/health/detail")
async def health_detail():
    return {
        "status": "ok",
        "claude_key_set": bool(settings.anthropic_api_key),
        "jiuwenswarm_ws": settings.jiuwenswarm_ws_url,
        "openjiuwen_model": settings.openjiuwen_model,
        "openjiuwen_base_url": settings.openjiuwen_base_url,
    }


@app.get("/s/{token}")
async def shared_trip(token: str):
    from fastapi.responses import HTMLResponse
    from services import share_service
    try:
        return HTMLResponse(share_service.render_shared(token))
    except Exception:
        return JSONResponse(status_code=404, content={"error": {"code": "not_found", "message": "Shared trip not found", "details": {}}})


@app.get("/")
async def index():
    html_path = os.path.join(_static_dir, "index.html")
    if os.path.exists(html_path):
        return FileResponse(html_path, media_type="text/html", headers={"Cache-Control": "no-store, max-age=0"})
    return {"message": "TripWise Python API — see /docs for Swagger UI"}


if __name__ == "__main__":
    import uvicorn
    import socket

    # Get local IP address
    hostname = socket.gethostname()
    try:
        local_ip = socket.gethostbyname(hostname)
    except:
        local_ip = "127.0.0.1"

    print("\n" + "="*60)
    print("🚀 TripWise Travel Planner Starting...")
    print("="*60)
    if settings.host in ("0.0.0.0", "::"):
        print(f"\n📍 Server accessible at:")
        print(f"   • Local:   http://localhost:{settings.port}")
        print(f"   • Network: http://{local_ip}:{settings.port}")
        print(f"\n💡 Open http://localhost:{settings.port} in your browser — "
              f"'{settings.host}' in the uvicorn log is the bind address, not a URL to open.")
    else:
        print(f"\n📍 Server accessible at:")
        print(f"   • Local:   http://localhost:{settings.port}")
    print("="*60 + "\n")

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
        reload_excludes=[".venv/*", "logs/*", ".idea/*", "**/__pycache__/*"],
    )
