"""P3-3 Web Push subscription + VAPID encryption tests."""
import base64
import json
import os
import struct
import sys

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import notify_service, push_service, sample_v2, store
from fastapi.testclient import TestClient


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    s = str(text or "").strip()
    return base64.urlsafe_b64decode(s + "=" * ((4 - len(s) % 4) % 4))


def _new_ua_keys():
    key = ec.generate_private_key(ec.SECP256R1())
    nums = key.public_key().public_numbers()
    p256dh = _b64e(b"\x04" + nums.x.to_bytes(32, "big") + nums.y.to_bytes(32, "big"))
    auth_raw = os.urandom(16)
    return key, p256dh, _b64e(auth_raw), auth_raw


def _decrypt_push(body: bytes, ua_key, auth_raw: bytes) -> dict:
    salt = body[:16]
    rs = struct.unpack(">I", body[16:20])[0]
    idlen = body[20]
    as_pub_raw = body[21:21 + idlen]
    ct = body[21 + idlen:]
    assert rs == 4096 and idlen == 65 and as_pub_raw[0] == 0x04
    ua_pub_raw = b"\x04" + ua_key.public_key().public_numbers().x.to_bytes(32, "big") + ua_key.public_key().public_numbers().y.to_bytes(32, "big")
    as_pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub_raw)
    shared = ua_key.exchange(ec.ECDH(), as_pub)
    ikm = HKDF(algorithm=hashes.SHA256(), length=32, salt=auth_raw,
               info=b"WebPush: info\x00" + ua_pub_raw + as_pub_raw).derive(shared)
    cek = HKDF(algorithm=hashes.SHA256(), length=16, salt=salt, info=b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(algorithm=hashes.SHA256(), length=12, salt=salt, info=b"Content-Encoding: nonce\x00").derive(ikm)
    plain = AESGCM(cek).decrypt(nonce, ct, None)
    assert plain.endswith(b"\x02")
    return json.loads(plain[:-1].decode("utf-8"))


def _verify_vapid(auth_header: str) -> dict:
    assert auth_header.startswith("vapid t=")
    token = auth_header.split("t=", 1)[1].split(",", 1)[0]
    header_b64, claims_b64, sig_b64 = token.split(".")
    header = json.loads(_b64d(header_b64))
    claims = json.loads(_b64d(claims_b64))
    pub_b64 = auth_header.split("k=", 1)[1]
    pub_raw = _b64d(pub_b64)
    pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), pub_raw)
    sig = _b64d(sig_b64)
    assert len(sig) == 64
    der = encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big"))
    pub.verify(der, f"{header_b64}.{claims_b64}".encode("ascii"), ec.ECDSA(hashes.SHA256()))
    assert header["alg"] == "ES256" and header["typ"] == "JWT"
    assert claims["exp"] > 0 and claims["sub"].startswith("mailto:")
    return claims


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIPWISE_DB", str(tmp_path / "tripwise.db"))
    monkeypatch.setenv("TRIPWISE_UPLOADS", str(tmp_path / "uploads"))
    monkeypatch.setenv("TRIPWISE_FAKE_NOW", "2027-06-05T10:00:00Z")
    monkeypatch.setenv("TRIPWISE_DISABLE_WATCH_POLLER", "1")
    monkeypatch.delenv("TRIPWISE_SMTP_HOST", raising=False)
    monkeypatch.delenv("TRIPWISE_NOTIFY_EMAIL_TO", raising=False)
    monkeypatch.delenv("TRIPWISE_ACCESS_PASSWORD", raising=False)
    monkeypatch.delenv("TRIPWISE_VAPID_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("TRIPWISE_VAPID_PRIVATE_KEY", raising=False)
    store.init_db()
    store.create_trip(sample_v2.build_sample_state("t_push"), label="Created")
    return tmp_path


def test_subscribe_unsubscribe_and_vapid_public_key(env):
    from main import app
    with TestClient(app) as client:
        r = client.get("/api/push/public-key")
        assert r.status_code == 200
        pub = r.json()["publicKey"]
        assert len(_b64d(pub)) == 65 and _b64d(pub)[0] == 0x04
        # stable across calls
        assert client.get("/api/push/public-key").json()["publicKey"] == pub
        _, p256dh, auth, _ = _new_ua_keys()
        sub = {"endpoint": "https://push.example.test/send/abc", "keys": {"p256dh": p256dh, "auth": auth}}
        r = client.post("/api/trips/t_push/push/subscribe", json={"subscription": sub})
        assert r.status_code == 200 and r.json()["subscribed"] is True and r.json()["count"] == 1
        # re-subscribe same endpoint updates instead of duplicating
        r2 = client.post("/api/trips/t_push/push/subscribe", json={"subscription": sub})
        assert r2.status_code == 200 and r2.json()["count"] == 1
        status = client.get("/api/trips/t_push/push/status").json()
        assert status["count"] == 1 and len(status["subscriptions"]) == 1
        # invalid payloads rejected
        assert client.post("/api/trips/t_push/push/subscribe", json={"subscription": {"endpoint": "ftp://x", "keys": sub["keys"]}}).status_code == 422
        assert client.post("/api/trips/t_push/push/subscribe", json={"subscription": {"endpoint": "https://x.test/a", "keys": {"p256dh": "abc", "auth": auth}}}).status_code == 422
        assert client.post("/api/trips/t_push/push/unsubscribe", json={"endpoint": sub["endpoint"]}).json()["count"] == 0


def test_push_delivery_encrypts_payload_and_signs_vapid(env, monkeypatch):
    from main import app
    ua_key, p256dh, auth, auth_raw = _new_ua_keys()
    endpoint = "https://push.example.test/send/xyz"
    calls = []

    def fake_post(url, headers, body):
        calls.append((url, headers, body))
        return 201, ""

    monkeypatch.setattr(push_service, "_post_push", fake_post)
    with TestClient(app) as client:
        sub = {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}
        assert client.post("/api/trips/t_push/push/subscribe", json={"subscription": sub}).status_code == 200
        r = client.post("/api/trips/t_push/push/test", json={"title": "Hello", "body": "Push body"})
        assert r.status_code == 200 and r.json()["ok"] is True and r.json()["sent"] == 1
        assert len(calls) == 1
        url, headers, body = calls[0]
        assert url == endpoint and headers["Content-Encoding"] == "aes128gcm"
        claims = _verify_vapid(headers["Authorization"])
        assert claims["aud"] == "https://push.example.test"
        payload = _decrypt_push(body, ua_key, auth_raw)
        assert payload == {"title": "Hello", "body": "Push body", "url": "/"}
        # status records success
        status = client.get("/api/trips/t_push/push/status").json()
        assert status["subscriptions"][0]["lastSuccessAt"] != ""
        # push channel listed as configured once subscribed
        notes = client.get("/api/trips/t_push/notifications").json()
        assert notes["channels"]["push"]["configured"] is True and notes["channels"]["push"]["subscriptions"] == 1


def test_push_channel_uses_outbox_dedupe_and_removes_expired(env, monkeypatch):
    from main import app
    ua_key, p256dh, auth, _ = _new_ua_keys()
    endpoint = "https://push.example.test/send/expiring"
    calls = []

    def fake_post(url, headers, body):
        calls.append(url)
        return 410, "gone"

    monkeypatch.setattr(push_service, "_post_push", fake_post)
    with TestClient(app) as client:
        sub = {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}
        client.post("/api/trips/t_push/push/subscribe", json={"subscription": sub})
        rows = notify_service.notify_event("t_push", "ev-push-1", "Rain alert", "Rain likely", {"source": "live"})
        assert calls == [endpoint]
        emailish = [r for r in rows if r.get("channel") == "push"]
        assert emailish and emailish[0]["status"] == "failed"
        # expired endpoint removed after 410
        assert client.get("/api/trips/t_push/push/status").json()["count"] == 0
        # repeating the same event does not deliver again (outbox deduped)
        notify_service.notify_event("t_push", "ev-push-1", "Rain alert", "Rain likely", {"source": "live"})
        assert len(calls) == 1
        # new subscription + matching event succeeds
        ok_calls = []
        monkeypatch.setattr(push_service, "_post_push", lambda url, headers, body: ok_calls.append(url) or (201, ""))
        client.post("/api/trips/t_push/push/subscribe", json={"subscription": {**sub, "endpoint": "https://push.example.test/send/good"}})
        notify_service.notify_event("t_push", "ev-push-2", "Gate changed", "Gate B12", {"source": "manual"})
        assert ok_calls == ["https://push.example.test/send/good"]
        push_notes = [n for n in notify_service.list_notifications("t_push") if n["channel"] == "push"]
        assert any(n["status"] == "sent" and n["title"] == "Gate changed" for n in push_notes)
