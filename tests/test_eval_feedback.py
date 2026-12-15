"""P6-5 evaluation benchmark + release gate + local feedback capture tests."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import benchmark_service as eval_service, feedback_service, sample_v2, store
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_fb"), label="Created")
    return tmp_path


def test_benchmark_is_deterministic_and_matches_committed_baseline():
    r1 = eval_service.run_benchmark()
    r2 = eval_service.run_benchmark()
    assert r1 == r2
    assert r1["benchmark"] == "tripwise-core" and r1["total"] == len(eval_service.CASES)
    assert r1["score"] == 100.0 and r1["passed"] == r1["total"]
    baseline = json.loads((ROOT / "docs" / "EVAL-BASELINE.json").read_text(encoding="utf-8"))
    gate = eval_service.compare_to_baseline(r1, baseline)
    assert gate["passed"] is True and gate["regressions"] == [] and gate["message"] == "PASS"
    csv_text = eval_service.to_csv(r1)
    lines = csv_text.strip().splitlines()
    assert lines[0] == "id,name,passed,score,detail" and len(lines) == r1["total"] + 1
    assert any(line.startswith("destination_safety,") and ",true," in line for line in lines)


def test_regression_blocks_release_gate(tmp_path):
    report = eval_service.run_benchmark()
    baseline = json.loads(json.dumps(report))
    baseline["score"] = 100.0
    # Simulate a case that passed in baseline now failing
    broken = json.loads(json.dumps(report))
    for c in broken["cases"]:
        if c["id"] == "destination_safety":
            c["passed"] = False; c["score"] = 0.0
    broken["passed"] -= 1
    broken["score"] = round(broken["passed"] / broken["total"] * 100, 2)
    gate = eval_service.compare_to_baseline(broken, baseline)
    assert gate["passed"] is False and "destination_safety" in gate["regressions"]
    # CLI: passing run writes JSON/CSV and exits 0
    jpath = tmp_path / "report.json"; cpath = tmp_path / "report.csv"
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "eval_benchmark.py"),
                           "--json", str(jpath), "--csv", str(cpath),
                           "--baseline", str(ROOT / "docs" / "EVAL-BASELINE.json")],
                          capture_output=True, text=True, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert json.loads(jpath.read_text(encoding="utf-8"))["score"] == 100.0
    assert cpath.read_text(encoding="utf-8").startswith("id,name,passed,score,detail")
    # CLI: an impossible min-score fails with exit code 2
    proc2 = subprocess.run([sys.executable, str(ROOT / "scripts" / "eval_benchmark.py"),
                            "--baseline", str(ROOT / "docs" / "EVAL-BASELINE.json"), "--min-score", "101"],
                           capture_output=True, text=True, cwd=str(ROOT))
    assert proc2.returncode == 2 and "below required minimum" in proc2.stdout


def test_feedback_local_capture_validation_summary_and_delete(env):
    from main import app
    with TestClient(app) as client:
        r = client.post("/api/feedback", json={"tripId": "t_fb", "rating": "useful", "message": "Great plan", "area": "trip_tools"})
        assert r.status_code == 201
        fb = r.json()["feedback"]
        assert fb["rating"] == "useful" and fb["tripId"] == "t_fb" and fb["message"] == "Great plan"
        assert r.json()["summary"] == {"total": 1, "useful": 1, "notUseful": 0, "usefulRate": 100.0}
        r2 = client.post("/api/feedback", json={"tripId": "t_fb", "rating": "not_useful", "message": "x" * 2500})
        assert r2.status_code == 201 and len(r2.json()["feedback"]["message"]) == 2000
        r3 = client.post("/api/feedback", json={"rating": "useful"})
        assert r3.status_code == 201 and r3.json()["feedback"]["tripId"] is None
        summary = client.get("/api/feedback?tripId=t_fb").json()["summary"]
        assert summary == {"total": 2, "useful": 1, "notUseful": 1, "usefulRate": 50.0}
        assert client.get("/api/feedback").json()["summary"]["total"] == 3
        # invalid rating rejected; unknown trip rejected
        assert client.post("/api/feedback", json={"rating": "amazing"}).status_code == 422
        assert client.post("/api/feedback", json={"rating": "useful", "tripId": "no-such-trip"}).status_code == 404
        # delete one, missing delete 404
        fid = fb["id"]
        assert client.delete(f"/api/feedback/{fid}").json()["deleted"] is True
        assert client.delete(f"/api/feedback/{fid}").status_code == 404
        assert client.get("/api/feedback?tripId=t_fb").json()["summary"]["total"] == 1
        # deleting a trip keeps the feedback but clears trip reference
        client.delete("/api/trips/t_fb")
        all_fb = client.get("/api/feedback").json()["feedback"]
        assert any(f["message"] == "x" * 2000 and f["tripId"] is None for f in all_fb)
