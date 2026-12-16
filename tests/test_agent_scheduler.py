"""TW 4.0 M3.1 scheduler/job queue tests: leases, concurrency, crash recovery, retries, quiet hours."""
import asyncio
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import clock, sample_v2, store
from services.agent import scheduler
from fastapi.testclient import TestClient


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_SCHEDULER_LOCK", str(tmp_path / "scheduler.lock"))
    monkeypatch.delenv("TRIPWISE_AGENT_SCHEDULER", raising=False)
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_sched"), label="Created", source="manual")
    return tmp_path


def test_enqueue_dedupe_and_atomic_claim(env):
    a = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": "msn_a"}, dedupe_key="a")
    again = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": "msn_a"}, dedupe_key="a")
    assert a["deduped"] is False and again["deduped"] is True and again["id"] == a["id"]
    b = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": "msn_b"}, dedupe_key="b")
    future = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": "msn_f"},
                                   due_at="2027-06-05T12:00:00Z", dedupe_key="f")
    assert b["id"] != a["id"]
    now = "2027-06-05T10:00:00Z"
    claimed = scheduler.claim_due_jobs(limit=10, worker_id="w1", lease_seconds=30, now=now)
    ids = {j["id"] for j in claimed}
    assert ids == {a["id"], b["id"]}
    assert future["id"] not in ids
    for job in claimed:
        assert job["status"] == "leased" and job["attempts"] == 1 and job["lockedBy"] == "w1"
        assert job["leaseUntil"] and job["leaseUntil"] > now
    # already leased jobs cannot be claimed by another worker before lease expiry
    assert scheduler.claim_due_jobs(limit=10, worker_id="w2", now=now) == []
    # wrong worker cannot complete a leased job
    with pytest.raises(Exception):
        scheduler.complete_job(claimed[0]["id"], worker_id="w2", now=now)
    done = scheduler.complete_job(claimed[0]["id"], worker_id="w1", now=now)
    assert done["status"] == "done" and done["lockedBy"] is None


def test_concurrent_claims_never_duplicate(env):
    jobs = [scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": f"msn_{i}"},
                                  dedupe_key=f"k{i}")["id"] for i in range(4)]
    now = "2027-06-05T10:00:00Z"

    def worker(name):
        out = []
        for _ in range(4):
            got = scheduler.claim_due_jobs(limit=1, worker_id=name, lease_seconds=30, now=now)
            out.extend(j["id"] for j in got)
        return out

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(worker, "w1")
        f2 = pool.submit(worker, "w2")
        got = f1.result() + f2.result()
    assert sorted(got) == sorted(jobs)
    assert len(got) == len(set(got)) == 4


def test_expired_lease_recovery_and_attempts_cap(env):
    job = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": "msn_x"})
    t0 = "2027-06-05T10:00:00Z"
    t_after = "2027-06-05T10:00:11Z"
    first = scheduler.claim_due_jobs(limit=1, worker_id="crashed", lease_seconds=10, now=t0)
    assert first and first[0]["id"] == job["id"] and first[0]["attempts"] == 1
    # before expiry nothing else can claim it
    assert scheduler.claim_due_jobs(limit=1, worker_id="w2", now="2027-06-05T10:00:05Z") == []
    # expired lease is reclaimable (crash recovery) and increments attempts
    recovered = scheduler.recover_expired_leases(now=t_after)
    assert recovered == 1
    queued = scheduler.get_job(job["id"])
    assert queued["status"] == "queued" and queued["lockedBy"] is None and queued["attempts"] == 1
    second = scheduler.claim_due_jobs(limit=1, worker_id="w2", lease_seconds=30, now=t_after)
    assert second and second[0]["id"] == job["id"] and second[0]["attempts"] == 2


def test_retry_backoff_then_failed(env):
    job = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": "msn_x"})
    t0 = "2027-06-05T10:00:00Z"

    def boom(_job):
        raise RuntimeError("runner exploded")

    r1 = scheduler.process_due_jobs(runner=boom, now=t0, respect_quiet=False)
    assert r1["counts"]["retry"] == 1
    j1 = scheduler.get_job(job["id"])
    assert j1["status"] == "queued" and j1["attempts"] == 1 and j1["dueAt"] > t0
    # not due yet
    assert scheduler.process_due_jobs(runner=boom, now="2027-06-05T10:00:10Z", respect_quiet=False)["processed"] == []
    r2 = scheduler.process_due_jobs(runner=boom, now="2027-06-05T10:05:00Z", respect_quiet=False)
    assert r2["counts"]["retry"] == 1
    j2 = scheduler.get_job(job["id"])
    assert j2["attempts"] == 2 and j2["status"] == "queued" and j2["dueAt"] > "2027-06-05T10:05:00Z"
    r3 = scheduler.process_due_jobs(runner=boom, now="2027-06-05T11:00:00Z", respect_quiet=False)
    assert r3["counts"]["failed"] == 1
    j3 = scheduler.get_job(job["id"])
    assert j3["status"] == "failed" and j3["attempts"] == 3


def test_process_due_jobs_runs_mission_and_completes(env):
    from fastapi.testclient import TestClient
    from main import app
    with TestClient(app) as client:
        mission = client.post("/api/trips/t_sched/agent/missions", json={
            "kind": "edit_trip", "goal": {"instruction": "Swap hotel to a boutique"},
        }).json()["mission"]
    job = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": mission["id"]},
                                dedupe_key=f"mission:{mission['id']}")
    res = scheduler.process_due_jobs(now="2027-06-05T10:00:00Z", respect_quiet=False)
    assert res["counts"]["done"] == 1
    assert res["processed"][0]["result"]["status"] == "proposal_created"
    done = scheduler.get_job(job["id"])
    assert done["status"] == "done"
    # launching the same mission again is a fresh job only after previous is done
    again = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": mission["id"]},
                                  dedupe_key=f"mission:{mission['id']}")
    assert again["deduped"] is False and again["id"] != job["id"]


def test_quiet_hours_timezone_and_dst(env):
    summer = {"quietHours": {"timezone": "America/New_York", "start": "22:00", "end": "07:00"}}
    winter = {"quietHours": {"timezone": "America/New_York", "start": "22:00", "end": "07:00"}}
    # 03:00Z = 23:00 EDT (summer, UTC-4) -> quiet; ends 11:00Z (07:00 EDT)
    at_summer = "2027-06-05T03:00:00Z"
    assert scheduler.is_quiet_now(summer, at_summer) is True
    assert scheduler.next_quiet_end(summer, at_summer) == "2027-06-05T11:00:00Z"
    assert scheduler.is_quiet_now(summer, "2027-06-05T11:00:00Z") is False
    # 03:00Z = 22:00 EST (winter, UTC-5) -> quiet; ends 12:00Z (07:00 EST)
    at_winter = "2027-01-15T03:00:00Z"
    assert scheduler.is_quiet_now(winter, at_winter) is True
    assert scheduler.next_quiet_end(winter, at_winter) == "2027-01-15T12:00:00Z"
    # midday is not quiet
    assert scheduler.is_quiet_now(summer, "2027-06-05T16:00:00Z") is False

    job = scheduler.enqueue_job("t_sched", "mission_run", payload={"missionId": "msn_q"},
                                due_at=at_summer)
    called = []
    res = scheduler.process_due_jobs(runner=lambda j: called.append(j["id"]) or {}, now=at_summer,
                                     respect_quiet=True, brief_getter=lambda tid: summer)
    assert res["counts"]["deferred"] == 1 and called == []
    deferred = scheduler.get_job(job["id"])
    assert deferred["status"] == "queued" and deferred["attempts"] == 0
    assert deferred["dueAt"] == "2027-06-05T11:00:00Z"


def test_single_worker_lock_and_stale_recovery(env, tmp_path):
    lock = str(tmp_path / "one.lock")
    owner = scheduler.acquire_worker_lock(lock_path=lock)
    assert owner
    assert scheduler.acquire_worker_lock(lock_path=lock) is None
    assert scheduler.release_worker_lock(owner, lock_path=lock) is True
    owner2 = scheduler.acquire_worker_lock(lock_path=lock)
    assert owner2
    # another owner cannot release it
    assert scheduler.release_worker_lock("other", lock_path=lock) is False
    assert scheduler.release_worker_lock(owner2, lock_path=lock) is True
    # stale lock from a dead process is recovered
    owner3 = scheduler.acquire_worker_lock(lock_path=lock)
    old = time.time() - 500
    os.utime(lock, (old, old))
    owner4 = scheduler.acquire_worker_lock(lock_path=lock, stale_seconds=10)
    assert owner4 and owner4 != owner3


def test_worker_loop_respects_single_worker_guard(env, tmp_path):
    lock = str(tmp_path / "loop.lock")
    owner = scheduler.acquire_worker_lock(lock_path=lock)
    assert owner
    res = asyncio.run(_run_worker_with_lock(lock))
    assert res["started"] is False and res["reason"] == "another_worker_active"
    scheduler.release_worker_lock(owner, lock_path=lock)


async def _run_worker_with_lock(lock_path):
    # temporarily point default lock path at the test lock
    old = os.environ.get("TRIPWISE_AGENT_SCHEDULER_LOCK")
    os.environ["TRIPWISE_AGENT_SCHEDULER_LOCK"] = lock_path
    try:
        return await scheduler.worker_loop(initial_delay=0, interval=0, poll_interval=999)
    finally:
        if old is None:
            os.environ.pop("TRIPWISE_AGENT_SCHEDULER_LOCK", None)
        else:
            os.environ["TRIPWISE_AGENT_SCHEDULER_LOCK"] = old


def test_interval_missions_are_scheduled_and_run_when_due(env):
    from services.agent import missions as mission_service
    mission = mission_service.create_mission(
        "t_sched", kind="today_briefing",
        goal={"demoDay": 0, "demoTime": "09:00"},
        schedule={"mode": "interval", "everySeconds": 300},
    )
    assert mission["nextRunAt"] is None
    first = scheduler.tick(now="2027-06-05T10:05:00Z", poll_watches=False, respect_quiet=False)
    assert len(first["scheduledMissions"]) == 1 and first["scheduledMissions"][0]["deduped"] is False
    assert first["counts"]["done"] == 1
    after = mission_service.get_mission(mission["id"])
    assert after["lastRunAt"] is not None and after["nextRunAt"] == "2027-06-05T10:10:00Z"
    # Not due again yet; no duplicate job.
    second = scheduler.tick(now="2027-06-05T10:05:30Z", poll_watches=False, respect_quiet=False)
    assert second["scheduledMissions"] == [] and second["counts"]["done"] == 0
    # Next slot due.
    third = scheduler.tick(now="2027-06-05T10:10:01Z", poll_watches=False, respect_quiet=False)
    assert len(third["scheduledMissions"]) == 1 and third["counts"]["done"] == 1
    assert mission_service.get_mission(mission["id"])["nextRunAt"] == "2027-06-05T10:15:01Z"


def test_legacy_weather_poller_skips_trips_with_active_weather_mission(env):
    from services import watch_service
    from services.agent import missions as mission_service
    store.create_trip(sample_v2.build_sample_state("sample_migrated_poll"), label="Created", source="manual")
    watch_service.set_watch("sample_migrated_poll", True, {"precipThreshold": 0.6})
    mission_service.create_mission("sample_migrated_poll", kind="watch_weather",
                                   schedule={"mode": "while_open", "everySeconds": 3600})
    res = watch_service.poll_active_watches()
    assert res["checked"] == 0


def test_main_starts_scheduler_and_disables_old_poller(env, monkeypatch):
    import main
    monkeypatch.setenv("TRIPWISE_AGENT_ENABLED", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_SCHEDULER", "1")
    monkeypatch.setenv("TRIPWISE_AGENT_SCHEDULER_INITIAL_DELAY", "99999")
    monkeypatch.delenv("TRIPWISE_DISABLE_WATCH_POLLER", raising=False)
    with TestClient(main.app):
        assert main._agent_scheduler_task is not None
        assert main._watch_poller_task is None
    assert main._agent_scheduler_task is None
    assert main._watch_poller_task is None
