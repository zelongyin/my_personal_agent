"""The Home feed (wiki/notes/home-feed.md): the owl's posts carry a headline, a picture, asks and a bell when pushed;
each has a thread where the owner comments, taps an action, and the owl answers or adds news on the same topic."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.active import store, think
from apps.briefing import chat as bchat
from core import db
from core.notify import push
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "f.sqlite")
    db.init(c)
    c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash, raw) VALUES"
              " (7, 'digest', 'rss', 'x7', 'https://news.test/a', 'Robot dogs win the DARPA triage', 'h7', ?)",
              (json.dumps({"extra": {"image": "https://cdn.test/robot.jpg"}}),))
    c.commit()
    return c


@pytest.fixture
def pushed(monkeypatch):
    sent = []

    def fake(conn, title, body, url="", tag="", log=print):
        sent.append({"title": title, "body": body, "url": url, "tag": tag})
        return 1, 0

    monkeypatch.setattr(push, "send", fake)
    return sent


def thought(**kw):
    base = {"say": "", "topic": "", "title": "", "refs": [], "changed": "", "look": [], "next": "done", "minutes": 0, "left": [],
            "headline": "", "push": False, "asks": []}
    return think.Thought(**{**base, **kw})


CALL = think.Call(text="{}", model="claude-opus-5-5", tokens_in=100, tokens_out=20, cost_usd=0.01)


def test_a_post_has_a_headline_a_picture_asks_and_a_bell(conn, pushed):
    t = thought(say="DARPA's disaster triage went to robot dogs and drones. Worth a look for your autonomy reading.", topic="darpa",
                title="DARPA triage", headline="Robot dogs win DARPA's disaster triage", push=True, asks=["Read it for me", "Why care?", "x"])
    mid = think.post(conn, t, ["item:7"], 1, CALL, store.cfg())
    p = store.post(conn, mid)
    assert (p["headline"], p["pic"], p["asks"], p["pushed"]) == ("Robot dogs win DARPA's disaster triage", "https://cdn.test/robot.jpg",
                                                                 ["Read it for me", "Why care?"], True)
    assert pushed == [{"title": "🦉 Robot dogs win DARPA's disaster triage", "body": t.say[:180], "url": f"index.html#post-{mid}",
                       "tag": f"post-{mid}"}]
    for i in range(5):  # three pushes a day at most
        think.post(conn, thought(say=f"news {i}.", topic=f"t{i}", headline=f"News {i}", push=True), [], 1, CALL, store.cfg())
    assert len(pushed) == 3 and store.pushes_today(conn) == 3


def test_with_the_feed_on_news_on_a_topic_becomes_a_comment(conn, pushed):
    first = think.post(conn, thought(say="EBPG 2 is down; your 3 pm slot is off.", topic="ebpg2", headline="EBPG 2 down: 3 pm off"),
                       [], 1, CALL, store.cfg())
    other = think.post(conn, thought(say="Bogaerts talks at 2.", topic="talk", headline="Bogaerts at 2"), [], 1, CALL, store.cfg())
    later = thought(say="EBPG 2 is back up.", topic="ebpg2", changed="the tool is back", headline="EBPG 2 back")
    assert think.post(conn, later, [], 1, CALL, store.cfg()) != first and len(store.comments(conn, first)) == 0  # feed off: a new post
    store.set_on(conn, True)
    from core.db import kv_set
    kv_set(conn, store.FEED_KEY, "1")
    cid = think.post(conn, thought(say="EBPG 2 needs a part, back Friday.", topic="ebpg2", changed="a part"), [], 1, CALL, store.cfg())
    newest_ebpg = max(p["id"] for p in store.feed(conn) if p.get("topic") == "ebpg2")
    assert [m["id"] for m in store.comments(conn, newest_ebpg)] == [cid]
    assert store.feed(conn)[0]["id"] == newest_ebpg and other != newest_ebpg  # the comment brought it back up


@pytest.fixture
def client(tmp_path, monkeypatch, conn):
    path = conn.execute("PRAGMA database_list").fetchone()["file"]
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    return TestClient(api.app)


def test_the_feed_and_a_thread_over_the_api(client, conn, pushed):
    mid = think.post(conn, thought(say="IonQ fell 7% with the AI selloff.", topic="ionq", headline="IonQ down 7% with the AI trade"),
                     ["px:IONQ:2026-12-03", "item:7"], 1, CALL, store.cfg())
    for d, cl in (("2026-12-01", 30.0), ("2026-12-02", 29.0), ("2026-12-03", 27.0)):
        conn.execute("INSERT INTO prices(symbol, date, close) VALUES ('IONQ', ?, ?)", (d, cl))
    conn.commit()
    assert client.get("/api/active/feed").status_code == 403
    f = client.get("/api/active/feed", headers=OWNER).json()
    card = next(p for p in f["posts"] if p["id"] == mid)
    assert card["chart"]["closes"] == [30.0, 29.0, 27.0] and [s["label"] for s in card["sources"]] == ["Markets · IONQ", "News"]
    assert f["on"] is False and client.post("/api/active/feed", json={"on": True}, headers=OWNER).json() == {"on": True}
    chat_before = [m["id"] for m in store.thread(conn)]
    j = client.post(f"/api/active/posts/{mid}/comment", json={"text": "Should I sell?"}, headers=OWNER).json()
    th = j["post"]["thread"]
    assert [m["role"] for m in th] == ["owner", "reply"] and th[1]["text"].startswith("Mock answer")
    assert [m["id"] for m in store.thread(conn)] == chat_before  # the thread stays out of the chat
    j = client.post(f"/api/active/posts/{mid}/act", json={"action": "remind", "when": "tomorrow"}, headers=OWNER).json()
    assert j["thread"][-1]["text"].startswith("⏰ Reminder booked for ") and "IonQ down 7%" in j["thread"][-1]["text"]
    j = client.post(f"/api/active/posts/{mid}/act", json={"action": "less"}, headers=OWNER).json()
    assert j["cleared"] is True and j["feedback"]["verdict"] == -1
    assert client.get("/api/active/posts/99999", headers=OWNER).status_code == 404
    assert client.post(f"/api/active/posts/{mid}/act", json={"action": "explode"}, headers=OWNER).status_code == 422


def test_an_owl_post_push_is_not_copied_into_the_chat_again(conn):
    from apps.active import signals as act_signals
    from core.signals import Signal

    sig = SimpleNamespace(payload={"tag": "post-12", "title": "🦉 x", "body": "y", "delivered": 1})
    out = act_signals.push_sent(conn, [sig])
    assert out[0].status == "skipped" and not [m for m in store.thread(conn) if m["model"] == act_signals.PUSH]
    assert Signal  # the type the frame hands over


def test_an_older_post_gets_a_headline_and_its_article_picture(conn):
    from apps.active import feedview
    h = lambda text: store.headline_of({"text": text})  # noqa: E731
    assert h("heads up: the Winter 2027 funding form is due at noon, same time as group meeting. it needs your login.") \
        == "The Winter 2027 funding form is due at noon"
    assert h("oof, NVDA's down 7.3% early to 139.59 and dragging the AI complex: MU −5.9%, CEG −3.2%.") \
        == "NVDA's down 7.3% early to 139.59 and dragging the AI complex"
    assert h("qibocal-mcp just dropped: an open MCP server that lets LLM agents drive qibocal calibration on hardware.") \
        == "qibocal-mcp just dropped: an open MCP server"
    assert h("Today's briefing: chips wobble\n\n1. The paper to read first.") == "Today's briefing: chips wobble"
    assert h("a b c d e f g h i j k l m n o.").endswith("j…")
    mid = store.add_message(conn, "agent", "also worth a look: robot dogs won the triage challenge.", refs=["item:7"])
    [p] = [feedview.dress(conn, p) for p in store.feed(conn) if p["id"] == mid]
    assert p["headline"] == "Robot dogs won the triage challenge" and p["pic"] == "https://cdn.test/robot.jpg"
    assert p["teaser"] == p["text"]  # one sentence: nothing is left after the headline, so the card keeps the text
    assert store.teaser("heads up: the form is due at noon, same time as group meeting.", "The form is due at noon") \
        == "Same time as group meeting."
    assert store.teaser("nvda's off 3% on a DOJ subpoena tied to the probe.", "nvda's off 3% on a DOJ…").startswith("nvda's off")


def test_posts_come_newest_first_and_done_folds_one_away_with_undo(client, conn):
    """The owner (2026-12-04): posts always newest first, the briefing too; Done hides a post in a folded list with Undo,
    and the owl's next look sees it marked done."""
    old = store.add_message(conn, "agent", "Yesterday's briefing.", model="briefing", headline="Today's briefing: old")
    brief = store.add_message(conn, "agent", "Today's briefing.", model="briefing", headline="Today's briefing: chips wobble")
    a = store.add_message(conn, "agent", "The funding form is due at noon.", topic="form", headline="Funding form due at noon")
    b = store.add_message(conn, "agent", "The Plassys slot now runs to 17:00.", topic="plassys")
    assert [p["id"] for p in store.feed(conn)] == [b, a, brief] and old not in [p["id"] for p in store.feed(conn)]
    j = client.post(f"/api/active/posts/{a}/done", json={"done": True}, headers=OWNER).json()
    assert j["id"] == a and j["done_at"]
    f = client.get("/api/active/feed", headers=OWNER).json()
    assert [p["id"] for p in f["posts"]] == [b, brief] and [(d["id"], d["headline"]) for d in f["done"]] == [(a, "Funding form due at noon")]
    text, _ = think.user_message(conn, {"id": 1, "items": []}, store.cfg(), store.utcnow())
    assert "The funding form is due at noon. [the owner marked this done]" in text
    assert client.post(f"/api/active/posts/{a}/done", json={"done": False}, headers=OWNER).json().get("done_at") is None
    assert [p["id"] for p in client.get("/api/active/feed", headers=OWNER).json()["posts"]] == [b, a, brief]
    assert client.post("/api/active/posts/99999/done", json={"done": True}, headers=OWNER).status_code == 404


def test_the_owner_posts_and_the_owl_answers_in_its_thread(client, conn):
    """The owner (2026-12-04): raise a post, and the owl acts and leaves a reply in its thread; the post stays out of
    the chat."""
    j = client.post("/api/active/posts", json={"text": "Find me a paper on TLS loss in fluxonium"}, headers=OWNER).json()
    assert j["mine"] and j["headline"] == "Find me a paper on TLS loss in fluxonium"
    assert [m["role"] for m in j["thread"]] == ["reply"] and j["thread"][0]["text"].startswith("Mock answer")
    assert [p["id"] for p in store.feed(conn)][0] == j["id"] and j["id"] not in [m["id"] for m in store.thread(conn)]
    j2 = client.post(f"/api/active/posts/{j['id']}/comment", json={"text": "And one on quasiparticles?"}, headers=OWNER).json()
    assert [m["role"] for m in j2["post"]["thread"]] == ["reply", "owner", "reply"]
    assert client.post("/api/active/posts", json={"text": "   "}, headers=OWNER).status_code == 422
    assert client.post(f"/api/active/posts/{j['id']}/done", json={"done": True}, headers=OWNER).json()["done_at"]
