"""TW 4.0 M3.2 legacy watch/event migration tests."""
import json
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store, watch_service
from services.agent import legacy_migration, missions as mission_service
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
    monkeypatch.delenv("RENDER_SERVICE_ID", raising=False)
    monkeypatch.delenv("TRIPWISE_QUICK_LITE", raising=False)
    store.init_db()
    return tmp_path


def _populated_trip(trip_id):
    store.create_trip(sample_v2.build_sample_state(trip_id), label="Created", source="manual")
    watch_service.set_watch(trip_id, True, {"precipThreshold": 0.7})
    event = watch_service.simulate_alert(trip_id, 1, "rain")
    return event


def test_migration_backfills_trip_once_with_backup_and_is_idempotent(env):
    event = _populated_trip("sample_mig")
    report = legacy_migration.migrate_legacy_watches(trip_id="sample_mig")
    assert report["backupPath"] and os.path.exists(report["backupPath"])
    backup = sqlite3.connect(report["backupPath"])
    try:
        assert backup.execute("SELECT COUNT(*) FROM trips WHERE id='sample_mig'").fetchone()[0] == 1
    finally:
        backup.close()
    assert len(report["createdMissions"]) == 1
    mission = mission_service.get_mission(report["createdMissions"][0])
    assert mission["kind"] == "watch_weather" and mission["status"] == "active"
    assert mission["goal"]["migratedFrom"] == "legacy_watch"
    conn = store.connect()
    watch_id = conn.execute("SELECT id FROM watches WHERE trip_id='sample_mig'").fetchone()["id"]
    conn.close()
    assert mission["goal"]["legacyWatchId"] == watch_id
    assert abs(mission["goal"]["threshold"] - 0.7) < 1e-6
    assert mission["schedule"]["mode"] == "while_open" and mission["schedule"]["everySeconds"] == 3600
    assert len(report["createdProposals"]) == 1
    prop = proposal_service.get_proposal(report["createdProposals"][0])
    assert prop["kind"] == "day_reflow" and prop["status"] == "pending"
    assert prop["title"].startswith("Legacy alert:")
    assert prop["evidenceIds"]
    from services.agent import evidence as evidence_service
    ev = evidence_service.get_evidence("sample_mig", prop["evidenceIds"][0])
    assert ev["method"] == "legacy_event_migration" and ev["sourceType"] == "estimate"
    assert len(report["markersWritten"]) == 2
    # Legacy rows remain intact and the trip itself is not mutated.
    assert watch_service.list_events("sample_mig", "open")
    assert store.get_trip_state("sample_mig")["revisionSeq"] == 1

    # Second run does nothing and does not create another backup or alert.
    again = legacy_migration.migrate_legacy_watches(trip_id="sample_mig")
    assert again["backupPath"] is None
    assert again["createdMissions"] == [] and again["createdProposals"] == []
    assert again["markersWritten"] == []
    assert len(mission_service.list_missions("sample_mig")) == 1
    assert len(proposal_service.list_proposals("sample_mig", "pending")) == 1


def test_migration_dedupes_against_existing_pending_weather_proposal(env):
    _populated_trip("sample_mig_dup")
    event = watch_service.list_events("sample_mig_dup", "open")[0]
    patch = event["detail"]["options"][0]["patch"]
    existing = proposal_service.create_proposal(
        "sample_mig_dup", patch=patch, kind="day_reflow", base_revision_seq=1,
        title="Already proposed rain reflow",
    )
    report = legacy_migration.migrate_legacy_watches(trip_id="sample_mig_dup")
    assert report["createdProposals"] == []
    assert report["dedupedProposals"] == [existing["id"]]
    assert len(proposal_service.list_proposals("sample_mig_dup", "pending")) == 1
    assert any(m["watchKey"].startswith("legacy_event:") for m in report["markersWritten"])


def test_migration_rollback_removes_created_rows_and_markers(env):
    _populated_trip("sample_mig_rb")
    report = legacy_migration.migrate_legacy_watches(trip_id="sample_mig_rb")
    assert len(report["createdMissions"]) == 1 and len(report["createdProposals"]) == 1
    undone = legacy_migration.rollback_legacy_watch_migration(report)
    assert undone == {"missions": 1, "proposals": 1, "markers": 2}
    assert mission_service.list_missions("sample_mig_rb") == []
    assert proposal_service.list_proposals("sample_mig_rb") == []
    # Markers removed, so a subsequent migration can backfill again.
    again = legacy_migration.migrate_legacy_watches(trip_id="sample_mig_rb", create_backup=False)
    assert len(again["createdMissions"]) == 1 and len(again["createdProposals"]) == 1


def test_migration_skips_capability_unavailable_and_scheduler_tick_runs_it(env, monkeypatch):
    _populated_trip("sample_mig_cap")
    # Keep only the active legacy watch for this capability test.
    with store.tx() as conn:
        conn.execute("DELETE FROM trip_events WHERE trip_id='sample_mig_cap'")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "0")
    report = legacy_migration.migrate_legacy_watches(trip_id="sample_mig_cap", create_backup=False)
    assert report["createdMissions"] == [] and report["createdProposals"] == []
    assert any(s["kind"] == "watch" and s["reason"] == "capability_unavailable" for s in report["skipped"])
    assert mission_service.list_missions("sample_mig_cap") == []
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    from services.agent import scheduler
    ticked = scheduler.tick(poll_watches=False, respect_quiet=False)
    lm = ticked["legacyMigration"]
    assert len(lm["createdMissions"]) == 1 and len(lm["createdProposals"]) == 0
