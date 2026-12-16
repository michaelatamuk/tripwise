"""TW 4.0 M0/M1 foundation tests: schema migration, agent tables, capabilities and trip brief."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import auth_service, clock, sample_v2, store
from services.agent import brief as brief_service, config as agent_config
from services.errors import TripWiseError
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    db = tmp_path / "tripwise.db"
    monkeypatch.setenv("TRIPWISE_DB", str(db))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("TRIPWISE_AGENT_ENABLED", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    monkeypatch.delenv("TRIPWISE_QUICK_LITE", raising=False)
    for key in ("OPENJIUWEN_API_KEY", "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    store.init_db()
    return tmp_path


@pytest.fixture()
def client(env):
    from main import app
    with TestClient(app) as c:
        yield c


def _sample_trip(trip_id="t_agent"):
    st = sample_v2.build_sample_state(trip_id)
    store.create_trip(st, label="Created", source="manual")
    return trip_id


def test_migration_creates_agent_tables_and_schema_version(env):
    conn = store.connect()
    try:
        version = conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()["value"]
        assert version == "3"
        names = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        for table in (
            "trip_agent_briefs", "agent_missions", "agent_runs", "agent_tool_calls",
            "agent_evidence", "agent_proposals", "agent_jobs", "agent_watch_state", "agent_events",
        ):
            assert table in names, table
    finally:
        conn.close()
    # idempotent second init does not fail
    store.init_db()


def test_v2_database_is_backed_up_and_upgraded_without_data_loss(env):
    tid = _sample_trip("t_v2_keep")
    # Simulate a populated v2 database: mark version 2 and remove only the v3 agent tables.
    with store.tx() as conn:
        conn.execute("UPDATE schema_meta SET value='2' WHERE key='schema_version'")
        for table in (
            "agent_events", "agent_watch_state", "agent_jobs", "agent_proposals",
            "agent_evidence", "agent_tool_calls", "agent_runs", "agent_missions", "trip_agent_briefs",
        ):
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    store.init_db()
    conn = store.connect()
    try:
        version = conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()["value"]
        assert version == "3"
        assert conn.execute("SELECT 1 FROM agent_missions LIMIT 1").fetchone() is None
        assert conn.execute("SELECT 1 FROM trip_agent_briefs LIMIT 1").fetchone() is None
    finally:
        conn.close()
    assert store.get_trip_state(tid)["id"] == tid
    backups = list((env / "migration_backups").glob("*.bak"))
    assert backups, "pre-migration backup should be created for an existing database"
    assert backups[0].stat().st_size > 0


def test_brief_defaults_and_validation(env):
    tid = _sample_trip("t_brief")
    brief = brief_service.get_brief(tid)
    assert brief["schemaVersion"] == "1.0"
    assert brief["tripId"] == tid
    assert brief["autonomyLevel"] == 1
    assert brief["origin"] == "Paris"
    assert brief["travelers"]["adults"] == 2
    assert brief["dates"]["from"] == "2027-06-12"
    assert brief["quietHours"]["timezone"] == "UTC"
    assert brief["limits"]["maxSteps"] == 6

    updated = brief_service.put_brief(tid, {
        "goal": "5 relaxed days for two, food and hiking",
        "pace": "relaxed",
        "walkingLimitKmPerDay": 9.5,
        "interests": ["food", "hiking"],
        "mustSee": ["Park Güell"],
        "avoid": ["early starts"],
        "budget": {"total": 3200, "currency": "eur", "hardCap": True},
        "quietHours": {"timezone": "Europe/Berlin", "start": "22:30", "end": "06:45"},
        "limits": {"maxSteps": 99, "maxToolCalls": -5, "maxSeconds": 500, "modelCallQuotaPerDay": 20},
        "expectedUpdatedAt": brief["updatedAt"],
    })
    assert updated["goal"].startswith("5 relaxed days")
    assert updated["pace"] == "relaxed"
    assert updated["budget"]["currency"] == "EUR" and updated["budget"]["hardCap"] is True
    assert updated["quietHours"]["timezone"] == "Europe/Berlin"
    # server caps cannot be raised
    assert updated["limits"]["maxSteps"] == 10
    assert updated["limits"]["maxToolCalls"] == 0
    assert updated["limits"]["maxSeconds"] == 120
    assert updated["limits"]["modelCallQuotaPerDay"] == 20

    for bad in (
        {"autonomyLevel": 2},
        {"quietHours": {"timezone": "Mars/Olympus"}},
        {"quietHours": {"timezone": "UTC", "start": "25:00"}},
        {"dates": {"from": "2027-06-20", "to": "2027-06-12"}},
        {"budget": {"total": -1, "currency": "USD"}},
        {"limits": {"maxSteps": "six"}},
        {"mysteryField": True},
    ):
        with pytest.raises(TripWiseError) as exc:
            brief_service.put_brief(tid, bad)
        assert exc.value.code in ("invalid_brief",)

    with pytest.raises(TripWiseError) as exc:
        brief_service.put_brief(tid, {"goal": "new", "expectedUpdatedAt": "1999-01-01T00:00:00Z"})
    assert exc.value.status_code == 409 and exc.value.code == "conflict"

    store.delete_trip(tid)
    with pytest.raises(Exception):
        store.get_trip_state(tid)
    conn = store.connect()
    try:
        assert conn.execute("SELECT 1 FROM trip_agent_briefs WHERE trip_id=?", (tid,)).fetchone() is None
    finally:
        conn.close()


def test_capability_endpoint_local_lite_and_disabled(env, client, monkeypatch):
    caps = client.get("/api/agent/capabilities").json()
    assert caps["schemaVersion"] == "1.0"
    assert caps["authMode"] == "local_anonymous"
    assert caps["agentEnabled"] is True
    assert caps["schedulerEnabled"] is False
    assert caps["capabilities"]["plan_trip"]["state"] == "sample_only"
    assert caps["capabilities"]["planning_advisories"]["state"] == "enabled"
    assert caps["capabilities"]["watch_prices"]["state"] == "disabled"
    assert caps["capabilities"]["group_consensus"]["state"] == "enabled"
    assert caps["capabilities"]["post_trip_debrief"]["state"] == "enabled"

    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "0")
    off = client.get("/api/agent/capabilities").json()
    assert off["agentEnabled"] is False
    assert all(off["capabilities"][k]["state"] == "disabled" for k in ("plan_trip", "watch_weather", "reflow_day"))
    assert off["capabilities"]["planning_advisories"]["state"] == "enabled"


def test_capability_explicit_flag_and_scheduler(env, client, monkeypatch):
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_SCHEDULER", "1")
    caps = client.get("/api/agent/capabilities").json()
    assert caps["agentEnabled"] is True and caps["schedulerEnabled"] is True
    assert caps["capabilities"]["watch_weather"]["state"] == "enabled"


def test_brief_api_and_owner_role(env, client, monkeypatch):
    tid = _sample_trip("t_api_brief")
    r = client.get(f"/api/trips/{tid}/agent/brief")
    assert r.status_code == 200
    data = r.json()
    assert data["brief"]["tripId"] == tid and data["role"] == "owner"

    r = client.put(f"/api/trips/{tid}/agent/brief", json={"goal": "See the city slowly", "pace": "relaxed"})
    assert r.status_code == 200
    assert r.json()["brief"]["goal"] == "See the city slowly"

    # When the agent is explicitly disabled, writes are refused even in local mode.
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "0")
    r = client.put(f"/api/trips/{tid}/agent/brief", json={"goal": "should fail"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "agent_disabled"
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")

    # Account isolation: owner can edit; viewer/editor cannot change the owner-only brief.
    tok_a = auth_service.verify_magic_link(auth_service.request_magic_link("owner@example.com")["devToken"])["sessionToken"]
    tok_b = auth_service.verify_magic_link(auth_service.request_magic_link("other@example.com")["devToken"])["sessionToken"]
    csrf = "foundation-csrf-token"
    client.cookies.set("tw_csrf", csrf)
    client.headers["X-CSRF-Token"] = csrf
    client.cookies.set("tw_session", tok_a)
    assert client.put(f"/api/trips/{tid}/agent/brief", json={"goal": "owner edit"}).status_code == 200
    client.cookies.set("tw_session", tok_b)
    # other signed-in user is not a member and trip already has members -> forbidden
    assert client.get(f"/api/trips/{tid}/agent/brief").status_code == 403
    # explicitly make them a viewer and assert read allowed, write forbidden
    user_b = auth_service.get_user_by_session(tok_b)
    with store.tx() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO trip_members(trip_id, user_id, role, added_at) VALUES(?,?,?,?)",
            (tid, user_b["id"], "viewer", clock.iso()),
        )
    assert client.get(f"/api/trips/{tid}/agent/brief").status_code == 200
    assert client.put(f"/api/trips/{tid}/agent/brief", json={"goal": "viewer edit"}).status_code == 403


def test_brief_delete_resets_to_defaults(env, client):
    tid = _sample_trip("t_brief_del")
    r = client.put(f"/api/trips/{tid}/agent/brief", json={"goal": "Temporary brief", "pace": "relaxed"})
    assert r.status_code == 200 and client.get(f"/api/trips/{tid}/agent/brief").json()["brief"]["goal"] == "Temporary brief"
    d = client.delete(f"/api/trips/{tid}/agent/brief")
    assert d.status_code == 200 and d.json()["deleted"] is True
    after = client.get(f"/api/trips/{tid}/agent/brief").json()["brief"]
    assert after["goal"] != "Temporary brief"
    assert after["schemaVersion"] == "1.0" and after["tripId"] == tid
    # Idempotent when no saved brief remains.
    assert client.delete(f"/api/trips/{tid}/agent/brief").status_code == 200


def test_brief_export_import_roundtrip(env, client):
    tid = _sample_trip("t_brief_io")
    client.put(f"/api/trips/{tid}/agent/brief", json={
        "goal": "Roundtrip goal", "pace": "relaxed", "walkingLimitKmPerDay": 8.5,
        "quietHours": {"timezone": "Europe/Berlin", "start": "22:30", "end": "06:30"},
    })
    exp = client.get(f"/api/trips/{tid}/agent/brief/export")
    assert exp.status_code == 200
    payload = exp.json()
    assert payload["tripId"] == tid and payload["brief"]["goal"] == "Roundtrip goal"
    assert client.delete(f"/api/trips/{tid}/agent/brief").status_code == 200
    imp = client.post(f"/api/trips/{tid}/agent/brief/import", json=payload)
    assert imp.status_code == 200, imp.text
    restored = client.get(f"/api/trips/{tid}/agent/brief").json()["brief"]
    assert restored["goal"] == "Roundtrip goal" and restored["pace"] == "relaxed"
    assert restored["walkingLimitKmPerDay"] == 8.5
    assert restored["quietHours"]["timezone"] == "Europe/Berlin"
    assert client.post(f"/api/trips/{tid}/agent/brief/import", json={"brief": "bad"}).status_code == 422


def test_agent_schema_files_are_valid_json():
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "schemas", "agent")
    expected = {
        "trip_brief.schema.json": {"schemaVersion", "tripId", "autonomyLevel", "updatedAt"},
        "agent_mission.schema.json": {"id", "tripId", "kind", "status", "budget"},
        "agent_evidence.schema.json": {"id", "tripId", "provider", "sourceType", "method", "fetchedAt"},
        "agent_proposal.schema.json": {"id", "tripId", "status", "evidenceIds", "patch", "previewHash", "baseRevisionSeq"},
        "run_trace.schema.json": {"runId", "status", "steps", "toolCallsList"},
        "sse_event.schema.json": {"eventId", "tripId", "seq", "type", "payload"},
        "capability_response.schema.json": {"authMode", "agentEnabled", "capabilities"},
    }
    for name, keys in expected.items():
        doc = json.loads(open(os.path.join(root, name), encoding="utf-8").read())
        assert doc["$schema"].startswith("https://json-schema.org/")
        assert keys <= set(doc["required"])
