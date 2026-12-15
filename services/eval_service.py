"""Run metrics + workflow sample script (Phase C2/C3)."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from services import checker, clock, store

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def build_sample_workflow(state: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Deterministic orchestration script: parallel specialists -> itinerary -> critic reject -> revision -> approve."""
    def ev(step_id, parent, agent_id, name, role, status, summary, tools=None, elapsed=0, tokens=None):
        return {
            "stepId": step_id, "parentId": parent, "agentId": agent_id, "agentName": name,
            "role": role, "status": status, "summary": summary, "tools": tools or [],
            "elapsedMs": elapsed, "tokens": tokens,
        }
    return [
        ev("s1", None, "orchestrator", "Orchestrator", "orchestrator", "done", "Plan 5-day Barcelona & Costa Brava trip", ["planner"], 120, 420),
        ev("s2", "s1", "flights_agent", "Flights agent", "specialist", "done", "Found CDGΓåöBCN flights ($640)", ["search_flights"], 820, 1800),
        ev("s3", "s1", "stays_agent", "Stays agent", "specialist", "done", "Proposed Hotel Arts ($420/night ├ù4)", ["search_hotels"], 910, 2100),
        ev("s4", "s1", "attractions_agent", "Attractions agent", "specialist", "done", "Selected Sagrada, Park G├╝ell, Camp Nou, Girona", ["search_attractions"], 760, 1900),
        ev("s5", "s1", "itinerary_agent", "Itinerary agent", "specialist", "done", "Drafted day-by-day itinerary", ["build_itinerary"], 1450, 3600),
        ev("s6", "s5", "budget_critic", "Budget Critic", "critic", "rejected", "Over budget by $180 after city tax ΓÇö swap hotel to Casa Fuster", ["checker_kernel"], 320, 600),
        ev("s7", "s6", "stays_agent", "Stays agent", "specialist", "done", "Revised stay: Casa Fuster $340/night (ΓêÆ$320)", ["search_hotels"], 540, 900),
        ev("s8", "s7", "budget_critic", "Budget Critic", "critic", "approved", "Approved: all-in $3,260 under $3,400 budget", ["checker_kernel"], 240, 450),
        ev("s9", "s8", "summary_writer", "Summary Writer", "writer", "done", "Wrote trip summary and warnings", ["format_summary"], 410, 700),
    ]


def record_run(*, trip_id: str | None, mode: str, source: str, agents: list[str],
               tools_count: int, elapsed_ms: int, tokens_in=None, tokens_out=None, cost_usd=None,
               critic_revisions: int = 0, json_valid: bool = True, constraints_met: dict | None = None,
               run_id: str | None = None) -> dict[str, Any]:
    run = {
        "id": run_id or uuid.uuid4().hex,
        "tripId": trip_id,
        "mode": mode,
        "source": source,
        "agents": agents,
        "toolsCount": tools_count,
        "elapsedMs": elapsed_ms,
        "tokensIn": tokens_in,
        "tokensOut": tokens_out,
        "costUsd": cost_usd,
        "tokensReported": tokens_in is not None or tokens_out is not None,
        "costReported": cost_usd is not None,
        "criticRevisions": critic_revisions,
        "jsonValid": json_valid,
        "constraintsMet": constraints_met or {},
        "schemaVersion": 2,
        "createdAt": clock.iso(),
    }
    store.init_db()
    return store.insert_run(run)


def evaluate_constraints(state: dict[str, Any]) -> dict[str, Any]:
    findings = checker.run_checks(state)
    budget = checker.compute_budget_summary(state)
    return {
        "budget": budget["over"] == 0,
        "schedule": not any(f["ruleId"] == "SCHEDULE-OVERLAP" for f in findings),
        "openingHours": not any(f["ruleId"] == "OPENING-HOURS" for f in findings),
    }
