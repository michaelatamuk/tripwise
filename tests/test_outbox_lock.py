"""P3-2 single-leader lock + row claim tests for the notification outbox."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import notify_service, sample_v2, store


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.setenv("TRIPWISE_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("TRIPWISE_SMTP_PORT", "587")
    monkeypatch.setenv("TRIPWISE_SMTP_FROM", "bot@example.com")
    monkeypatch.setenv("TRIPWISE_NOTIFY_EMAIL_TO", "me@example.com")
    monkeypatch.delenv("TRIPWISE_NOTIFY_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_lock"), label="Created")
    return tmp_path


def test_single_leader_lock_blocks_second_worker_and_expires(env, monkeypatch):
    notify_service.store.init_db()
    owner = notify_service.acquire_worker_lock(owner="worker-a", ttl_seconds=60)
    assert owner == "worker-a"
    # second leader is refused while the lease is held
    assert notify_service.acquire_worker_lock(owner="worker-b", ttl_seconds=60) is None
    lock = notify_service.get_worker_lock()
    assert lock["owner"] == "worker-a" and lock["expiresAt"]
    # another worker's release cannot clear this lock
    assert notify_service.release_worker_lock(owner="worker-b") is False
    assert notify_service.get_worker_lock()["owner"] == "worker-a"
    # after the lease expires, a new leader can take over
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:01:01Z")
    assert notify_service.acquire_worker_lock(owner="worker-b", ttl_seconds=60) == "worker-b"
    assert notify_service.get_worker_lock()["owner"] == "worker-b"
    assert notify_service.release_worker_lock(owner="worker-b") is True
    assert notify_service.get_worker_lock() is None


def test_process_outbox_skips_when_another_leader_holds_lock_and_releases_after(env, monkeypatch):
    sends = []
    monkeypatch.setattr(notify_service, "_deliver_email", lambda s, b: sends.append(s) or (True, "sent"))
    # Queue a row without processing it yet: fail first attempt while holding the lock ourselves
    notify_service.acquire_worker_lock(owner="other-leader", ttl_seconds=300)
    oid = notify_service._enqueue_outbox("t_lock", "ev-lock-1", "email", "t_lock:ev-lock-1:email", "Alert", "Body", {})
    assert oid
    # while another leader holds the lock, process_outbox does nothing and sends nothing
    assert notify_service.process_outbox() == [] and sends == []
    assert notify_service.list_outbox("t_lock")[0]["status"] == "pending"
    # release the old leader; next call acquires the lock, sends once, and releases the lock
    notify_service.release_worker_lock(owner="other-leader")
    made = notify_service.process_outbox(worker_id="worker-1")
    assert len(made) == 1 and made[0]["status"] == "sent" and sends == ["Alert"]
    assert notify_service.get_worker_lock() is None
    # calling again does not resend and does not create a duplicate notification
    assert notify_service.process_outbox() == [] and sends == ["Alert"]
    notes = [n for n in notify_service.list_notifications("t_lock") if n["channel"] == "email"]
    assert len(notes) == 1


def test_expired_row_claim_is_recovered_after_worker_crash(env, monkeypatch):
    sends = []
    monkeypatch.setattr(notify_service, "_deliver_email", lambda s, b: sends.append(s) or (True, "sent"))
    oid = notify_service._enqueue_outbox("t_lock", "ev-crash", "email", "t_lock:ev-crash:email", "Crash test", "Body", {})
    # Simulate a crashed worker that claimed the row and never finished
    with store.tx() as conn:
        conn.execute(
            "UPDATE notification_outbox SET claimed_by='dead-worker', claimed_until=?, attempts=1 WHERE id=?",
            ("2027-06-05T10:00:30Z", oid),
        )
    # While the dead worker's claim is still fresh the row is skipped
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:10Z")
    assert notify_service.process_outbox() == [] and sends == []
    # After the claim lease expires, the next leader recovers and sends it exactly once
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:02:30Z")
    made = notify_service.process_outbox(worker_id="recovery-worker")
    assert len(made) == 1 and made[0]["status"] == "sent" and sends == ["Crash test"]
    box = notify_service.list_outbox("t_lock")
    assert box[0]["status"] == "sent" and box[0]["attempts"] == 2
    # claim fields are cleared and no further delivery happens
    conn = store.connect()
    row = conn.execute("SELECT claimed_by, claimed_until FROM notification_outbox WHERE id=?", (oid,)).fetchone()
    conn.close()
    assert row["claimed_by"] == "" and row["claimed_until"] == ""
    assert notify_service.process_outbox() == [] and sends == ["Crash test"]


def test_row_claimed_by_other_worker_is_skipped_even_under_same_leader(env, monkeypatch):
    sends = []
    monkeypatch.setattr(notify_service, "_deliver_email", lambda s, b: sends.append(s) or (True, "sent"))
    oid = notify_service._enqueue_outbox("t_lock", "ev-claim", "email", "t_lock:ev-claim:email", "Claim test", "Body", {})
    with store.tx() as conn:
        conn.execute("UPDATE notification_outbox SET claimed_by='someone-else', claimed_until='2027-06-05T10:05:00Z' WHERE id=?", (oid,))
    assert notify_service.process_outbox() == [] and sends == []
    # row becomes claimable after the claim lease passes
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:05:01Z")
    made = notify_service.process_outbox()
    assert len(made) == 1 and sends == ["Claim test"]
