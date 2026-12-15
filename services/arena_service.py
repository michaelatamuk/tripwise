"""Plan Arena — live Quick Planning vs Deep Planning comparison for the current trip.

Runs the same itinerary-planning brief for the selected trip through both
configured engines (openJiuwen Native for Quick, local JiuwenSwarm gateway for
Deep), parses what each engine actually returned, and reports real timing,
reported token usage, checks and result previews. If an engine is not
configured/reachable, it is reported as unavailable — no fixture data is
substituted.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from datetime import date
from typing import Any, AsyncIterator

from config import settings
from services import clock, eval_service, openjiuwen_service, patch_engine, store
from services.errors import PatchError, TripWiseError
from services.jiuwenswarm_service import resolve_mode, stream_jiuwenswarm
from utils.json_parser import extract_json
from utils.prompts import build_system_prompt

ARENA_TASK = "itinerary"


class ArenaEngineError(RuntimeError):
    def __init__(self, code: str, message: str, *, unavailable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.unavailable = unavailable


def _arena_timeout() -> int:
    try:
        return max(30, int(os.environ.get("TRIPWISE_ARENA_TIMEOUT", "300") or 300))
    except ValueError:
        return 300


def _sse(obj: dict[str, Any]) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


def _currency_code(state: dict[str, Any]) -> str:
    raw = str((state.get("budget") or {}).get("currency") or state.get("currency") or "USD")
    m = re.match(r"([A-Za-z]{3})", raw)
    return (m.group(1) if m else "USD").upper()


def _trip_days(state: dict[str, Any]) -> int:
    try:
        d_from = date.fromisoformat(str(state.get("dateFrom")))
        d_to = date.fromisoformat(str(state.get("dateTo")))
        return max(1, (d_to - d_from).days + 1)
    except Exception:
        days = (state.get("itinerary") or {}).get("days") or []
        return max(1, len(days))


def _budget_total(state: dict[str, Any]) -> float | None:
    raw = (state.get("budget") or {}).get("total")
    try:
        val = float(raw)
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None


def _destination_name(state: dict[str, Any]) -> str:
    dest = str(state.get("destination") or "").strip()
    if dest:
        return dest.title() if dest.islower() else dest
    return str(state.get("title") or "your destination").strip() or "your destination"


def _build_live_prompt(state: dict[str, Any], language: str = "en") -> tuple[str, str]:
    dest = _destination_name(state)
    currency = _currency_code(state)
    num_days = _trip_days(state)
    system_prompt = build_system_prompt(
        task=ARENA_TASK,
        currency=currency,
        dest_name=dest,
        num_days=num_days,
        allow_web_search=False,
        language=language or "en",
    )
    selections = state.get("selections") or {}
    brief = {
        "origin": state.get("origin") or "",
        "destination": dest,
        "dates": {"from": state.get("dateFrom"), "to": state.get("dateTo"), "days": num_days},
        "travelers": state.get("travelers") or {},
        "budget": {"total": _budget_total(state), "currency": currency},
        "preferences": state.get("preferences") or {},
        "flights": selections.get("flight") or {},
        "hotel": selections.get("hotel") or {},
        "car": selections.get("car") or {},
        "attractions": selections.get("attractions") or [],
        "locks": state.get("locks") or {},
    }
    user_message = (
        "Create a detailed day-by-day itinerary for this trip. Respect the budget, dates, "
        "travelers, preferences and locked selections, and stay in the destination. "
        "Use this trip brief (JSON):\n" + json.dumps(brief, ensure_ascii=False)
        + "\nReturn only the JSON itinerary object."
    )
    return system_prompt, user_message


def _classified_quick_error(exc: Exception) -> tuple[str, str]:
    code = getattr(exc, "code", "") or ""
    msg = str(exc) or type(exc).__name__
    low = msg.lower()
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)) or "timed out" in low or "timeout" in low:
        return "planning_timeout", msg
    if "no model api key" in low or "no api key" in low or "missing key" in low:
        return "missing_key", msg
    if code:
        return code, msg
    if any(k in low for k in ("api key", "unauthorized", "authentication", "invalid x-api-key", "401", "403")):
        return "bad_key", msg
    if any(k in low for k in ("rate limit", "too many requests", "quota", "429")):
        return "rate_limited", msg
    if any(k in low for k in ("connect", "network", "dns", "name or service", "no route")):
        return "network_error", msg
    return "provider_error", msg


async def _quick_completion(system_prompt: str, user_message: str) -> dict[str, Any]:
    """Real Quick Planning call (openJiuwen Native / lite direct model)."""
    api_key = ""
    try:
        api_key = openjiuwen_service._resolve_api_key()
    except Exception:
        api_key = ""
    if not api_key:
        raise ArenaEngineError(
            "missing_key",
            "Quick Planning has no model API key. Open Settings → Quick Planning and add a model API key.",
            unavailable=True,
        )
    model = "model"
    try:
        model, _ = openjiuwen_service._resolve_model_config()
    except Exception:
        pass
    text = await openjiuwen_service.call_openjiuwen(system_prompt, user_message, ARENA_TASK)
    return {
        "text": text or "",
        "tokensIn": None,
        "tokensOut": None,
        "totalTokens": None,
        "costUsd": None,
        "toolCalls": 0,
        "model": model,
        "engine": "openJiuwen Native",
    }


def _merge_usage(acc: dict[str, Any], payload: Any) -> None:
    """Capture usage metadata if the gateway/model reports it (never invented)."""
    if isinstance(payload, dict):
        for key, dest in (
            ("input_tokens", "in"), ("prompt_tokens", "in"), ("tokens_in", "in"),
            ("output_tokens", "out"), ("completion_tokens", "out"), ("tokens_out", "out"),
            ("total_tokens", "total"), ("tokens_total", "total"),
            ("cost_usd", "cost"), ("costUsd", "cost"),
        ):
            val = payload.get(key)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                acc[dest] = val
        for value in payload.values():
            if isinstance(value, (dict, list)):
                _merge_usage(acc, value)
    elif isinstance(payload, list):
        for item in payload:
            _merge_usage(acc, item)


async def _deep_completion(system_prompt: str, user_message: str) -> dict[str, Any]:
    """Real Deep Planning call through the local JiuwenSwarm gateway."""
    usage: dict[str, Any] = {}
    tool_calls = 0
    final_text: str | None = None
    error_event: dict[str, Any] | None = None

    async for evt in stream_jiuwenswarm(
        system_prompt, user_message, ARENA_TASK, settings.default_jiuwenswarm_mode
    ):
        if not isinstance(evt, dict):
            continue
        typ = evt.get("_type")
        if typ == "done":
            final_text = str(evt.get("data") or "")
            break
        if typ == "error":
            error_event = evt
            break
        event_name = evt.get("event") or ""
        payload = evt.get("payload") or {}
        if event_name in ("chat.tool_call", "chat.tool_result"):
            if event_name == "chat.tool_call":
                tool_calls += 1
        if event_name in ("chat.usage_metadata", "context.usage", "chat.final"):
            _merge_usage(usage, payload)

    if error_event is not None:
        code = str(error_event.get("code") or "provider_error")
        message = str(error_event.get("message") or "Deep Planning failed")
        if "queue is full" in message.lower():
            code = "gateway_busy"
        raise ArenaEngineError(code, message, unavailable=(code == "gateway_unavailable"))
    if final_text is None or not final_text.strip():
        raise ArenaEngineError("provider_error", "Deep Planning returned an empty response.")

    tokens_in = usage.get("in")
    tokens_out = usage.get("out")
    total = usage.get("total")
    if total is None and (tokens_in is not None or tokens_out is not None):
        total = (tokens_in or 0) + (tokens_out or 0)
    return {
        "text": final_text,
        "tokensIn": tokens_in,
        "tokensOut": tokens_out,
        "totalTokens": total,
        "costUsd": usage.get("cost"),
        "toolCalls": tool_calls,
        "model": resolve_mode(settings.default_jiuwenswarm_mode),
        "engine": "JiuwenSwarm",
    }


def _plan_cost(parsed: dict[str, Any]) -> float | None:
    raw = parsed.get("totalEstimatedCost")
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return round(float(raw), 2)
    breakdown = parsed.get("budgetBreakdown")
    if isinstance(breakdown, dict):
        nums = [float(v) for v in breakdown.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if nums:
            return round(sum(nums), 2)
    return None


def _evaluate_engine(raw: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    text = raw.get("text") or ""
    parsed = extract_json(text)
    ok_parse = isinstance(parsed, dict) and isinstance(parsed.get("days"), list) and len(parsed["days"]) > 0
    days_list = parsed.get("days") if ok_parse else []
    actual_days = len(days_list) if ok_parse else 0
    expected_days = _trip_days(state)
    budget_total = _budget_total(state)
    cost = _plan_cost(parsed) if ok_parse else None

    checks: list[dict[str, Any]] = [{"key": "validJson", "passed": bool(ok_parse)}]
    checks.append({
        "key": "coversDays",
        "passed": bool(ok_parse and actual_days >= expected_days),
        "actual": actual_days,
        "expected": expected_days,
    })
    if budget_total is not None:
        checks.append({
            "key": "withinBudget",
            "passed": bool(ok_parse and cost is not None and cost <= budget_total),
            "cost": cost,
            "budget": budget_total,
        })
    constraints = {c["key"]: c["passed"] for c in checks}

    preview: dict[str, Any]
    if ok_parse:
        days_preview = []
        for di, day in enumerate(days_list[:10]):
            if not isinstance(day, dict):
                day = {}
            items = day.get("items") if isinstance(day.get("items"), list) else []
            activities = []
            for it in items:
                if isinstance(it, dict):
                    name = str(it.get("activity") or it.get("name") or it.get("title") or "").strip()
                    if name:
                        activities.append(name[:120])
                if len(activities) >= 4:
                    break
            days_preview.append({
                "day": day.get("day", di + 1),
                "title": str(day.get("title") or "")[:140],
                "items": activities,
                "itemCount": len(items),
            })
        preview = {
            "parsed": True,
            "title": str(parsed.get("title") or "")[:160],
            "summary": str(parsed.get("summary") or "")[:500],
            "totalEstimatedCost": cost,
            "days": days_preview,
        }
    else:
        preview = {
            "parsed": False,
            "parseError": "The engine answered, but not with an itinerary JSON object.",
            "snippet": text[:300],
        }

    return {
        "status": "ok",
        "elapsedMs": int(raw.get("elapsedMs") or 0),
        "tokens": raw.get("totalTokens"),
        "tokensIn": raw.get("tokensIn"),
        "tokensOut": raw.get("tokensOut"),
        "tokensReported": raw.get("totalTokens") is not None or raw.get("tokensIn") is not None or raw.get("tokensOut") is not None,
        "costUsd": raw.get("costUsd"),
        "costReported": raw.get("costUsd") is not None,
        "toolCalls": int(raw.get("toolCalls") or 0),
        "engine": raw.get("engine") or "",
        "model": raw.get("model") or "",
        "checks": checks,
        "constraintsMet": constraints,
        "result": preview,
        "code": None,
        "message": None,
    }


async def _run_engine(kind: str, system_prompt: str, user_message: str, state: dict[str, Any]) -> dict[str, Any]:
    started = time.monotonic()
    timeout = _arena_timeout()
    try:
        if kind == "quick":
            raw = await asyncio.wait_for(_quick_completion(system_prompt, user_message), timeout=timeout)
        else:
            raw = await asyncio.wait_for(_deep_completion(system_prompt, user_message), timeout=timeout)
        raw["elapsedMs"] = int((time.monotonic() - started) * 1000)
        return _evaluate_engine(raw, state)
    except asyncio.TimeoutError:
        elapsed = int((time.monotonic() - started) * 1000)
        return _failed_engine(
            kind, elapsed, "planning_timeout",
            f"{'Quick' if kind == 'quick' else 'Deep'} Planning timed out after {timeout}s.",
            unavailable=False,
        )
    except ArenaEngineError as exc:
        elapsed = int((time.monotonic() - started) * 1000)
        return _failed_engine(kind, elapsed, exc.code, exc.message, unavailable=exc.unavailable)
    except Exception as exc:  # noqa: BLE001
        elapsed = int((time.monotonic() - started) * 1000)
        if kind == "quick":
            code, message = _classified_quick_error(exc)
            unavailable = code == "missing_key"
        else:
            code = "provider_error"
            message = str(exc) or "Deep Planning failed"
            unavailable = code == "gateway_unavailable"
        return _failed_engine(kind, elapsed, code, message, unavailable=unavailable)


def _failed_engine(kind: str, elapsed_ms: int, code: str, message: str, *, unavailable: bool) -> dict[str, Any]:
    return {
        "status": "unavailable" if unavailable else "error",
        "elapsedMs": elapsed_ms,
        "tokens": None,
        "tokensIn": None,
        "tokensOut": None,
        "tokensReported": False,
        "costUsd": None,
        "costReported": False,
        "toolCalls": 0,
        "engine": "openJiuwen Native" if kind == "quick" else "JiuwenSwarm",
        "model": "",
        "checks": [],
        "constraintsMet": {},
        "result": None,
        "code": code,
        "message": message,
    }


def _score_entry(res: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": res.get("status") or "error",
        "elapsedMs": res.get("elapsedMs"),
        "tokens": res.get("tokens"),
        "tokensReported": bool(res.get("tokensReported")),
        "costUsd": res.get("costUsd"),
        "costReported": bool(res.get("costReported")),
        "toolCalls": res.get("toolCalls") or 0,
        "engine": res.get("engine") or "",
        "model": res.get("model") or "",
        "checks": res.get("checks") or [],
        "constraintsMet": res.get("constraintsMet") or {},
        "code": res.get("code"),
        "error": res.get("message") if res.get("status") != "ok" else None,
    }


def _verdict(quick: dict[str, Any], deep: dict[str, Any]) -> tuple[dict[str, Any], str]:
    def _met(entry: dict[str, Any]) -> int:
        return sum(1 for v in (entry.get("constraintsMet") or {}).values() if v)

    q_ok = quick.get("status") == "ok"
    d_ok = deep.get("status") == "ok"
    total = 0
    for entry in (quick, deep):
        if entry.get("status") == "ok":
            total = max(total, len(entry.get("checks") or []))
    q_met, d_met = _met(quick), _met(deep)
    if q_ok and d_ok:
        if d_met > q_met:
            kind = "deep_more"
            text = f"Deep Planning passed more checks on this trip ({d_met}/{total} vs {q_met}/{total})."
        elif q_met > d_met:
            kind = "quick_more"
            text = f"Quick Planning passed more checks on this trip ({q_met}/{total} vs {d_met}/{total})."
        else:
            kind = "tie"
            text = f"Both engines passed the same number of checks on this trip ({q_met}/{total} vs {d_met}/{total})."
    elif q_ok:
        kind = "only_quick"
        text = "Deep Planning could not run, so only Quick Planning's real result is shown."
    elif d_ok:
        kind = "only_deep"
        text = "Quick Planning could not run, so only Deep Planning's real result is shown."
    else:
        kind = "none"
        text = "Neither engine could complete this run. See the messages above."
    return {
        "kind": kind,
        "quickMet": q_met if q_ok else None,
        "deepMet": d_met if d_ok else None,
        "total": total,
    }, text


async def stream_arena(trip_id: str | None = None, language: str = "en") -> AsyncIterator[str]:
    store.init_db()
    if not trip_id:
        raise TripWiseError("Body must include tripId", code="invalid_schema", status_code=422)
    state = store.get_trip_state(trip_id)
    system_prompt, user_message = _build_live_prompt(state, language)
    ev = 0

    def evt(typ: str, **kw: Any) -> str:
        nonlocal ev
        ev += 1
        return _sse({"type": typ, "eventId": f"e{ev}", "ts": clock.iso(), **kw})

    yield evt("step", key="quick", name="Quick Planning (live)", status="running")
    yield evt("step", key="deep", name="Deep Planning · JiuwenSwarm (live)", status="running")
    await asyncio.sleep(0)

    tasks = {
        asyncio.create_task(_run_engine("quick", system_prompt, user_message, state)): "quick",
        asyncio.create_task(_run_engine("deep", system_prompt, user_message, state)): "deep",
    }
    results: dict[str, dict[str, Any]] = {}
    pending = set(tasks)
    try:
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                key = tasks[task]
                try:
                    res = task.result()
                except Exception as exc:  # noqa: BLE001
                    res = _failed_engine(key, 0, "provider_error", str(exc) or "Engine failed", unavailable=False)
                results[key] = res
                status = "done" if res.get("status") == "ok" else "error"
                yield evt(
                    "step", key=key,
                    name=("Quick Planning (live)" if key == "quick" else "Deep Planning · JiuwenSwarm (live)"),
                    status=status,
                    elapsedMs=res.get("elapsedMs") or 0,
                    engineStatus=res.get("status") or "error",
                )
    finally:
        leftover = [task for task in tasks if not task.done()]
        for task in leftover:
            task.cancel()
        if leftover:
            try:
                await asyncio.gather(*leftover, return_exceptions=True)
            except BaseException:
                pass

    quick = results.get("quick") or _failed_engine("quick", 0, "provider_error", "Quick Planning did not run.", unavailable=False)
    deep = results.get("deep") or _failed_engine("deep", 0, "provider_error", "Deep Planning did not run.", unavailable=False)
    q_score, d_score = _score_entry(quick), _score_entry(deep)
    verdict, verdict_text = _verdict(quick, deep)

    # Record real completed runs for the Evals strip (never record unavailable/failed runs).
    for mode, res in (("quick", quick), ("deep", deep)):
        if res.get("status") == "ok":
            try:
                eval_service.record_run(
                    trip_id=trip_id, mode=mode, source="live",
                    agents=[res.get("engine") or mode],
                    tools_count=int(res.get("toolCalls") or 0),
                    elapsed_ms=int(res.get("elapsedMs") or 0),
                    tokens_in=res.get("tokensIn"),
                    tokens_out=res.get("tokensOut"),
                    cost_usd=res.get("costUsd"),
                    critic_revisions=0,
                    json_valid=any(c.get("key") == "validJson" and c.get("passed") for c in (res.get("checks") or [])),
                    constraints_met=res.get("constraintsMet") or {},
                )
            except Exception:
                pass

    workflow = [
        {
            "stepId": "live-quick", "agentId": "quick_engine",
            "agentName": "Quick Planning", "role": "engine",
            "status": "done" if quick.get("status") == "ok" else "error",
            "summary": (
                f"{quick.get('engine') or 'Quick Planning'} · {quick.get('model') or ''} · {quick.get('elapsedMs') or 0} ms"
                if quick.get("status") == "ok" else ("Unavailable" if quick.get("status") == "unavailable" else "Failed")
            ),
            "elapsedMs": quick.get("elapsedMs") or 0,
        },
        {
            "stepId": "live-deep", "agentId": "deep_engine",
            "agentName": "Deep Planning", "role": "engine",
            "status": "done" if deep.get("status") == "ok" else "error",
            "summary": (
                f"{deep.get('engine') or 'JiuwenSwarm'} · {deep.get('model') or ''} · {deep.get('elapsedMs') or 0} ms"
                if deep.get("status") == "ok" else ("Unavailable" if deep.get("status") == "unavailable" else "Failed")
            ),
            "elapsedMs": deep.get("elapsedMs") or 0,
        },
    ]

    arena = {
        "source": "live",
        "live": True,
        "label": "Live run on this trip",
        "tripId": trip_id,
        "tripTitle": _destination_name(state),
        "generatedAt": clock.iso(),
        "scorecard": {"quick": q_score, "deep": d_score},
        "results": {"quick": quick.get("result"), "deep": deep.get("result")},
        "errors": {
            "quick": ({"code": quick.get("code"), "message": quick.get("message"), "status": quick.get("status")} if quick.get("status") != "ok" else None),
            "deep": ({"code": deep.get("code"), "message": deep.get("message"), "status": deep.get("status")} if deep.get("status") != "ok" else None),
        },
        "verdict": verdict,
        "deepWin": verdict_text,
        "workflow": workflow,
        "runs": [
            {"id": f"live-{mode}", "mode": mode, "source": "live", "elapsedMs": res.get("elapsedMs") or 0}
            for mode, res in (("quick", quick), ("deep", deep))
            if res.get("status") == "ok"
        ],
    }
    yield evt("arena", **arena)
    yield evt("done", status="arena_ready")


def merge_arena(trip_id: str, pick_by_day: dict[str, Any], base_run_id: str | None = None,
                base_revision_seq: int | None = None, legacy_snapshot: dict | None = None) -> dict[str, Any]:
    """Legacy helper kept for API compatibility: applies the demo Day-2 schedule fix."""
    if not isinstance(pick_by_day, dict):
        raise TripWiseError("pickByDay must be an object", code="invalid_schema", status_code=422)
    state = store.get_trip_state(trip_id)
    ops: list[dict[str, Any]] = []
    applied_days: list[str] = []
    for key, pick in pick_by_day.items():
        try:
            di = int(key)
        except Exception:
            continue
        source = pick.get("source") if isinstance(pick, dict) else str(pick)
        if di == 1 and source == "deep":
            items = {i.get("id"): i for i in (state.get("itinerary", {}).get("days", [{}] * 2)[1].get("items") or [])}
            if "d2-park" in items and not (items["d2-park"].get("time") == "12:00" and items["d2-park"].get("endTime") == "13:30"):
                ops.extend([
                    {"op": "update_item", "dayIndex": 1, "itemId": "d2-park", "fields": {"time": "12:00", "endTime": "13:30", "durationMin": 90}},
                    {"op": "update_item", "dayIndex": 1, "itemId": "d2-lunch", "fields": {"time": "14:00", "endTime": "15:00", "durationMin": 60}},
                    {"op": "update_item", "dayIndex": 1, "itemId": "d2-beach", "fields": {"time": "16:00", "endTime": "18:00", "durationMin": 120}},
                ])
                applied_days.append("1:deep")
    if not ops:
        raise PatchError("No mergeable differences for the selected days", code="noop")
    patch = {
        "id": "arena-merge", "tripId": trip_id, "label": "Merge Plan Arena days",
        "source": "scenario", "ops": ops,
        "changes": [{"kind": "day", "before": "Quick schedule (conflict)", "after": "Deep schedule merged (Day 2 fixed)"}],
        "summary": "Merge Deep Planning fix for Day 2",
    }
    res = patch_engine.apply_patch(trip_id, patch, base_revision_seq=base_revision_seq, legacy_snapshot=legacy_snapshot)
    res["appliedDays"] = applied_days
    res["baseRunId"] = base_run_id
    return res
