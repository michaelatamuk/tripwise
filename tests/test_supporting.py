"""S7 supporting features tests: scenarios, claims, simulator, share, evals."""
import csv
import io
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import checker, eval_service, evidence, llm_proposer, sample_v2, scenario_service, share_service, simulator_service, store
from services.errors import TripWiseError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    store.init_db()
    return tmp_path


@pytest.fixture()
def sample_trip(env):
    store.create_trip(sample_v2.build_sample_state("t_s7"))
    return "t_s7"


def test_scenarios_build_choose_and_optimizer(env, sample_trip):
    data = scenario_service.build_scenarios(sample_trip)
    ids = [v["variantId"] for v in data["variants"]]
    assert ids == ["value", "balanced", "experience"]
    by = {v["variantId"]: v for v in data["variants"]}
    assert by["value"]["allInCost"] < by["balanced"]["allInCost"] <= by["experience"]["allInCost"]
    assert by["balanced"]["allInCost"] == 3260
    assert by["experience"]["allInCost"] == 3650
    assert "Boutique" in by["balanced"]["hotelClass"]
    # choose balanced -> revision, hotel Casa Fuster, budget under
    res = scenario_service.choose_scenario(sample_trip, "balanced", base_revision_seq=1, legacy_snapshot={"ui": True})
    assert res["status"] == "applied" and res["trip"]["selections"]["hotel"]["name"] == "Casa Fuster Hotel"
    assert res["trip"]["legacySnapshot"]["ui"] is True
    assert checker.compute_budget_summary(res["trip"])["allIn"] == 3260
    # choose unknown -> 404
    with pytest.raises(TripWiseError) as ei:
        scenario_service.choose_scenario(sample_trip, "nope")
    assert ei.value.status_code == 404
    opt = scenario_service.optimize_budget(sample_trip, 3300)
    assert opt["fittingVariants"] and all(v["allInCost"] <= 3300 for v in opt["fittingVariants"])
    opt2 = scenario_service.optimize_budget(sample_trip, 500)
    assert opt2["fittingVariants"] == [] and "No variant" in opt2["suggestion"]


def test_ai_scenario_is_validated_and_applicable(env, sample_trip, monkeypatch):
    import asyncio
    monkeypatch.setattr(llm_proposer, "available", lambda: True)
    monkeypatch.setattr(llm_proposer, "model_name", lambda: "test-model")

    async def fake(state, existing_labels=None, timeout_sec=20.0, language="en"):
        return {"id": "ai-scn", "tripId": state["id"], "label": "Slow mornings", "source": "ai",
                "summary": "Trim on-site budget for a slower, cheaper pace", "changes": [],
                "ops": [{"op": "update_budget", "fields": {"onsite": 600}}]}

    monkeypatch.setattr(llm_proposer, "propose_scenario", fake)
    data = asyncio.run(scenario_service.build_scenarios_with_ai(sample_trip))
    ids = [v["variantId"] for v in data["variants"]]
    assert ids == ["value", "balanced", "experience", "ai"]
    ai = data["variants"][-1]
    assert ai["label"] == "Slow mornings" and ai["proposer"] == "ai" and ai["model"] == "test-model"
    assert ai["allInCost"] == 3480 and ai["patch"]["source"] == "ai"
    res = scenario_service.choose_scenario(sample_trip, "ai", base_revision_seq=1)
    assert res["status"] == "applied" and res["revisionSeq"] == 2
    assert res["trip"]["budget"]["onsite"] == 600


def test_claims_coverage_and_recheck(env, sample_trip):
    claims = evidence.build_claims(store.get_trip_state(sample_trip))
    assert evidence.coverage(claims) == {"verified": 1, "total": 6, "percent": 17}
    bad = {"field": "x", "value": "1", "sourceType": "official"}
    assert evidence.validate_claim(bad)["sourceType"] == "estimate"


def test_simulator_day_conflicts_and_fix(env, sample_trip):
    sim = simulator_service.simulate_day(sample_trip, 1)
    assert sim["dayIndex"] == 1 and len(sim["timeline"]) >= 4
    assert sim["estimates"]["label"].startswith("Estimated")
    rules = {f["ruleId"] for f in sim["conflicts"]}
    assert "SCHEDULE-OVERLAP" in rules
    assert any(f["severity"] == "blocker" for f in sim["conflicts"])
    fix = simulator_service.fix_day(sample_trip, 1, base_revision_seq=1, legacy_snapshot={"sim": True})
    assert fix["status"] == "applied" and fix["trip"]["legacySnapshot"]["sim"] is True
    sim2 = simulator_service.simulate_day(sample_trip, 1)
    assert not any(f["ruleId"] == "SCHEDULE-OVERLAP" for f in sim2["conflicts"])


def test_share_readonly_create_render_revoke(env, sample_trip):
    sh = share_service.create_share(sample_trip)
    assert sh["token"] and sh["url"].startswith("/s/")
    html = share_service.render_shared(sh["token"])
    assert "READ-ONLY TRIP" in html and "Sagrada" in html
    assert "Save Trip" not in html and "onclick" not in html.lower()
    share_service.revoke_share(sample_trip, sh["token"])
    with pytest.raises(TripWiseError):
        share_service.render_shared(sh["token"])


def test_evals_record_list_and_csv(env, sample_trip):
    eval_service.record_run(trip_id=sample_trip, mode="quick", source="live", agents=["q"], tools_count=0,
                            elapsed_ms=2200, constraints_met={"budget": False})
    eval_service.record_run(trip_id=sample_trip, mode="deep", source="replayed", agents=["d", "critic"], tools_count=5,
                            elapsed_ms=38200, tokens_in=12400, tokens_out=6000, cost_usd=0.42, critic_revisions=1,
                            constraints_met={"budget": False, "schedule": True})
    runs = store.list_runs(sample_trip)
    assert len(runs) == 2
    quick = next(r for r in runs if r["mode"] == "quick")
    assert quick["tokensReported"] is False and quick["tokensIn"] is None and quick["costReported"] is False


def test_s7_api_endpoints(env, sample_trip):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/travel/scenarios", json={"tripId": sample_trip})
        assert r.status_code == 200 and len(r.json()["variants"]) == 3
        r = client.post("/api/trips/{}/scenarios/choose".format(sample_trip), json={"variantId": "balanced", "baseRevisionSeq": 1})
        assert r.status_code == 200 and r.json()["revisionSeq"] == 2
        r = client.post("/api/travel/simulate-day", json={"tripId": sample_trip, "dayIndex": 1})
        assert r.status_code == 200 and r.json()["conflicts"]
        r = client.post("/api/trips/{}/simulate-day/fix".format(sample_trip), json={"dayIndex": 1})
        assert r.status_code == 200
        r = client.post("/api/trips/{}/claims/recheck".format(sample_trip))
        assert r.status_code == 200 and r.json()["coverage"]["total"] == 6
        r = client.post("/api/trips/{}/share".format(sample_trip))
        assert r.status_code == 200
        token = r.json()["token"]
        page = client.get(f"/s/{token}")
        assert page.status_code == 200 and "READ-ONLY TRIP" in page.text
        assert client.request("DELETE", f"/api/trips/{sample_trip}/share/{token}").status_code == 200
        assert client.get(f"/s/{token}").status_code == 404
        r = client.get("/api/evals")
        assert r.status_code == 200 and "runs" in r.json()
        r = client.get("/api/evals.csv")
        assert r.status_code == 200 and "mode" in r.text
