"""TW 4.0 M1.8 agent event retention tests."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import sample_v2, store
from services.agent import events as events_service


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_EVENT_RETENTION", "3")
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_ret"), label="Created", source="manual")
    return tmp_path


def test_event_retention_keeps_latest_per_trip_and_sequence_stays_monotonic(env):
    for i in range(5):
        events_service.append_event("t_ret", "test.event", {"i": i})
    body = events_service.list_events("t_ret")
    assert [e["seq"] for e in body["events"]] == [3, 4, 5]
    assert body["latestSeq"] == 5
    # Cursor replay still works for retained events.
    assert [e["seq"] for e in events_service.list_events("t_ret", after_seq=2)["events"]] == [3, 4, 5]
    # Next event continues at seq 6 and prunes seq 3.
    ev = events_service.append_event("t_ret", "test.event", {"i": 5})
    assert ev["seq"] == 6
    assert [e["seq"] for e in events_service.list_events("t_ret")["events"]] == [4, 5, 6]
    assert [e["seq"] for e in events_service.list_events("t_ret", after_seq=3)["events"]] == [4, 5, 6]


def test_prune_events_sweep_and_other_trip_isolation(env, monkeypatch):
    monkeypatch.setenv("TRIPWISE_AGENT_EVENT_RETENTION", "10")
    store.create_trip(sample_v2.build_sample_state("t_ret2"), label="Created", source="manual")
    for i in range(4):
        events_service.append_event("t_ret2", "test.event", {"i": i})
    removed = events_service.prune_events("t_ret2", keep=2)
    assert removed == 2
    body = events_service.list_events("t_ret2")
    assert [e["seq"] for e in body["events"]] == [3, 4]
    # Next append keeps continuity and respects retention env (back to 3).
    monkeypatch.setenv("TRIPWISE_AGENT_EVENT_RETENTION", "3")
    assert events_service.append_event("t_ret2", "test.event", {"i": 4})["seq"] == 5
    assert [e["seq"] for e in events_service.list_events("t_ret2")["events"]] == [3, 4, 5]
    # First trip remains empty/untouched by pruning the second trip.
    assert events_service.list_events("t_ret")["events"] == []


def test_scheduler_tick_runs_event_retention_cleanup(env, monkeypatch):
    from services.agent import scheduler
    monkeypatch.setenv("TRIPWISE_AGENT_EVENT_RETENTION", "10")
    for i in range(4):
        events_service.append_event("t_ret", "test.event", {"i": i})
    monkeypatch.setenv("TRIPWISE_AGENT_EVENT_RETENTION", "2")
    res = scheduler.tick(now="2027-06-05T10:00:00Z", poll_watches=False, respect_quiet=False)
    assert res["prunedEvents"] == 2
    assert [e["seq"] for e in events_service.list_events("t_ret")["events"]] == [3, 4]
