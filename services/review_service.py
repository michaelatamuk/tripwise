"""Trip Review Board — deterministic lanes, SSE workflow, safe fixes via Patch Engine (Phase C1)."""
from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, AsyncIterator

from services import checker, clock, evidence, patch_engine, store
from services.errors import PatchError, TripWiseError

LANES = ["budget", "logistics", "weather", "fit", "evidence"]
FIXTURE_NARRATIVES = Path(__file__).resolve().parent / "fixtures" / "review_narratives.json"


def _sample_narratives() -> dict[str, str]:
    try:
        return json.loads(FIXTURE_NARRATIVES.read_text(encoding="utf-8"))
    except Exception:
        return {
            "budget": "Review the budget and city tax before booking.",
            "logistics": "Check timing, travel buffers and opening hours.",
            "weather": "Weather risk — consider an indoor alternative.",
            "fit": "Check walking pace and dietary preferences.",
            "evidence": "Some prices are estimates, not live quotes.",
        }


def _summary_narratives(lanes: dict[str, list[dict[str, Any]]]) -> dict[str, str]:
    """Destination-aware lane summaries derived from THIS trip's findings (no bundled Barcelona text)."""
    def top(lane: str, empty: str) -> str:
        items = lanes.get(lane) or []
        if not items:
            return empty
        title = str(items[0].get("title") or "")
        return f"{title} (+{len(items) - 1} more)" if len(items) > 1 else title

    evidence_note = next((str(f.get("detail")) for f in (lanes.get("evidence") or []) if f.get("detail")), "")
    return {
        "budget": top("budget", "No budget problems found in the plan estimate."),
        "logistics": top("logistics", "No timing or opening-hours conflicts found."),
        "weather": top("weather", "No weather risk found in the current plan snapshot."),
        "fit": top("fit", "No walking-pace or preference conflicts found."),
        "evidence": evidence_note or "Prices are estimates, not live quotes.",
    }


def _narratives(state: dict[str, Any], lanes: dict[str, list[dict[str, Any]]], is_sample: bool) -> dict[str, str]:
    if is_sample:
        return _sample_narratives()
    return _summary_narratives(lanes)


def _item_location(state: dict[str, Any], item_id: str) -> tuple[int | None, dict[str, Any] | None]:
    for di, day in enumerate((state.get("itinerary") or {}).get("days") or []):
        for item in day.get("items") or []:
            if item.get("id") == item_id:
                return di, item
    return None, None


def _mark_locked_findings(state: dict[str, Any], findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    locks = state.get("locks") or {}
    locked_items = set(locks.get("items") or [])
    locked_days = set(locks.get("days") or [])
    out = []
    for f in findings:
        f = dict(f)
        if f.get("fixable") and f.get("fixPatch"):
            reason = None
            for op in f["fixPatch"].get("ops") or []:
                name = op.get("op")
                if name in ("swap_hotel", "update_hotel") and locks.get("hotel"):
                    reason = "Hotel is locked"
                    break
                if name in ("swap_flight", "update_flight") and locks.get("flights"):
                    reason = "Flights are locked"
                    break
                if name in ("swap_car", "update_car") and locks.get("car"):
                    reason = "Car rental is locked"
                    break
                if name in ("update_item", "remove_item", "move_item"):
                    item_id = op.get("itemId")
                    di = op.get("dayIndex")
                    if di is None and item_id:
                        di, _ = _item_location(state, item_id)
                    if di is not None and di in locked_days:
                        reason = f"Day {di + 1} is locked"
                        break
                    _, item = _item_location(state, item_id) if item_id else (None, None)
                    if item and (item.get("locked") or item_id in locked_items):
                        reason = f"Item '{item.get('activity', item_id)}' is locked"
                        break
            if reason:
                f["fixable"] = False
                f["disabledReason"] = reason
        out.append(f)
    return out


def build_review(state: dict[str, Any], mode: str | None = None) -> dict[str, Any]:
    findings = checker.run_checks(state)
    findings = _mark_locked_findings(state, findings)
    lanes: dict[str, list[dict[str, Any]]] = {lane: [] for lane in LANES}
    for f in findings:
        lanes.setdefault(f.get("lane", "evidence"), []).append(f)
    is_sample = mode == "sample" or evidence.is_sample_state(state)
    narratives = _narratives(state, lanes, is_sample)
    return {
        "lanes": lanes,
        "findings": findings,
        "narratives": {lane: narratives.get(lane, "") for lane in LANES},
        "scoreBefore": checker.score_findings(findings),
        "applyableCount": sum(1 for f in findings if f.get("fixable") and f.get("fixPatch")),
        "source": ("Local checks · sample review (no AI)" if is_sample
                   else "Local checks on this trip"),
        "reviewMode": "sample" if is_sample else "trip",
    }


def _sse(obj: dict[str, Any]) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def stream_review(trip_id: str, mode: str | None = None, language: str = "en") -> AsyncIterator[str]:
    store.init_db()
    state = store.get_trip_state(trip_id)
    review = build_review(state, mode=mode)
    ev = 0

    def evt(typ: str, **kw: Any) -> str:
        nonlocal ev
        ev += 1
        return _sse({"type": typ, "eventId": f"e{ev}", "ts": clock.iso(), **kw})

    yield evt("step", name="Running deterministic checks", status="running")
    await asyncio.sleep(0.01)
    yield evt("step", name="Running deterministic checks", status="done")
    yield evt("step", name="Reviewer agents: budget, logistics, weather, fit, evidence", status="running")
    # Deterministic visible workflow (Critic/parallel reviewers)
    agents = [
        ("orchestrator", "Orchestrator", "orchestrator", "Dispatch specialist reviewers"),
        ("budget_reviewer", "Budget reviewer", "reviewer", f"{len(review['lanes']['budget'])} budget finding(s)"),
        ("logistics_reviewer", "Logistics reviewer", "reviewer", f"{len(review['lanes']['logistics'])} logistics finding(s)"),
        ("weather_reviewer", "Weather reviewer", "reviewer", f"{len(review['lanes']['weather'])} weather finding(s)"),
        ("fit_reviewer", "Fit reviewer", "reviewer", f"{len(review['lanes']['fit'])} fit finding(s)"),
        ("evidence_reviewer", "Evidence reviewer", "reviewer", f"{len(review['lanes']['evidence'])} evidence finding(s)"),
        ("review_judge", "Review judge", "judge", f"Score {review['scoreBefore']} · {review['applyableCount']} safe fix(es) available"),
    ]
    for idx, (aid, name, role, summary) in enumerate(agents):
        parent = "orchestrator" if aid not in ("orchestrator", "review_judge") else None
        if aid == "review_judge":
            parent = "orchestrator"
        yield evt("workflow", stepId=f"w{idx+1}", parentId=parent, agentId=aid, agentName=name,
                  role=role, status="done", summary=summary, tools=["checker_kernel"], elapsedMs=20)
        await asyncio.sleep(0.01)
    if mode in ("ai", "auto"):
        try:
            from services import llm_proposer
        except Exception:
            llm_proposer = None
        if llm_proposer is not None and llm_proposer.available():
            yield evt("workflow", stepId="w-ai", parentId="orchestrator", agentId="ai_reviewer",
                      agentName="AI fix proposer", role="reviewer", status="running",
                      summary="Drafting optional alternative fixes", tools=["llm_proposer"], elapsedMs=0)
            count = 0
            for f in review["findings"]:
                if count >= 2:
                    break
                if not (f.get("fixable") and f.get("fixPatch")):
                    continue
                try:
                    cand = await llm_proposer.propose_review_fix(state, f, language=language)
                    if cand:
                        patch_engine.preview_patch(trip_id, cand)
                        f["aiFix"] = {"label": cand.get("label"), "summary": cand.get("summary"), "patch": cand,
                                      "model": llm_proposer.model_name(), "validatedBy": "patch_engine"}
                        count += 1
                except Exception:
                    continue
            review["aiSuggestions"] = count
            if count:
                review["source"] = "Local checks on this trip + validated AI suggestions"
            yield evt("workflow", stepId="w-ai", parentId="orchestrator", agentId="ai_reviewer",
                      agentName="AI fix proposer", role="reviewer", status="done",
                      summary=(f"{count} validated AI suggestion(s)" if count else "No valid AI alternative — deterministic fixes remain"),
                      tools=["llm_proposer", "patch_engine"], elapsedMs=0)
    yield evt("step", name="Reviewer agents: budget, logistics, weather, fit, evidence", status="done")
    yield evt("findings", **review, mode=mode)
    yield evt("done", status="review_ready")


def apply_review_fixes(trip_id: str, finding_ids: list[str], *,
                       base_revision_seq: int | None = None,
                       legacy_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    if not finding_ids:
        raise TripWiseError("Select at least one safe fix", code="invalid_patch", status_code=422)
    state = store.get_trip_state(trip_id)
    review = build_review(state, mode=None)
    by_id = {f["id"]: f for f in review["findings"]}
    selected = [by_id[i] for i in finding_ids if i in by_id]
    if not selected:
        raise TripWiseError("None of the selected findings exist", code="not_found", status_code=404)
    applicable = []
    skipped = []
    for f in selected:
        if f.get("fixable") and f.get("fixPatch"):
            applicable.append(f)
        else:
            skipped.append({"id": f["id"], "reason": f.get("disabledReason") or "No safe fix available"})
    if not applicable:
        raise TripWiseError("No applicable safe fixes selected", code="invalid_patch", status_code=422,
                            details={"skipped": skipped})
    ops: list[dict[str, Any]] = []
    for f in applicable:
        ops.extend(f["fixPatch"].get("ops") or [])
    patch = {
        "id": uuid.uuid4().hex,
        "tripId": trip_id,
        "label": f"Apply {len(applicable)} safe fix(es)",
        "source": "review",
        "ops": ops,
        "changes": [{"kind": "review_fix", "before": f.get("title", ""), "after": "fixed", "findingId": f["id"]} for f in applicable],
        "summary": f"Applied {len(applicable)} safe Review Board fix(es)",
        "warnings": [s["reason"] for s in skipped if s.get("reason")],
    }
    res = patch_engine.apply_patch(trip_id, patch, base_revision_seq=base_revision_seq, legacy_snapshot=legacy_snapshot)
    after_findings = checker.run_checks(res["trip"])
    res["applied"] = [f["id"] for f in applicable]
    res["skipped"] = skipped
    res["scoreAfter"] = checker.score_findings(after_findings)
    res["remainingFindings"] = [{"id": f["id"], "ruleId": f["ruleId"], "title": f["title"]} for f in after_findings]
    return res
