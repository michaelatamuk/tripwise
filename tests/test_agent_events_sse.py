"""TW 4.0 agent events SSE formatting/stream tests."""
import asyncio
import json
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
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    store.init_db()
    return tmp_path


def test_event_envelope_seq_and_sse_format(env):
    store.create_trip(sample_v2.build_sample_state("t_sse"), label="Created", source="manual")
    e1 = events_service.append_event("t_sse", "mission.updated", {"missionId": "msn_1", "status": "active"})
    e2 = events_service.append_event("t_sse", "run.done", {"runId": "run_1", "status": "done"})
    assert e1["seq"] == 1 and e2["seq"] == 2
    assert e1["schemaVersion"] == "1.0" and e1["tripId"] == "t_sse" and e1["eventId"].startswith("evt_")
    frame = events_service.format_sse(e2)
    lines = frame.strip().splitlines()
    assert lines[0] == "id: 2" and lines[1] == "event: run.done"
    data = json.loads(lines[2].split("data: ", 1)[1])
    assert data["seq"] == 2 and data["payload"]["runId"] == "run_1"
    assert frame.endswith("\n\n")
    listed = events_service.list_events("t_sse", after_seq=1)
    assert [e["seq"] for e in listed["events"]] == [2] and listed["latestSeq"] == 2


def test_stream_events_yields_existing_and_heartbeat(env):
    store.create_trip(sample_v2.build_sample_state("t_stream"), label="Created", source="manual")
    events_service.append_event("t_stream", "proposal.created", {"proposalId": "prp_1"})

    async def collect():
        out = []
        async for chunk in events_service.stream_events(
            "t_stream", after_seq=0, poll_seconds=0.05, heartbeat_seconds=0.05, max_seconds=0.18,
        ):
            out.append(chunk)
        return out

    chunks = asyncio.run(collect())
    frames = [c for c in chunks if c.startswith("id: ")]
    assert len(frames) == 1 and "event: proposal.created" in frames[0]
    assert "prp_1" in frames[0]
    assert any(c == ": keepalive\n\n" for c in chunks)


def test_stream_reconnect_after_seq_skips_old(env):
    store.create_trip(sample_v2.build_sample_state("t_stream2"), label="Created", source="manual")
    events_service.append_event("t_stream2", "a", {})
    events_service.append_event("t_stream2", "b", {})
    events_service.append_event("t_stream2", "c", {})

    async def first_chunk(after):
        async for chunk in events_service.stream_events(
            "t_stream2", after_seq=after, poll_seconds=0.05, heartbeat_seconds=99, max_seconds=0.08,
        ):
            if chunk.startswith("id: "):
                return chunk
        return None

    ch = asyncio.run(first_chunk(1))
    assert ch and ch.startswith("id: 2\n") and "event: b" in ch
    ch2 = asyncio.run(first_chunk(99))
    assert ch2 is None
