"""TW 4.0 M5.4 retention/privacy checks: duplicate/export/share/delete isolation."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, share_service, store
from services.agent import brief as brief_service, evidence as evidence_service
from services.agent import events as events_service, missions as mission_service
from services.agent import proposals as proposal_service


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    return tmp_path


def _count_agent_rows(trip_id):
    tables = ("trip_agent_briefs", "agent_missions", "agent_runs", "agent_tool_calls",
              "agent_evidence", "agent_proposals", "agent_jobs", "agent_watch_state", "agent_events")
    conn = store.connect()
    try:
        return {t: conn.execute(f"SELECT COUNT(*) AS c FROM {t} WHERE trip_id=?", (trip_id,)).fetchone()["c"]
                for t in tables}
    finally:
        conn.close()


def _patch():
    return {"label": "Swap hotel", "summary": "Swap hotel", "ops": [{
        "op": "swap_hotel", "fields": {"name": "Casa Fuster Hotel", "pricePerNight": 340, "nights": 4, "total": 1360},
    }]}


def test_duplicate_export_share_and_delete_do_not_leak_agent_records(env):
    tid = "t_privacy_src"
    store.create_trip(sample_v2.build_sample_state(tid), label="Created", source="manual")
    brief_service.put_brief(tid, {"goal": "Private agent brief secret"})
    mission = mission_service.create_mission(tid, kind="edit_trip", goal={"instruction": "Swap hotel"})
    ev = evidence_service.mint_evidence(
        tid, provider="manual_user", source_type="official", label="Private evidence", value="secret",
        method="manual_entry",
    )
    prop = proposal_service.create_proposal(tid, patch=_patch(), evidence_ids=[ev["id"]], kind="plan_edit")
    events_service.append_event(tid, "proposal.created", {"proposalId": prop["id"]})
    assert _count_agent_rows(tid)["agent_proposals"] == 1

    # Duplicating the trip copies only trip state, never agent brief/missions/proposals/evidence/events.
    dup = store.duplicate_trip(tid, "Copy")
    dup_id = dup["id"]
    counts = _count_agent_rows(dup_id)
    assert counts["trip_agent_briefs"] == 0 and counts["agent_proposals"] == 0
    assert counts["agent_evidence"] == 0 and counts["agent_events"] == 0 and counts["agent_runs"] == 0

    # Export and public share snapshot do not include internal agent records or brief text.
    exported = json.dumps(store.export_trip(tid), ensure_ascii=False)
    for secret in (prop["id"], ev["id"], mission["id"], "Private agent brief secret"):
        assert secret not in exported
    share = share_service.create_share(tid)
    html = share_service.render_shared(share["token"])
    for secret in (prop["id"], ev["id"], mission["id"], "Private agent brief secret"):
        assert secret not in html

    # Deleting the trip cascades all agent rows for that trip.
    store.delete_trip(tid)
    assert all(v == 0 for v in _count_agent_rows(tid).values())
    # Duplicate remains intact and still has no agent rows.
    assert all(v == 0 for v in _count_agent_rows(dup_id).values())


def test_backup_restore_roundtrips_agent_state(env):
    tid = "t_backup_agent"
    store.create_trip(sample_v2.build_sample_state(tid), label="Created", source="manual")
    brief_service.put_brief(tid, {"goal": "Backup roundtrip goal"})
    mission = mission_service.create_mission(tid, kind="edit_trip", goal={"instruction": "Swap hotel"})
    ev = evidence_service.mint_evidence(
        tid, provider="manual_user", source_type="official", label="Backup evidence", value="v", method="manual_entry",
    )
    prop = proposal_service.create_proposal(
        tid, patch={"label": "Swap hotel", "summary": "Swap hotel", "ops": [{
            "op": "swap_hotel", "fields": {"name": "Casa Fuster Hotel", "pricePerNight": 340, "nights": 4, "total": 1360},
        }]}, evidence_ids=[ev["id"]], kind="plan_edit",
    )
    events_service.append_event(tid, "proposal.created", {"proposalId": prop["id"]})
    backup = store.export_backup()
    assert backup["agent"]["agent_proposals"] and backup["agent"]["trip_agent_briefs"]

    store.delete_trip(tid)
    assert _count_agent_rows(tid)["agent_proposals"] == 0
    res = store.restore_backup(backup)
    assert res["ok"] is True and res["tripsRestored"] >= 1
    assert store.get_trip_state(tid)["id"] == tid
    assert brief_service.get_brief(tid)["goal"] == "Backup roundtrip goal"
    assert [m["id"] for m in mission_service.list_missions(tid)] == [mission["id"]]
    assert [p["id"] for p in proposal_service.list_proposals(tid)] == [prop["id"]]
    assert any(e["type"] == "proposal.created" for e in events_service.list_events(tid)["events"])
    assert evidence_service.get_evidence(tid, ev["id"])["label"] == "Backup evidence"
