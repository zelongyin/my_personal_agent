"""Web Push to the owner's installed app (iOS/Android home-screen PWA, desktop browsers).

Keys: one VAPID key pair; the private key lives in .env (VAPID_PRIVATE_KEY, base64url raw P-256 scalar) and is
generated on first use. Subscriptions: push_subscriptions table, dropped when the push service says gone.
"""
from __future__ import annotations

import base64
import json
import sqlite3

from core.config import ROOT, env, secret

ENV_FILE = ROOT / ".env"
TTL = 6 * 3600


def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def ensure_private_key() -> str:
    """Return the base64url raw private key, generating and appending it to .env once."""
    key = secret("VAPID_PRIVATE_KEY")
    if key:
        return key
    from cryptography.hazmat.primitives.asymmetric import ec

    priv = ec.generate_private_key(ec.SECP256R1())
    key = _b64url(priv.private_numbers().private_value.to_bytes(32, "big"))
    text = ENV_FILE.read_text() if ENV_FILE.exists() else ""
    ENV_FILE.write_text(text.rstrip("\n") + f"\nVAPID_PRIVATE_KEY={key}\n")
    env.cache_clear() if hasattr(env, "cache_clear") else None
    return key


def vapid():
    from py_vapid import Vapid

    return Vapid.from_raw(ensure_private_key().encode())


def public_key() -> str:
    """applicationServerKey for PushManager.subscribe: base64url of the uncompressed P-256 point."""
    from cryptography.hazmat.primitives import serialization

    pub = vapid().public_key
    return _b64url(pub.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))


def subscribe(conn: sqlite3.Connection, sub: dict, label: str = "") -> int:
    endpoint = sub.get("endpoint") or ""
    if not endpoint.startswith("https://") or not (sub.get("keys") or {}).get("p256dh") or not sub["keys"].get("auth"):
        raise ValueError("not a PushSubscription")
    conn.execute("INSERT INTO push_subscriptions(endpoint, sub, label) VALUES (?,?,?)"
                 " ON CONFLICT(endpoint) DO UPDATE SET sub=excluded.sub, label=excluded.label, failures=0",
                 (endpoint, json.dumps(sub), label[:200]))
    conn.commit()
    return conn.execute("SELECT COUNT(*) FROM push_subscriptions").fetchone()[0]


def unsubscribe(conn: sqlite3.Connection, endpoint: str) -> None:
    conn.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))
    conn.commit()


def subscriptions(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT id, endpoint, label, created_at, last_ok_at, failures FROM push_subscriptions ORDER BY id")]


SENDER = None  # tests inject a callable(sub_dict, payload_str) -> None / raises


def _send_one(sub: dict, payload: str) -> None:
    if SENDER:
        return SENDER(sub, payload)
    from pywebpush import webpush

    webpush(subscription_info=sub, data=payload, vapid_private_key=vapid(), ttl=TTL,
            vapid_claims={"sub": f"mailto:{secret('GMAIL_ADDRESS') or 'owner@example.com'}"})


def send(conn: sqlite3.Connection, title: str, body: str, url: str = "", tag: str = "", log=print) -> tuple[int, int]:
    """Push one notification to every subscription. Returns (delivered, failed). Gone subscriptions are removed."""
    payload = json.dumps({"title": title, "body": body, "url": url, "tag": tag}, ensure_ascii=False)
    ok = failed = 0
    for r in conn.execute("SELECT id, endpoint, sub FROM push_subscriptions").fetchall():
        try:
            _send_one(json.loads(r["sub"]), payload)
            conn.execute("UPDATE push_subscriptions SET last_ok_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), failures = 0 WHERE id = ?", (r["id"],))
            ok += 1
        except Exception as e:  # noqa: BLE001
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status in (404, 410):
                conn.execute("DELETE FROM push_subscriptions WHERE id = ?", (r["id"],))
                log(f"  push: subscription gone ({status}), removed")
            else:
                conn.execute("UPDATE push_subscriptions SET failures = failures + 1 WHERE id = ?", (r["id"],))
                log(f"  push failed: {type(e).__name__}: {str(e)[:120]}")
            failed += 1
    log_id = 0
    try:  # the record of past notifications (Settings, Notifications); a database from before it just skips this
        log_id = conn.execute("INSERT INTO push_log(title, body, url, tag, delivered, failed) VALUES (?,?,?,?,?,?)",
                              (title, body, url or None, tag or None, ok, failed)).lastrowid or 0
    except sqlite3.OperationalError:
        pass
    conn.commit()
    _tell(conn, log_id, title, body, url, tag, ok, failed, log)
    return ok, failed


def _tell(conn, log_id, title, body, url, tag, ok, failed, log) -> None:
    """Send push.sent (core/signals.py) and deliver it at once, so a chat can keep a copy of every push. Never stops a push."""
    if not log_id:  # a database without push_log is an old one or a test's: nothing to say
        return
    try:
        from core import signals

        sid = signals.send(conn, "push.sent", {"log_id": int(log_id), "title": (title or "")[:300], "body": (body or "")[:1000],
                                               "url": (url or "")[:300], "tag": (tag or "")[:120], "delivered": ok, "failed": failed},
                           sender="push", origin="outside", record="push_log", key=f"push-{log_id}")
        if sid:
            signals.deliver(conn, kinds=["push.sent"], log=lambda *_: None)
    except Exception as e:  # noqa: BLE001
        log(f"  push: push.sent not sent: {type(e).__name__}: {e}")


def history(conn: sqlite3.Connection, limit: int = 100) -> list[dict]:
    """The pushes sent, newest first."""
    try:
        return [dict(r) for r in conn.execute("SELECT id, title, body, url, tag, delivered, failed, at FROM push_log ORDER BY id DESC LIMIT ?",
                                              (max(1, min(500, int(limit))),))]
    except sqlite3.OperationalError:
        return []
