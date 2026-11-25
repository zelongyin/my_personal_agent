"""Which model answers in the owl's chat (route.py): the owner's pick, Auto's router and its cache rule, Redo with Opus."""
from __future__ import annotations

import datetime as dt

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.active import reply, route, store
from apps.briefing import chat as bchat
from core import db
from core.db import kv_set
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "r.sqlite")
    db.init(c)
    store.set_on(c, True)
    return c


@pytest.fixture
def named(monkeypatch):
    """A stand-in chat model that says which model it is, and records what it was sent."""
    seen = []

    class Named(bchat.MockChat):
        def __init__(self, model):
            self.model = model

        def reply(self, system, messages, conn=None, **kw):
            seen.append({"model": self.model, "messages": messages})
            r = super().reply(system, messages, conn, **kw)
            r.text, r.model = f"{route.short(self.model)} says: {r.text}", self.model
            return r

    monkeypatch.setattr(bchat, "make_chat", lambda dry, m, e: Named(m))
    return seen


def test_the_pick_and_autos_router(conn, monkeypatch):
    assert route.picked(conn) == "sonnet"  # app.yaml's reply.pick until the owner picks
    assert route.choose(conn, "anything", False) == (route.SONNET, "you picked Sonnet")
    kv_set(conn, route.PICK_KEY, "opus")
    assert route.choose(conn, "anything", False)[0] == route.OPUS
    kv_set(conn, route.PICK_KEY, "auto")
    monkeypatch.setattr(route, "ROUTER", lambda q, pic, ex: ("sonnet", "a quick reminder", {"cost_usd": 0.0001}))
    assert route.choose(conn, "remind me at 3", False) == (route.SONNET, "Auto: a quick reminder")
    row = conn.execute("SELECT kind, outcome, note, prompt FROM active_calls WHERE kind = 'route' ORDER BY id DESC").fetchone()
    assert (row["outcome"], row["note"], row["prompt"]) == ("sonnet", "a quick reminder", "remind me at 3")
    # only Opus still has the chat cached: a warm Opus costs less than a cold Sonnet
    store.record_call(conn, "reply", "reply", model=route.OPUS)
    m, why = route.choose(conn, "remind me at 4", False)
    assert m == route.OPUS and "still has the chat cached" in why
    later = store.utcnow() + dt.timedelta(minutes=70)  # the hour-long cache has run out: back to Sonnet
    assert route.choose(conn, "remind me at 5", False, now=later)[0] == route.SONNET
    # a router that fails or answers badly: Opus, which is never the worse answer
    monkeypatch.setattr(route, "ROUTER", lambda q, pic, ex: (_ for _ in ()).throw(OSError("offline")))
    assert route.choose(conn, "x", False) == (route.OPUS, "Auto: the router could not be reached")
    monkeypatch.setattr(route, "ROUTER", lambda q, pic, ex: ("gpt", "?", {}))
    assert route.choose(conn, "x", False) == (route.OPUS, "Auto: the router was unsure")


def test_answers_say_which_model_and_redo_asks_opus(conn, monkeypatch, named):
    kv_set(conn, route.PICK_KEY, "auto")
    monkeypatch.setattr(route, "ROUTER", lambda q, pic, ex: ("sonnet", "a quick fact", {}))
    out = reply.say(conn, "When is the AMO seminar?", dry=True)
    first = next(m for m in out["messages"] if m["role"] == "reply")
    assert first["model"] == route.SONNET and first["route"] == "Auto: a quick fact" and named[-1]["model"] == route.SONNET
    owners = [m["id"] for m in store.thread(conn) if m["role"] == "owner"]
    out = reply.redo(conn, first["id"], dry=True)
    answers = [m for m in out["messages"] if m["role"] == "reply"]
    assert [a["model"] for a in answers] == [route.SONNET, route.OPUS] and answers[-1]["route"] == "Redo with Opus"
    assert [m["id"] for m in store.thread(conn) if m["role"] == "owner"] == owners  # the question is not written twice
    sent = " ".join(str(x.get("content")) for x in named[-1]["messages"])
    assert "Sonnet says" not in sent and "When is the AMO seminar?" in sent  # the chat as it was before the first answer
    assert "redo of #" in conn.execute("SELECT note FROM active_calls WHERE kind = 'reply' ORDER BY id DESC").fetchone()["note"]
    assert "When is the AMO seminar?" in route.examples(conn)  # Auto's router learns from redos
    with pytest.raises(reply.ReplyError):
        reply.redo(conn, owners[0], dry=True)  # a question is not an answer


@pytest.fixture
def client(tmp_path, monkeypatch, named):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    store.set_on(c, True)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))

    class S:
        owner_login = "owner@example.com"

    monkeypatch.setattr(core.auth, "settings", lambda: S())
    return TestClient(api.app)


def test_routes(client):
    assert client.post("/api/active/answer-model", json={"model": "opus"}).status_code == 403
    assert client.post("/api/active/answer-model", json={"model": "gpt"}, headers=OWNER).status_code == 422
    j = client.post("/api/active/answer-model", json={"model": "opus"}, headers=OWNER).json()
    assert j["answer_model"] == "opus" and j["messages"][-1]["text"] == "Answers now come from Opus."
    assert client.post("/api/active/redo", json={"message_id": 999}, headers=OWNER).status_code == 422
