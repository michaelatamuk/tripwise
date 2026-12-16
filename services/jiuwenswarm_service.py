import asyncio
import json
import time
import uuid
from typing import AsyncGenerator

import websockets

from config import settings

_AVAIL_CACHE: dict[str, object] = {"at": 0.0, "value": False, "url": ""}


async def is_available(force: bool = False) -> bool:
    """Short, cached reachability probe for the local JiuwenSwarm gateway."""
    now = time.monotonic()
    url = str(settings.jiuwenswarm_ws_url or "")
    try:
        if (not force and _AVAIL_CACHE.get("url") == url
                and now - float(_AVAIL_CACHE.get("at") or 0.0) < 15.0):
            return bool(_AVAIL_CACHE.get("value"))
    except Exception:
        pass
    ok = False
    try:
        async with websockets.connect(url, open_timeout=0.6, close_timeout=0.15, max_size=None):
            ok = True
    except Exception:
        ok = False
    _AVAIL_CACHE.update({"at": now, "value": ok, "url": url})
    return ok

# Current JiuwenSwarm gates *.plan modes behind an interactive plan-approval
# interrupt (chat.ask_user_question) and returns an empty chat.final until a
# human approves the plan. TripWise is a one-shot headless client, so map
# approval-gated plan modes to their autonomous equivalents.
MODE_ALIASES = {
    "agent.plan": "agent",
    "code.plan": "code.normal",
    "team.plan": "team",
}


def resolve_mode(mode: str | None) -> str:
    """Return a one-shot-safe JiuwenSwarm mode for the requested/configured mode."""
    requested = (mode or settings.default_jiuwenswarm_mode or "agent").strip()
    return MODE_ALIASES.get(requested, requested)


async def stream_jiuwenswarm(
        system_prompt: str, user_message: str, task: str, mode: str | None = None
) -> AsyncGenerator[dict, None]:
    """
    Connect to JiuwenSwarm WebSocket and yield SSE-style event dicts.
    Status events: {event, payload}
    Terminal event: {_type: "done", data: str} or {_type: "error", message: str}

    Each call opens its own WebSocket connection with a unique wire request id,
    but reuses ONE stable session id for the whole planning flow.
    """
    full_content = f"[Task: {task}]\n\n{system_prompt}\n\n---\n\n{user_message}"
    # One stable session for the whole flow — later steps reuse the context of
    # earlier ones. Parallelism comes from team mode, not parallel pages.
    session_id = settings.jiuwenswarm_session_id

    print(f"\n[Tripewise - JiuwenSwarm] ── task={task!r}  session={session_id}")
    print(f"[Tripewise - JiuwenSwarm] Connecting to {settings.jiuwenswarm_ws_url} ...")

    try:
        async with websockets.connect(settings.jiuwenswarm_ws_url) as ws:
            print(f"[Tripewise ✅ JiuwenSwarm]: Connected")

            requested_mode = (mode or settings.default_jiuwenswarm_mode).strip()
            effective_mode = resolve_mode(requested_mode)
            if effective_mode != requested_mode:
                print(
                    f"[Tripewise - JiuwenSwarm] Mode {requested_mode!r} requires interactive plan approval; "
                    f"using {effective_mode!r}"
                )
            # Unique id per request (concurrent pages must not share one).
            request_id = uuid.uuid4().hex
            msg_out = {
                "type": "req",
                "id": request_id,
                "method": "chat.send",
                "params": {"session_id": session_id, "content": full_content, "mode": effective_mode},
            }
            await ws.send(json.dumps(msg_out))
            print(
                f"[Tripewise → JiuwenSwarm]: Sent chat.send task={task!r} mode={effective_mode!r} "
                f"session={session_id} ({len(full_content)} chars)"
            )

            chunks = []
            msg_count = 0
            pending_question: str | None = None

            # --- SCOPE FIX: Define these before the function that uses them ---
            delta_buf: list[str] = []  # aggregates chat.delta text for a single flushed print
            delta_raw_bytes = 0
            delta_start_num = 0  # Added to track message range

            deadline = asyncio.get_event_loop().time() + settings.ws_timeout

            verbose = settings.verbose_logs

            def _flush_deltas():
                """Print one summary line for buffered chat.delta chunks, then clear."""
                nonlocal delta_raw_bytes, delta_start_num
                if not delta_buf:
                    return

                agg = "".join(delta_buf)
                if verbose:
                    # Format message range: e.g., #59-87 or just #59 if only one message
                    msg_range = f"#{delta_start_num}-{msg_count}" if delta_start_num != msg_count else f"#{msg_count}"
                    print(
                        f"[Tripewise ← JiuwenSwarm]: Received messages {msg_range} (total {delta_raw_bytes} bytes) "
                        f"evt='chat.delta' x{len(delta_buf)} → {agg!r}"
                    )
                else:
                    print(
                        f"[Tripewise ← JiuwenSwarm]: Answer stream chat.delta x{len(delta_buf)} "
                        f"({len(agg)} chars)"
                    )

                delta_buf.clear()
                delta_raw_bytes = 0
                delta_start_num = 0

            while True:
                remaining = deadline - asyncio.get_event_loop().time()

                if remaining <= 0:
                    _flush_deltas()
                    print(f"[Tripewise ⏱ JiuwenSwarm]: Deadline reached. chunks={len(chunks)}")
                    yield {"_type": "error", "code": "planning_timeout", "message": f"JiuwenSwarm timeout after {settings.ws_timeout}s"}
                    return

                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=remaining)
                except asyncio.TimeoutError:
                    _flush_deltas()
                    print(f"[Tripewise ⏱ JiuwenSwarm]: asyncio.wait_for timed out. chunks={len(chunks)}")
                    yield {"_type": "error", "code": "planning_timeout", "message": f"JiuwenSwarm timeout after {settings.ws_timeout}s"}
                    return

                msg_count += 1

                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    _flush_deltas()
                    print(
                        f"[Tripewise ? JiuwenSwarm]: Non-JSON message #{msg_count} ({len(raw)} bytes), appending as raw text chunk")
                    chunks.append(raw)
                    continue

                evt = msg.get("event") or msg.get("type") or ""
                payload = msg.get("payload") or {}

                # --- content extraction (use is not None so empty string is preserved) ---
                content: str | None = None
                for src, key in [
                    (payload, "content"),
                    (payload, "text"),
                    (msg, "content"),
                    (msg, "text"),
                ]:
                    val = src.get(key)
                    if val is not None:
                        content = val
                        break

                if evt == "chat.delta":
                    # Accumulate silently; print only when the delta run ends
                    if not delta_buf:
                        delta_start_num = msg_count
                    delta_buf.append(content or "")
                    delta_raw_bytes += len(raw)
                else:
                    # Non-delta event — flush any pending delta run first, then log it
                    # (full raw events only when VERBOSE_LOGS is enabled).
                    _flush_deltas()
                    if verbose:
                        preview = raw[:300] + ("..." if len(raw) > 300 else "")
                        print(f"[Tripewise ← JiuwenSwarm]: Received message #{msg_count} ({len(raw)} bytes) evt={evt!r} {preview}")
                    elif evt in {"chat.tool_call", "chat.tool_result", "chat.ask_user_question", "chat.error", "chat.final"}:
                        extra = ""
                        if evt == "chat.tool_call":
                            extra = f" tool={(payload.get('tool_call') or {}).get('name', '?')}"
                        elif evt == "chat.tool_result":
                            extra = f" tool={payload.get('tool_name', '?')}"
                        print(f"[Tripewise ← JiuwenSwarm]: evt={evt!r}{extra} ({len(raw)} bytes)")

                # Forward status event to frontend
                yield {"event": evt, "payload": payload}

                if evt == "chat.delta" and content:
                    chunks.append(content)

                if evt == "chat.ask_user_question":
                    questions = payload.get("questions") or []
                    first = questions[0] if questions and isinstance(questions[0], dict) else {}
                    pending_question = (first.get("question") or payload.get("question") or "").strip()

                if evt == "chat.error":
                    _flush_deltas()
                    err_msg = (
                        payload.get("message")
                        or payload.get("error")
                        or content
                        or "JiuwenSwarm returned an error"
                    )
                    print(f"[Tripewise ❌ JiuwenSwarm]: chat.error: {str(err_msg)[:300]}")
                    yield {"_type": "error", "message": str(err_msg)}
                    return

                # Terminal: final answer
                if evt == "chat.final":
                    _flush_deltas()
                    accumulated = "".join(chunks)
                    final_data = accumulated if accumulated else (content or "")
                    if not final_data:
                        if pending_question:
                            err_msg = (
                                "JiuwenSwarm requested interactive plan approval and returned no "
                                "answer. Use a non-plan mode (Agent or Performance)."
                            )
                        else:
                            err_msg = "JiuwenSwarm returned an empty response."
                        print(
                            f"[Tripewise ⚠️ JiuwenSwarm]: {err_msg} "
                            f"Full msg dump: {json.dumps(msg)[:1000]}"
                        )
                        yield {"_type": "error", "message": err_msg}
                        return
                    yield {"_type": "done", "data": final_data}
                    return

                # Other terminal signals
                terminal = {"agent.done", "done", "complete", "result"}
                is_terminal = evt in terminal or msg.get("done") or payload.get("done")
                if is_terminal:
                    _flush_deltas()
                    accumulated = "".join(chunks)
                    final_data = accumulated or content or raw
                    print(
                        f"[Tripewise ✅ JiuwenSwarm]: Terminal event {evt!r}. Final data ({len(final_data)} chars)")
                    yield {"_type": "done", "data": final_data}
                    return

    except Exception as exc:
        print(f"[Tripewise ❌ JiuwenSwarm]: Exception: {type(exc).__name__}: {exc}")
        msg = str(exc) or type(exc).__name__
        low = msg.lower()
        if isinstance(exc, OSError) or any(k in low for k in (
            "connect call failed", "connection refused", "failed to connect",
            "getaddrinfo", "name or service not known", "no route to host",
            "invalid uri", "ws://", "wss://",
        )):
            yield {
                "_type": "error",
                "code": "gateway_unavailable",
                "message": "Deep Planning needs a local JiuwenSwarm gateway, and it is not reachable right now. Choose Quick Planning (with a model API key) or Instant Preview in Settings, or start the gateway.",
            }
        else:
            yield {"_type": "error", "message": msg}
