import pytest

from core import db
from core.notify import push


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(push, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(push, "secret", lambda k, required=False: "")
    c = db.connect(tmp_path / "p.sqlite")
    db.init(c)
    return c


SUB = {"endpoint": "https://push.example/abc", "keys": {"p256dh": "BPk", "auth": "a1"}}


def test_key_generated_once_and_public_key_shape(conn, tmp_path):
    k1 = push.ensure_private_key()
    assert (tmp_path / ".env").read_text().strip() == f"VAPID_PRIVATE_KEY={k1}"
    push.secret = lambda k, required=False: k1 if k == "VAPID_PRIVATE_KEY" else ""  # now "configured"
    assert push.ensure_private_key() == k1
    pub = push.public_key()
    assert 85 <= len(pub) <= 88 and "=" not in pub  # 65 raw bytes, base64url


def test_subscribe_send_and_prune(conn, monkeypatch):
    with pytest.raises(ValueError):
        push.subscribe(conn, {"endpoint": "http://x"})
    assert push.subscribe(conn, SUB, "iPhone") == 1
    assert push.subscribe(conn, SUB, "iPhone again") == 1  # same endpoint, updated
    sent = []
    monkeypatch.setattr(push, "SENDER", lambda s, p: sent.append((s["endpoint"], p)))
    assert push.send(conn, "T", "B", url="mailbox.html#m1", tag="mail-1", log=lambda *_: None) == (1, 0)
    assert sent[0][0] == SUB["endpoint"] and '"mail-1"' in sent[0][1]

    class Gone(Exception):
        class response:
            status_code = 410

    monkeypatch.setattr(push, "SENDER", lambda s, p: (_ for _ in ()).throw(Gone()))
    assert push.send(conn, "T", "B", log=lambda *_: None) == (0, 1)
    assert push.subscriptions(conn) == []  # pruned
    past = push.history(conn)  # every push is kept, delivered or not
    assert [(p["title"], p["delivered"], p["failed"]) for p in past] == [("T", 0, 1), ("T", 1, 0)] and past[1]["tag"] == "mail-1"
