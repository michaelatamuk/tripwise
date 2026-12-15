"""Web Push subscriptions + VAPID sender (P3-3).

Implements the browser Web Push protocol locally: VAPID ES256 auth header and
aes128gcm payload encryption (RFC 8291 / RFC 8188), stored subscription records
per trip, and a small HTTP delivery wrapper that tests can mock.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
import struct
from typing import Any
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from services import clock, store
from services.errors import TripWiseError

_VAPID_PUBLIC_KEY = "vapid_public_key"
_VAPID_PRIVATE_KEY = "vapid_private_key"
_VAPID_SUBJECT_KEY = "vapid_subject"


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    s = str(text or "").strip()
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + pad)


def vapid_keys() -> dict[str, str]:
    """Return the server VAPID key pair (generated on first use, or from env)."""
    env_pub = os.environ.get("TRIPWISE_VAPID_PUBLIC_KEY", "").strip()
    env_priv = os.environ.get("TRIPWISE_VAPID_PRIVATE_KEY", "").strip()
    if env_pub and env_priv:
        subject = os.environ.get("TRIPWISE_VAPID_SUBJECT", "").strip() or "mailto:push@tripwise.local"
        return {"publicKey": env_pub, "privateKey": env_priv, "subject": subject}
    store.init_db()
    settings = store.get_settings()
    pub = settings.get(_VAPID_PUBLIC_KEY)
    priv = settings.get(_VAPID_PRIVATE_KEY)
    subject = os.environ.get("TRIPWISE_VAPID_SUBJECT", "").strip() or settings.get(_VAPID_SUBJECT_KEY) or "mailto:push@tripwise.local"
    if not (isinstance(pub, str) and pub and isinstance(priv, str) and priv):
        key = ec.generate_private_key(ec.SECP256R1())
        nums = key.public_key().public_numbers()
        pub_raw = b"\x04" + nums.x.to_bytes(32, "big") + nums.y.to_bytes(32, "big")
        priv_raw = key.private_numbers().private_value.to_bytes(32, "big")
        pub = _b64e(pub_raw)
        priv = _b64e(priv_raw)
        store.set_setting(_VAPID_PUBLIC_KEY, pub)
        store.set_setting(_VAPID_PRIVATE_KEY, priv)
        store.set_setting(_VAPID_SUBJECT_KEY, subject)
    return {"publicKey": pub, "privateKey": priv, "subject": subject}


def _vapid_authorization(endpoint: str) -> str:
    keys = vapid_keys()
    parsed = urlparse(endpoint)
    aud = f"{parsed.scheme}://{parsed.netloc}"
    now = int(clock.now().timestamp())
    header = {"typ": "JWT", "alg": "ES256"}
    claims = {"aud": aud, "exp": now + 12 * 3600, "sub": keys["subject"]}
    signing_input = f"{_b64e(json.dumps(header, separators=(',', ':')).encode())}.{_b64e(json.dumps(claims, separators=(',', ':')).encode())}"
    d = int.from_bytes(_b64d(keys["privateKey"]), "big")
    priv = ec.derive_private_key(d, ec.SECP256R1())
    der = priv.sign(signing_input.encode("ascii"), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    jwt = f"{signing_input}.{_b64e(sig)}"
    return f"vapid t={jwt}, k={keys['publicKey']}"


def encrypt_payload(payload: bytes, p256dh: str, auth: str) -> bytes:
    """Encrypt a payload for one PushSubscription using aes128gcm (RFC 8291)."""
    ua_pub_raw = _b64d(p256dh)
    auth_secret = _b64d(auth)
    if len(ua_pub_raw) != 65 or ua_pub_raw[0] != 0x04:
        raise TripWiseError("Invalid push subscription public key", code="invalid_schema", status_code=422)
    if len(auth_secret) < 16:
        raise TripWiseError("Invalid push subscription auth secret", code="invalid_schema", status_code=422)
    ua_pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub_raw)
    as_priv = ec.generate_private_key(ec.SECP256R1())
    as_nums = as_priv.public_key().public_numbers()
    as_pub_raw = b"\x04" + as_nums.x.to_bytes(32, "big") + as_nums.y.to_bytes(32, "big")
    shared = as_priv.exchange(ec.ECDH(), ua_pub)
    key_info = b"WebPush: info\x00" + ua_pub_raw + as_pub_raw
    ikm = HKDF(algorithm=hashes.SHA256(), length=32, salt=auth_secret, info=key_info).derive(shared)
    salt = os.urandom(16)
    cek = HKDF(algorithm=hashes.SHA256(), length=16, salt=salt,
               info=b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(algorithm=hashes.SHA256(), length=12, salt=salt,
                 info=b"Content-Encoding: nonce\x00").derive(ikm)
    ciphertext = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)
    rs = struct.pack(">I", 4096)
    header = salt + rs + bytes([len(as_pub_raw)]) + as_pub_raw
    return header + ciphertext


def _post_push(endpoint: str, headers: dict[str, str], body: bytes) -> tuple[int, str]:
    """HTTP POST to the browser push service. Patched in tests."""
    resp = httpx.post(endpoint, content=body, headers=headers, timeout=10.0)
    return resp.status_code, (resp.text or "")[:300]


def _validate_subscription(subscription: dict[str, Any]) -> dict[str, str]:
    if not isinstance(subscription, dict):
        raise TripWiseError("subscription object is required", code="invalid_schema", status_code=422)
    endpoint = str(subscription.get("endpoint") or "").strip()
    keys = subscription.get("keys") if isinstance(subscription.get("keys"), dict) else {}
    p256dh = str(keys.get("p256dh") or "").strip()
    auth = str(keys.get("auth") or "").strip()
    parsed = urlparse(endpoint)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise TripWiseError("subscription.endpoint must be a valid URL", code="invalid_schema", status_code=422)
    if len(endpoint) > 2048:
        raise TripWiseError("subscription.endpoint is too long", code="invalid_schema", status_code=422)
    try:
        pub = _b64d(p256dh)
        secret = _b64d(auth)
    except Exception as exc:
        raise TripWiseError("subscription keys must be base64url encoded", code="invalid_schema", status_code=422) from exc
    if len(pub) != 65 or pub[0] != 0x04:
        raise TripWiseError("subscription.keys.p256dh is invalid", code="invalid_schema", status_code=422)
    if len(secret) < 16:
        raise TripWiseError("subscription.keys.auth is invalid", code="invalid_schema", status_code=422)
    return {"endpoint": endpoint, "p256dh": p256dh, "auth": auth}


def subscribe(trip_id: str, subscription: dict[str, Any], user_agent: str = "") -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    s = _validate_subscription(subscription)
    now = clock.iso()
    sid = secrets.token_hex(12)
    with store.tx() as conn:
        conn.execute(
            "INSERT INTO push_subscriptions(id, trip_id, endpoint, p256dh, auth, user_agent, created_at, updated_at, last_success_at, last_error) "
            "VALUES(?,?,?,?,?,?,?,?,'','') "
            "ON CONFLICT(endpoint) DO UPDATE SET trip_id=excluded.trip_id, p256dh=excluded.p256dh, auth=excluded.auth, "
            "user_agent=excluded.user_agent, updated_at=excluded.updated_at, last_error=''",
            (sid, trip_id, s["endpoint"], s["p256dh"], s["auth"], str(user_agent or "")[:200], now, now),
        )
        row = conn.execute("SELECT id, created_at FROM push_subscriptions WHERE endpoint=?", (s["endpoint"],)).fetchone()
    return {"subscribed": True, "subscriptionId": row["id"], "createdAt": row["created_at"], "count": count_subscriptions(trip_id)}


def unsubscribe(trip_id: str, endpoint: str) -> dict[str, Any]:
    store.init_db()
    store.get_trip_state(trip_id)
    endpoint = str(endpoint or "").strip()
    if not endpoint:
        raise TripWiseError("endpoint is required", code="invalid_schema", status_code=422)
    with store.tx() as conn:
        cur = conn.execute("DELETE FROM push_subscriptions WHERE trip_id=? AND endpoint=?", (trip_id, endpoint))
        removed = cur.rowcount
    return {"unsubscribed": bool(removed), "count": count_subscriptions(trip_id)}


def _row_to_sub(row) -> dict[str, Any]:
    return {"id": row["id"], "tripId": row["trip_id"], "endpoint": row["endpoint"], "p256dh": row["p256dh"],
            "auth": row["auth"], "createdAt": row["created_at"], "updatedAt": row["updated_at"],
            "lastSuccessAt": row["last_success_at"], "lastError": row["last_error"]}


def list_subscriptions(trip_id: str) -> list[dict[str, Any]]:
    store.init_db()
    conn = store.connect()
    try:
        rows = conn.execute("SELECT * FROM push_subscriptions WHERE trip_id=? ORDER BY created_at ASC", (trip_id,)).fetchall()
        return [_row_to_sub(r) for r in rows]
    finally:
        conn.close()


def count_subscriptions(trip_id: str | None = None) -> int:
    store.init_db()
    conn = store.connect()
    try:
        if trip_id:
            row = conn.execute("SELECT COUNT(*) AS n FROM push_subscriptions WHERE trip_id=?", (trip_id,)).fetchone()
        else:
            row = conn.execute("SELECT COUNT(*) AS n FROM push_subscriptions").fetchone()
        return int(row["n"] or 0)
    finally:
        conn.close()


def _update_subscription_state(sub_id: str, ok: bool, error: str = "") -> None:
    now = clock.iso()
    with store.tx() as conn:
        if ok:
            conn.execute("UPDATE push_subscriptions SET last_success_at=?, last_error='', updated_at=? WHERE id=?",
                         (now, now, sub_id))
        else:
            conn.execute("UPDATE push_subscriptions SET last_error=?, updated_at=? WHERE id=?", (error[:200], now, sub_id))


def _delete_subscription(sub_id: str) -> None:
    with store.tx() as conn:
        conn.execute("DELETE FROM push_subscriptions WHERE id=?", (sub_id,))


def send_to_subscription(sub: dict[str, Any], payload: dict[str, Any]) -> tuple[bool, str, bool]:
    """Send one encrypted push message. Returns (ok, detail, should_delete)."""
    endpoint = sub["endpoint"]
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if len(data) > 3000:
        data = json.dumps({"title": payload.get("title", "TripWise"), "body": str(payload.get("body", ""))[:300],
                           "url": payload.get("url", "/")}).encode("utf-8")
    try:
        body = encrypt_payload(data, sub["p256dh"], sub["auth"])
        auth = _vapid_authorization(endpoint)
        headers = {
            "Authorization": auth,
            "Content-Encoding": "aes128gcm",
            "Content-Type": "application/octet-stream",
            "TTL": "3600",
            "Urgency": "normal",
        }
        status, text = _post_push(endpoint, headers, body)
    except Exception as exc:
        return False, f"push error: {exc}", False
    if 200 <= status < 300:
        return True, f"http {status}", False
    if status in (404, 410):
        return False, f"subscription expired (http {status})", True
    return False, f"http {status}: {text}" if text else f"http {status}", False


def send_to_trip(trip_id: str, title: str, body: str, url: str = "/") -> dict[str, Any]:
    """Deliver a push notification to every subscribed device of a trip."""
    store.init_db()
    subs = list_subscriptions(trip_id)
    results: list[dict[str, Any]] = []
    sent = 0
    for sub in subs:
        ok, detail, remove = send_to_subscription(sub, {"title": title, "body": body, "url": url})
        if ok:
            sent += 1
            _update_subscription_state(sub["id"], True)
        else:
            if remove:
                _delete_subscription(sub["id"])
            else:
                _update_subscription_state(sub["id"], False, detail)
        results.append({"subscriptionId": sub["id"], "ok": ok, "detail": detail})
    if not subs:
        return {"ok": False, "sent": 0, "total": 0, "detail": "No push subscriptions for this trip", "results": []}
    detail = f"sent to {sent}/{len(subs)} device(s)" if sent else (results[0]["detail"] if results else "push failed")
    return {"ok": sent > 0, "sent": sent, "total": len(subs), "detail": detail, "results": results}


def deliver(trip_id: str, title: str, body: str, meta: dict[str, Any] | None = None) -> tuple[bool, str]:
    """Notification outbox entry point for channel='push'."""
    url = "/"
    if isinstance(meta, dict) and meta.get("url"):
        url = str(meta.get("url"))
    res = send_to_trip(trip_id, title, body, url)
    return bool(res["ok"]), str(res["detail"])
