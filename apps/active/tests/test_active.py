"""Active agent (beta): what it notices, when it speaks, what stops it repeating itself, and the owner's side."""
from __future__ import annotations

import datetime as dt
import json

import pytest
from fastapi.testclient import TestClient

import core.auth
from apps.active import compare, distill, loop, reply, sources, store, think
from apps.briefing import chat as bchat
from core import db
from core.web import api

# 10:00 today in the owner's time zone, outside the quiet hours; today's date, because rows get the real clock's timestamps
NOW = dt.datetime.combine(dt.datetime.now(store.tz()).date(), dt.time(10, 0), store.tz()).astimezone(dt.UTC)


def _iso(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def seed(conn, now: dt.datetime = NOW) -> None:
    conn.execute("INSERT INTO runs(app, status, started_at, finished_at) VALUES ('digest','ok',?,?)", (_iso(now - dt.timedelta(hours=3)),) * 2)
    rid = conn.execute("SELECT MAX(id) FROM runs").fetchone()[0]
    conn.execute("INSERT INTO items(app, source, external_id, url, title, abstract, content_hash, raw) VALUES"
                 " ('digest','arxiv','a','u1','Solid neon cuts TLS loss','Neon films on NbTiN resonators.','h1','{}')")
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('digest','hn','b','u2','A JS framework','h2')")
    conn.execute("INSERT INTO scores(item_id, run_id, score, reason, tags, model, prompt_version) VALUES (1, ?, 9, 'Core loss result.', '[]', 'mock', '1'),"
                 " (2, ?, 2, 'Unrelated.', '[]', 'mock', '1')", (rid, rid))
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash, published_at) VALUES ('mailbox','gmail','<m>','u3',"
                 "'Q-FARM seminar Friday','mail:1:1', ?)", (_iso(now - dt.timedelta(hours=1)),))
    conn.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_name, priority, kind, summary, needs_reply, body_text)"
                 " VALUES (3,'me','INBOX',1,1,'Junna',8,'work','Jon Smith talks on electrons and photons, Friday 11:30, PAB 102.',0,"
                 " 'Seminar Series [cid:x] Jon Smith ... ________________________________ From: someone')")
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash, published_at) VALUES ('mailbox','gmail','<n>','u4',"
                 "'Your receipt','mail:1:2', ?)", (_iso(now - dt.timedelta(hours=2)),))
    conn.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_name, priority, kind, summary) VALUES (4,'me','INBOX',1,2,'Shop',2,'promotion','A receipt.')")
    conn.execute("INSERT INTO events(calendar, uid, summary, location, start_utc, end_utc, priority) VALUES ('Google · Gmail','ev1','Group meeting',"
                 "'Shriram 262', ?, ?, 7)", (_iso(now + dt.timedelta(minutes=50)), _iso(now + dt.timedelta(minutes=110))))
    conn.commit()


REAL = store.cfg()


@pytest.fixture(autouse=True)
def _no_trial(monkeypatch):
    """Tests see app.yaml without its dated trial, so they do not depend on the calendar; trial tests add their own."""
    monkeypatch.setattr(store, "cfg", lambda: {k: v for k, v in REAL.items() if k != "compare"})


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "a.sqlite")
    db.init(c)
    seed(c)
    loop._state.update(last_run=None, last_clock=None)
    return c


class Scripted:
    """A thinker that answers from a list of JSON dicts, one per step."""
    model = "scripted"

    def __init__(self, *outs, model: str = "scripted"):
        self.outs, self.seen, self.model = list(outs), [], model

    def think(self, system, user):
        self.seen.append(user)
        base = {"say": "", "topic": "", "title": "", "refs": [], "changed": "", "look": [], "next": "done", "minutes": 0, "left": []}
        return think.Call(text=json.dumps({**base, **self.outs.pop(0)}), model=self.model, tokens_in=100, tokens_out=20, cost_usd=0.01)


def on(c):
    store.set_on(c, True)
    return c


def test_sources_lines_freshness_and_change(conn):
    items = sources.collect(conn, NOW)
    keys = {i.key: i for i in items}
    assert {"mail:3", "mail:4", "item:1", "item:2"} <= set(keys)
    assert keys["mail:4"].minor and keys["item:2"].minor and not keys["mail:3"].minor
    assert "priority 8" in keys["mail:3"].line and "Jon Smith talks" in keys["mail:3"].line
    assert keys["mail:3"].detail.startswith("Seminar Series") and "From:" not in keys["mail:3"].detail and "cid" not in keys["mail:3"].detail
    soon = [i for i in items if i.kind == "soon"]
    assert soon and "starts in 50 min" in soon[0].line and soon[0].rank > keys["mail:3"].rank  # time first
    new = sources.fresh(conn, items)
    assert len(new) == len(items)
    store.mark_seen(conn, new)
    assert sources.fresh(conn, sources.collect(conn, NOW)) == []
    conn.execute("UPDATE events SET location = 'Varian 355'")
    conn.commit()
    again = sources.fresh(conn, sources.collect(conn, NOW))
    assert [d["key"] for d in again] == ["event:Google · Gmail|ev1|"] and "Shriram 262" in again[0]["was"]


def test_off_quiet_and_nothing_new(conn):
    store.set_on(conn, False)
    assert loop.tick(conn, NOW, thinker=Scripted())["did"] == "off"
    on(conn)
    night = NOW - dt.timedelta(hours=8)  # 02:00 local
    assert loop.tick(conn, night, thinker=Scripted())["did"] == "quiet"
    store.mark_seen(conn, sources.fresh(conn, sources.collect(conn, NOW)))
    assert loop.tick(conn, NOW, thinker=Scripted())["did"] == "nothing"


def test_a_step_speaks_once_and_remembers(conn):
    on(conn)
    t = Scripted({"say": "Jon Smith gives the Q-FARM seminar Friday. I'd go.", "topic": "qfarm-smith", "title": "Q-FARM seminar",
                  "refs": ["m1"], "next": "later", "minutes": 5, "left": ["the neon paper"]},
                 {"say": "The neon paper is the one I'd read first.", "topic": "neon-tls", "title": "Neon TLS paper", "refs": ["p1"], "next": "done"})
    out = loop.tick(conn, NOW, thinker=t)
    assert out["did"] == "step" and out["outcome"] == "said"
    msgs = store.thread(conn)
    assert [m["role"] for m in msgs] == ["agent"] and msgs[0]["topic"] == "qfarm-smith"
    assert "<covered>\nnothing yet" in t.seen[0] and "m1 mail" in t.seen[0] and "(not shown: " in t.seen[0]
    u = store.open_update(conn)
    assert u and u["pieces"] == 1 and u["left"] == ["the neon paper"]
    assert loop.tick(conn, NOW + dt.timedelta(minutes=1), thinker=t)["did"] == "waiting"
    out = loop.tick(conn, NOW + dt.timedelta(minutes=6), thinker=t)
    assert out["outcome"] == "said" and store.open_update(conn) is None
    assert "qfarm-smith · Q-FARM seminar" in t.seen[1] and "m1 mail" not in t.seen[1]  # covered, and not shown again
    assert store.today(conn, NOW + dt.timedelta(minutes=6))["pieces"] == 2
    calls = store.notebook(conn)
    assert [c["outcome"] for c in calls] == ["said", "said"] and calls[0]["cost_usd"] == 0.01


def test_no_repeats_without_a_change(conn):
    on(conn)
    store.remember_topic(conn, "qfarm-smith", "Q-FARM seminar", "Jon Smith gives the seminar Friday.", ["mail:3"])
    t = Scripted({"say": "Jon Smith is giving the Q-FARM seminar on Friday.", "topic": "qfarm-smith", "refs": ["m1"], "next": "done"})
    assert loop.tick(conn, NOW, thinker=t)["outcome"] == "repeat" and store.thread(conn) == []
    t = Scripted({"say": "Q-FARM moved to PAB 103.", "topic": "qfarm-smith", "refs": ["m1"], "changed": "new room", "next": "done"})
    loop._state.update(last_run=None, last_clock=None)
    conn.execute("DELETE FROM active_seen")
    conn.commit()
    assert loop.tick(conn, NOW, thinker=t, force=True)["outcome"] == "said"
    assert store.topic(conn, "qfarm-smith")["n"] == 2


def test_near_duplicate_and_uncited_messages_are_dropped(conn):
    on(conn)
    store.add_message(conn, "agent", "The solid neon paper is the one I would read first today.")
    t = Scripted({"say": "Solid neon paper: the one I would read first today.", "topic": "neon-2", "refs": ["p1"], "next": "done"})
    assert loop.tick(conn, NOW, thinker=t)["outcome"] == "repeat"
    conn.execute("DELETE FROM active_seen")
    conn.commit()
    t = Scripted({"say": "Something with no source.", "topic": "x", "refs": ["zz"], "next": "done"})
    assert loop.tick(conn, NOW, thinker=t, force=True)["outcome"] == "invalid"


class Eager:
    """Always has another piece: cites the first ref <new> shows, in words no earlier piece used, and asks for more."""
    model = "eager"
    VOCAB = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet", "kilo", "lima"]

    def __init__(self):
        self.n = 0

    def think(self, system, user):
        new = user.split("<new>\n", 1)[1].split("\n</new>", 1)[0]
        ref = next(ln.split(" ", 1)[0] for ln in new.splitlines() if ln[:1].isalpha() and ln[1:2].isdigit())
        w = self.VOCAB[self.n * 2: self.n * 2 + 2]
        self.n += 1
        out = {"say": f"{w[0]} {w[1]} remark.", "topic": f"t{self.n}", "title": "", "refs": [ref], "changed": "", "look": [],
               "next": "now", "minutes": 0, "left": []}
        return think.Call(text=json.dumps(out), model=self.model, cost_usd=0.01)


def test_caps_per_update_and_per_day(conn):
    on(conn)
    for i in range(6):  # more mail worth a line than one update may cover
        conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash, published_at) VALUES ('mailbox','gmail',?,?,?,?,?)",
                     (f"<x{i}>", f"ux{i}", f"Note {i}", f"mail:9:{i}", _iso(NOW - dt.timedelta(minutes=30 + i))))
        iid = conn.execute("SELECT MAX(id) FROM items").fetchone()[0]
        conn.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_name, priority, kind, summary) VALUES (?,'me','INBOX',1,?,?,7,'work','A note.')",
                     (iid, 100 + i, f"Colleague {i}"))
    conn.commit()
    t = Eager()
    when = NOW
    for _ in range(7):
        loop.tick(conn, when, thinker=t, force=True)
        when += dt.timedelta(minutes=1)
        if store.open_update(conn) is None:
            break
    assert store.today(conn, when)["pieces"] == int(REAL["limits"]["pieces_per_update"])
    assert conn.execute("SELECT end_note FROM active_updates").fetchone()[0] == "cap"
    assert sources.fresh(conn, sources.collect(conn, when)) == []  # a closed batch counts as seen, shown or not
    conn.execute("DELETE FROM active_seen")
    conn.execute("UPDATE active_calls SET cost_usd = 5")
    conn.commit()
    assert loop.tick(conn, when, thinker=Scripted({"say": "more", "topic": "m", "refs": ["m1"]}), force=True)["did"] == "budget"


def test_look_opens_an_item_for_the_next_step(conn):
    on(conn)
    t = Scripted({"say": "", "look": ["m1"], "next": "done"}, {"say": "Read it: Smith's talk is Friday at 11:30.", "topic": "qfarm", "refs": ["m1"]})
    assert loop.tick(conn, NOW, thinker=t)["next"] == "now"  # asked to read: the update goes on
    loop.tick(conn, NOW + dt.timedelta(minutes=1), thinker=t)
    assert "<opened>\nm1: Seminar Series" in t.seen[1]


def test_trim_keeps_two_sentences():
    long = "One short sentence here. " + "Two words. " + " ".join(["word"] * 60)
    assert think.trim("Short enough.", 45) == "Short enough."
    assert think.trim(long, 45) == "One short sentence here. Two words."
    assert think.trim(" ".join(["word"] * 80), 45) is None


def test_ack_gets_a_thumbs_up_without_a_model(conn, monkeypatch):
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: pytest.fail("no model call for an acknowledgement"))
    store.add_message(conn, "agent", "Jon Smith gives the Q-FARM seminar Friday. I'd go.")
    out = reply.say(conn, "ok sounds good 👍")
    assert out["reaction"]["emoji"] == "👌" and [m["role"] for m in out["messages"]] == ["agent", "owner"]
    assert out["messages"][-1]["reaction"] == "👌" and store.notebook(conn)[0]["outcome"] == "react"
    assert [reply.feeling(m) for m in ("thanks!", "haha", "wow", "bye", "will do", "ok")] == ["🙏", "😄", "🤩", "👋", "🫡", "👍"]
    assert not reply.is_ack("ok but when is it?") and reply.is_ack("Thanks!") and not reply.is_ack("yes")


def test_after_an_offer_even_ok_is_answered(conn):
    store.add_message(conn, "agent", "Jon Smith gives the seminar Friday. I know a bit about his group if you'd like the background.")
    out = reply.say(conn, "ok", dry=True)
    assert out["reply"].startswith("Mock answer") and [m["role"] for m in out["messages"]] == ["agent", "owner", "reply"]
    assert store.notebook(conn)[0]["outcome"] == "reply"
    assert conn.execute("SELECT COUNT(*) FROM briefing_chat").fetchone()[0] == 0  # the old chat is untouched


def test_reply_sees_what_pieces_rested_on(conn, monkeypatch):
    on(conn)
    loop.tick(conn, NOW, thinker=Scripted({"say": "Smith talks Friday; I'd go.", "topic": "qfarm", "refs": ["m1"]}))
    seen = {}

    class Spy(bchat.MockChat):
        def reply(self, system, messages, conn=None, **kw):
            seen["system"], seen["messages"] = system, messages
            return super().reply(system, messages, conn, **kw)

    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: Spy())
    reply.say(conn, "what is his talk about?")
    assert "<pieces>" in seen["system"][-1]["text"] and "Jon Smith talks" in seen["system"][-1]["text"]
    assert seen["messages"][0]["role"] == "user" and seen["messages"][1]["content"].startswith("[unprompted ")


def test_refresh_blanks_the_chat_and_keeps_memory(conn):
    on(conn)
    loop.tick(conn, NOW, thinker=Scripted({"say": "Smith talks Friday.", "topic": "qfarm", "refs": ["m1"]}))
    assert store.refresh(conn) == 1 and store.thread(conn) == []
    assert store.history(conn)[0]["turns"][0]["text"] == "Smith talks Friday." and store.topic(conn, "qfarm")


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    seed(c)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))

    class S:
        owner_login = "owner@example.com"

    monkeypatch.setattr(core.auth, "settings", lambda: S())
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    return TestClient(api.app)


OWNER = {"Tailscale-User-Login": "owner@example.com"}


def test_api_mode_say_refresh_and_log(client):
    assert client.get("/api/active").status_code == 403
    assert client.get("/api/active", headers=OWNER).json()["enabled"] is True  # the default since 2026-12-04
    assert client.post("/api/active/mode", json={"enabled": False}, headers=OWNER).json()["enabled"] is False
    assert client.post("/api/active/mode", json={"enabled": True}, headers=OWNER).json()["enabled"] is True
    j = client.post("/api/active/say", json={"text": "thanks!"}, headers=OWNER).json()
    assert j["reaction"]["emoji"] == "🙏"
    j = client.post("/api/active/say", json={"text": "what is on today?"}, headers=OWNER).json()
    assert j["reply"].startswith("Mock answer") and len(j["messages"]) == 3
    after = j["messages"][-1]["id"]
    assert client.get(f"/api/active?after={after}", headers=OWNER).json()["messages"] == []
    j = client.post("/api/active/refresh", headers=OWNER).json()
    assert j["archived"] == 3 and j["messages"] == []
    assert len(client.get("/api/active/history", headers=OWNER).json()["threads"]) == 1
    log = client.get("/api/active/log", headers=OWNER).json()
    assert [x["outcome"] for x in log["calls"]] == ["reply", "react"]
    assert client.post("/api/active/mode", json={"enabled": False}, headers=OWNER).json()["enabled"] is False


def trial_cfg(budget: float = 3.0) -> dict:
    # from before both the test's NOW and the real clock (rows carry real timestamps) to three days on
    return {**REAL, "compare": {"models": ["opus", "sonnet"], "start": store.iso(min(NOW, store.utcnow()) - dt.timedelta(hours=1)),
                                "until": store.iso(NOW + dt.timedelta(days=3)), "after": "sonnet", "budget_usd": budget,
                                "warn_at": 0.8, "cost_cap_usd_day": 1.0}}


def test_trial_asks_both_posts_one_and_keeps_the_pair(conn, monkeypatch):
    on(conn)
    c = trial_cfg()
    monkeypatch.setattr(store, "cfg", lambda: c)
    say = {"say": "Smith talks Friday; I'd go.", "topic": "qfarm", "refs": ["m1"], "next": "done"}
    arms = {"opus": Scripted(say, model="opus"), "sonnet": Scripted({**say, "say": "Q-FARM Friday, Smith. Worth it."}, model="sonnet")}
    out = loop.tick(conn, NOW, c=c, provider=lambda m: arms[m])
    assert out["outcome"] == "said" and out["model"] == "opus"  # batch 1 is odd: the first model speaks
    assert [m["text"] for m in store.thread(conn)] == ["Smith talks Friday; I'd go."]
    assert arms["opus"].seen == arms["sonnet"].seen  # the very same page
    rows = conn.execute("SELECT id, kind, model, outcome, said, pair_id, prompt FROM active_calls ORDER BY id").fetchall()
    assert [(r["kind"], r["model"], r["outcome"]) for r in rows] == [("think", "opus", "said"), ("shadow", "sonnet", "said")]
    assert rows[1]["pair_id"] == rows[0]["id"] and rows[1]["said"] == "Q-FARM Friday, Smith. Worth it." and "<new>" in rows[0]["prompt"]
    assert compare.arms(c, 2, NOW) == ("sonnet", "opus")
    j = compare.summary(conn, c)
    assert j["running"] and j["pairs"][0]["shadow_said"].startswith("Q-FARM") and j["stats"]["opus"]["spoke"] == 1
    assert store.today(conn, NOW)["think_usd"] == pytest.approx(0.02)  # the shadow counts against the cap
    assert compare.model_for(c, NOW + dt.timedelta(days=4)) == "sonnet" and compare.arms(c, 1, NOW + dt.timedelta(days=4)) == ("sonnet", None)


def test_trial_budget_warns_once_then_stops(conn, monkeypatch):
    on(conn)
    c = trial_cfg(budget=1.0)
    monkeypatch.setattr(store, "cfg", lambda: c)
    sent = []
    from core.notify import push
    monkeypatch.setattr(push, "send", lambda *a, **k: sent.append(a[1:3]) or (1, 0))
    store.record_call(conn, "think", "said", cost_usd=0.85)
    assert compare.budget(conn, c, NOW) == "ok" and compare.budget(conn, c, NOW) == "ok"
    assert len(sent) == 1 and "$0.85 of $1.00" in sent[0][1]
    assert [m["role"] for m in store.thread(conn)] == ["house"]  # the warning is in the chat too
    store.record_call(conn, "reply", "reply", cost_usd=0.2)
    assert compare.budget(conn, c, NOW) == "over"
    assert loop.tick(conn, NOW, c=c, provider=lambda m: Scripted({"say": "x"}, model=m))["why"] == "trial budget spent"
    with pytest.raises(reply.ReplyError, match="budget"):
        reply.say(conn, "what about the seminar?", dry=True)


def test_a_preview_shows_but_is_not_the_owls_memory(conn):
    on(conn)
    store.add_message(conn, "agent", "Smith talks Friday; I'd go, close to your readout work.", model=store.PREVIEW)
    assert store.thread(conn)[0]["preview"] and store.recent_pieces(conn) == [] and store.today(conn, NOW)["pieces"] == 0
    t = Scripted({"say": "Smith talks Friday; I'd go, close to your readout work.", "topic": "qfarm", "refs": ["m1"]})
    assert loop.tick(conn, NOW, thinker=t)["outcome"] == "said"  # not refused as a repeat of the preview
    assert "<thread>" not in t.seen[0]


def test_speaker_is_shown_and_both_answers_are_kept(conn, monkeypatch):
    on(conn)
    c = {**trial_cfg(), "compare": {**trial_cfg()["compare"], "speaker": "opus", "after": "opus"}}
    monkeypatch.setattr(store, "cfg", lambda: c)
    assert compare.arms(c, 1, NOW) == compare.arms(c, 2, NOW) == ("opus", "sonnet")

    class Named(bchat.MockChat):
        def __init__(self, model):
            self.model = model

        def reply(self, system, messages, conn=None, **kw):
            r = super().reply(system, messages, conn, **kw)
            r.text, r.model = f"{self.model} says: {r.text}", self.model
            return r

    monkeypatch.setattr(bchat, "make_chat", lambda dry, m, e: Named(m))
    out = reply.say(conn, "what is on today?", dry=True)
    assert out["reply"].startswith("opus says:")
    rows = conn.execute("SELECT id, kind, model, said, pair_id, prompt FROM active_calls ORDER BY id").fetchall()
    assert [(r["kind"], r["model"]) for r in rows] == [("reply", "opus"), ("reply_shadow", "sonnet")]
    assert rows[1]["pair_id"] == rows[0]["id"] and rows[1]["said"].startswith("sonnet says:") and rows[0]["prompt"] == "what is on today?"
    assert "sonnet says" not in " ".join(m["text"] for m in store.thread(conn))  # kept aside, never shown
    j = compare.summary(conn, c)
    assert j["speaker"] == "opus" and j["reply_pairs"][0]["question"] == "what is on today?"
    assert compare.reply_arms(c, "chat-model", NOW + dt.timedelta(days=4)) == ("opus", None)  # after the trial: one voice
    assert compare.reply_arms(REAL | {"compare": {}}, "chat-model") == ("chat-model", None)


def test_the_end_of_a_trial_is_pushed_once(conn, monkeypatch):
    c = trial_cfg()
    sent = []
    from core.notify import push
    monkeypatch.setattr(push, "send", lambda *a, **k: sent.append(a[1:3]) or (1, 0))
    assert not compare.ended(conn, c, NOW)
    later = NOW + dt.timedelta(days=3, minutes=1)
    assert compare.ended(conn, c, later) and not compare.ended(conn, c, later + dt.timedelta(hours=1))
    assert len(sent) == 1 and sent[0][0] == "Owl trial is over" and "Ask the back end to review" in sent[0][1]
    assert store.thread(conn)[-1]["role"] == "house" and "trial is over" in store.thread(conn)[-1]["text"]  # on Home too


def test_the_owl_can_react_and_answer(conn, monkeypatch):
    answers = iter(["[react: 🤩] And it costs almost nothing to try on your next cooldown.", "[react:🤔]", "[react: wow] Odd marker."])

    class Feels(bchat.MockChat):
        def reply(self, system, messages, conn=None, **kw):
            r = super().reply(system, messages, conn, **kw)
            r.text = next(answers)
            return r

    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: Feels())
    out = reply.say(conn, "oh that's interesting")
    assert out["reaction"]["emoji"] == "🤩" and out["reply"] == "And it costs almost nothing to try on your next cooldown."
    assert [(m["role"], m["reaction"]) for m in out["messages"]] == [("owner", "🤩"), ("reply", None)]
    out = reply.say(conn, "hmm, would that work on aluminum?")
    assert out["reaction"]["emoji"] == "🤔" and out["reply"] is None and out["messages"][-1]["role"] == "owner"
    out = reply.say(conn, "and on tantalum?")
    assert out["reaction"] is None and out["reply"] == "Odd marker."
    assert reply.split_reaction("Plain answer.") == (None, "Plain answer.") and reply.split_reaction("🎉") == ("🎉", "")


def test_ratings_reach_the_owl_and_comments_stay(conn):
    on(conn)
    mid = store.add_message(conn, "agent", "Another one for the weekend pile: a long paper you will not read.")
    assert store.set_feedback(conn, store.add_message(conn, "owner", "hi"), 1) is None  # only the owl's messages
    conn.execute("UPDATE active_messages SET created_at = ? WHERE role = 'owner'", (_iso(NOW - dt.timedelta(hours=1)),))  # not "just now"
    m = store.set_feedback(conn, mid, -1, "too long, and not my field")
    assert m["feedback"] == {"verdict": -1, "note": "too long, and not my field"} and store.thread(conn)[0]["feedback"]["verdict"] == -1
    t = Scripted({"say": "", "next": "done"})
    loop.tick(conn, NOW, thinker=t)
    assert "<feedback>\n- 👎 “Another one for the weekend pile" in t.seen[0] and "their comment: too long, and not my field" in t.seen[0]
    assert "Today: 1 of at most 8, so 7 left." in t.seen[0]  # its own earlier message counts
    store.set_feedback(conn, mid, 0, "")
    assert store.recent_feedback(conn) == [] and "feedback" not in store.thread(conn)[0]


def test_memory_doc_from_chat_and_settings(conn, monkeypatch):
    on(conn)
    answers = iter(["[react: 🫡] [remember: Skip department colloquia outside QEC] Got it, no more of those.",
                    "[forget: skip colloquia outside QEC] Fine, they're back."])

    class Memo(bchat.MockChat):
        def reply(self, system, messages, conn=None, **kw):
            seen_system.append(system[-1]["text"])
            r = super().reply(system, messages, conn, **kw)
            r.text = next(answers)
            return r

    seen_system: list[str] = []
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: Memo())
    out = reply.say(conn, "don't send me department colloquia unless they're about QEC")
    assert out["reply"] == "Got it, no more of those." and out["reaction"]["emoji"] == "🫡"
    assert [m["text"] for m in store.memory(conn)] == ["Skip department colloquia outside QEC"]
    assert store.memory(conn)[0]["origin"].startswith("don't send me")
    assert out["memory"] == ["Noted for the future: “Skip department colloquia outside QEC”."]
    assert store.thread(conn)[-1]["role"] == "house" and "Noted for the future" in store.thread(conn)[-1]["text"]
    system, _ = think.system_prompt(store.cfg(), conn)
    assert "<memory>\n- Skip department colloquia outside QEC\n</memory>" in system
    out = reply.say(conn, "actually, colloquia are fine again")
    assert "<memory>\n- Skip department colloquia outside QEC" in seen_system[-1]  # it saw its doc
    assert store.memory(conn) == [] and out["memory"][0].startswith("Dropped from my memory")
    assert store.remember(conn, "More on TWPAs", source="owner")["source"] == "owner"
    assert store.remember(conn, "more on TWPAs!", source="owner") is None  # already there in other words
    assert store.forget(conn, store.memory(conn)[0]["id"]) and store.memory(conn) == []


def test_batches_are_paced_unless_urgent(conn):
    on(conn)
    loop.tick(conn, NOW, thinker=Scripted({"say": "Smith talks Friday; I'd go.", "topic": "qfarm", "refs": ["m1"]}))
    assert store.last_finished(conn) is not None
    # store.finish stamps the real clock; pin it to the test's clock, or before 9:30 in the morning NOW + 10 minutes is
    # hours after the batch and nothing is held
    conn.execute("UPDATE active_updates SET finished_at = ? WHERE status = 'done'", (store.iso(NOW),))
    later = NOW + dt.timedelta(minutes=10)
    conn.execute("INSERT INTO items(app, source, external_id, url, title, abstract, content_hash, raw) VALUES"
                 " ('digest','arxiv','c','u9','A fluxonium readout trick','Abstract.','h9','{}')")
    iid = conn.execute("SELECT MAX(id) FROM items").fetchone()[0]
    rid = conn.execute("SELECT MAX(id) FROM runs").fetchone()[0]
    conn.execute("INSERT INTO scores(item_id, run_id, score, reason, tags, model, prompt_version) VALUES (?, ?, 7, 'Readout.', '[]', 'mock', '1')", (iid, rid))
    conn.commit()
    loop._state.update(last_run=None, last_clock=None)
    assert loop.tick(conn, later, thinker=Scripted({"say": "x"}))["did"] == "waiting"  # a paper can wait for the next batch
    u = store.open_update(conn)
    assert store.parse(u["next_at"]) >= store.last_finished(conn) + dt.timedelta(minutes=40)
    conn.execute("INSERT INTO events(calendar, uid, summary, start_utc, end_utc, priority) VALUES ('Google · Gmail','ev9','Fridge warm-up', ?, ?, 8)",
                 (_iso(later + dt.timedelta(minutes=30)), _iso(later + dt.timedelta(minutes=60))))
    conn.commit()
    loop._state.update(last_run=None, last_clock=None)
    out = loop.tick(conn, later, thinker=Scripted({"say": "Fridge warm-up in 30 minutes.", "topic": "warmup", "refs": ["s1"]}))
    assert out["did"] == "step" and out["outcome"] == "said"  # starting soon: urgent, no waiting


def test_history_keeps_whole_messages(conn):
    mid = store.add_message(conn, "agent", "Smith talks Friday.")
    store.set_feedback(conn, mid, 1, "good one")
    store.add_message(conn, "owner", "ok")
    store.refresh(conn)
    h = store.history(conn)[0]
    assert [m["role"] for m in h["messages"]] == ["agent", "owner"] and h["messages"][0]["feedback"]["note"] == "good one"
    assert [t["role"] for t in h["turns"]] == ["agent", "owner"]


def test_api_feedback_and_memory(client):
    from core import db as cdb
    c = cdb.connect()
    mid = store.add_message(c, "agent", "Smith talks Friday.")
    c.close()
    assert client.post("/api/active/feedback", json={"message_id": 999, "verdict": 1}, headers=OWNER).status_code == 404
    j = client.post("/api/active/feedback", json={"message_id": mid, "verdict": -1, "note": "not my field"}, headers=OWNER).json()
    assert j["message"]["feedback"] == {"verdict": -1, "note": "not my field"}
    j = client.post("/api/active/memory", json={"text": "Shorter, please"}, headers=OWNER).json()
    assert [r["text"] for r in j["rules"]] == ["Shorter, please"] and j["feedback"][0]["note"] == "not my field"
    assert client.post("/api/active/memory", json={"text": "shorter please"}, headers=OWNER).status_code == 422
    rid = j["rules"][0]["id"]
    assert client.delete(f"/api/active/memory/{rid}", headers=OWNER).json()["rules"] == []


def test_ratings_are_appended_never_overwritten(conn):
    mid = store.add_message(conn, "agent", "Smith talks Friday.")
    store.set_feedback(conn, mid, 1, "good")
    store.set_feedback(conn, mid, -1, "on second thought, not my field")
    rows = conn.execute("SELECT verdict, note FROM active_ratings WHERE message_id = ? ORDER BY id", (mid,)).fetchall()
    assert [(r["verdict"], r["note"]) for r in rows] == [(1, "good"), (-1, "on second thought, not my field")]
    assert store.thread(conn)[0]["feedback"] == {"verdict": -1, "note": "on second thought, not my field"}
    store.set_feedback(conn, mid, 0, "")
    assert "feedback" not in store.thread(conn)[0] and conn.execute("SELECT COUNT(*) FROM active_ratings").fetchone()[0] == 3


def _rate_many(conn, n: int) -> list[int]:
    """n rated owl messages, the first about a paper (its update holds a paper item)."""
    u = store.new_update(conn, "pick", [{"key": "item:1", "ref": "p1", "kind": "pick", "fp": "1", "line": "paper · score 9 · Solid neon"}], NOW)
    ids = []
    for i in range(n):
        mid = store.add_message(conn, "agent", f"Piece {i} about something.", update_id=u["id"] if i == 0 else None, refs=["item:1"] if i == 0 else None)
        store.set_feedback(conn, mid, -1 if i % 2 else 1, "too long" if i == 0 else "")
        ids.append(mid)
    return ids


def test_the_memory_updates_itself_at_15_ratings_and_can_be_undone(conn):
    on(conn)
    c = store.cfg()
    _rate_many(conn, 14)
    assert distill.maybe(conn, c, distiller=distill.MockDistiller()) is None  # 14 wait: not yet
    before = [tuple(r) for r in conn.execute("SELECT id, message_id, verdict, note FROM active_ratings ORDER BY id")]
    store.set_feedback(conn, store.add_message(conn, "agent", "One more."), 1)
    out = distill.maybe(conn, c, distiller=distill.MockDistiller())
    assert out["status"] == "applied" and store.waiting_count(conn) == 0
    assert [m["text"] for m in store.memory(conn)] == ["too long"] and store.memory(conn)[0]["source"] == "distill"
    assert store.summary(conn) == "Wants fewer, sharper messages." and "papers" in store.skills(conn)
    assert store.thread(conn)[-1]["role"] == "house" and store.thread(conn)[-1]["text"].startswith("Memory updated from 15 ratings")
    assert "Summary: Wants fewer, sharper messages." in think.memory_text(conn)
    paper = [{"kind": "pick", "line": "paper · score 8 · Fluxonium"}]
    assert "## papers" in think.skills_text(conn, paper) and think.skills_text(conn, [{"kind": "market", "line": "markets · NVDA"}]) == ""
    assert [tuple(r) for r in conn.execute("SELECT id, message_id, verdict, note FROM active_ratings ORDER BY id")][:14] == before  # untouched
    assert distill.undo(conn, out["run"])["status"] == "undone"
    assert store.memory(conn) == [] and store.summary(conn) == "" and store.skills(conn) == {} and store.waiting_count(conn) == 15
    assert conn.execute("SELECT COUNT(*) FROM active_memory").fetchone()[0] == 3  # the undone versions stay on record


def test_a_second_update_keeps_the_first_versions(conn):
    on(conn)
    c = store.cfg()
    _rate_many(conn, 15)
    first = distill.maybe(conn, c, distiller=distill.MockDistiller())
    conn.execute("DELETE FROM kv WHERE key = ?", (distill.TRY_KEY,))
    conn.commit()
    _rate_many(conn, 15)
    second = distill.maybe(conn, c, distiller=distill.MockDistiller())
    assert second["status"] == "applied" and second["run"] != first["run"]
    versions = conn.execute("SELECT run_id, retired_by FROM active_memory WHERE kind = 'skill' ORDER BY id").fetchall()
    assert [(v["run_id"], v["retired_by"]) for v in versions] == [(first["run"], second["run"]), (second["run"], None)]
    assert distill.undo(conn, second["run"]) and store.skills(conn)["papers"]["run_id"] == first["run"]  # the first version is back


def test_api_undo_newest_first(client):
    from core import db as cdb
    c = cdb.connect()
    store.set_on(c, True)
    _rate_many(c, 15)
    r1 = distill.run(c, store.cfg(), distiller=distill.MockDistiller())["run"]
    _rate_many(c, 15)
    r2 = distill.run(c, store.cfg(), distiller=distill.MockDistiller())["run"]
    c.close()
    j = client.get("/api/active/memory", headers=OWNER).json()
    assert j["waiting"] == 0 and [r["id"] for r in j["runs"]] == [r2, r1] and j["skills"][0]["name"] == "papers"
    assert client.post(f"/api/active/memory/undo/{r1}", headers=OWNER).status_code == 409
    assert client.post(f"/api/active/memory/undo/{r2}", headers=OWNER).json()["waiting"] == 15


def test_the_page_is_lean_and_every_look_keeps_its_trace(conn):
    on(conn)
    store.remember_topic(conn, "qfarm-smith", "Q-FARM seminar", "Jon Smith gives the Q-FARM seminar Friday, a long sentence " * 3, ["mail:3"])
    store.add_message(conn, "agent", "A long earlier message " + "with many words " * 20)
    conn.execute("UPDATE active_messages SET created_at = ?", (_iso(NOW - dt.timedelta(hours=2)),))
    conn.commit()
    loop.tick(conn, NOW, thinker=think.MockThinker())
    row = conn.execute("SELECT prompt, answer, thought FROM active_calls WHERE kind = 'think'").fetchone()
    assert "- qfarm-smith · Q-FARM seminar (" in row["prompt"] and "a long sentence" not in row["prompt"]  # covered: title only
    assert "with many words with many words" in row["prompt"] and "…" in row["prompt"]  # the thread, cut short
    assert row["answer"].startswith("{") and row["thought"] == "Mock: picked the first new line."
    d = store.call_detail(conn, conn.execute("SELECT id FROM active_calls").fetchone()[0])
    assert d["prompt"] == row["prompt"] and d["pairs"] == []


def test_a_test_look_posts_nothing_and_counts_for_nothing(conn):
    on(conn)
    items = loop._refs(None, [i.as_dict() for i in sources.collect(conn, NOW)])
    out = think.test_step(conn, items, think.MockThinker(), think.MockThinker(), store.cfg(), NOW)
    assert out["live"]["say"].startswith("Mock:") and out["shadow"]["outcome"] == "said"
    rows = conn.execute("SELECT kind, pair_id, prompt, thought FROM active_calls ORDER BY id").fetchall()
    assert [r["kind"] for r in rows] == ["test", "test"] and rows[1]["pair_id"] and rows[0]["thought"]
    assert store.thread(conn) == [] and store.today(conn, NOW)["pieces"] == 0 and sources.fresh(conn, sources.collect(conn, NOW))
    assert compare.summary(conn, trial_cfg())["pairs"] == []  # not trial data


def test_answers_get_a_slim_context_and_a_test_question_writes_nothing(conn, monkeypatch):
    seen = {}

    class Spy(bchat.MockChat):
        def reply(self, system, messages, conn=None, **kw):
            seen["system"] = system
            r = super().reply(system, messages, conn, **kw)
            r.thought = "Mock reasoning."
            return r

    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: Spy())
    conn.execute("INSERT INTO briefings(day, headline, text) VALUES (?, 'Quiet Saturday', '1. Nothing urgent.')",
                 (dt.datetime.now(store.tz()).date().isoformat(),))
    conn.commit()
    out = reply.test_ask(conn, "what's on Monday?")
    text = "".join(b["text"] for b in seen["system"])
    assert "<briefing day=" in text and "Quiet Saturday" in text and "<data>\n" not in text and "Fluxonium" not in text  # no material block
    assert "look it up and say what you found it from" in text and "search_items for papers, news and mail" in text and out["live"]["thought"] == "Mock reasoning."
    assert store.thread(conn) == [] and conn.execute("SELECT kind, prompt FROM active_calls").fetchone()["kind"] == "test"



def test_the_kept_aside_models_rule_drafts_are_noted_for_the_review(conn, monkeypatch):
    on(conn)
    c = {**trial_cfg(), "compare": {**trial_cfg()["compare"], "speaker": "opus", "after": "opus"}}
    monkeypatch.setattr(store, "cfg", lambda: c)
    assert reply.say(conn, "mailrule: AMO seminar", dry=True)["mail_rule_draft"]["match"] == "AMO seminar"
    row = conn.execute("SELECT note FROM active_calls WHERE kind = 'reply_shadow'").fetchone()
    assert row and row["note"] == "would also have drafted: mail_rule"


def test_the_owl_drafts_a_mail_rule_and_both_trial_arms_get_the_tools(conn, monkeypatch):
    """The owner tells the owl to treat some mail differently for a while: it drafts, the page shows Save; the model kept
    aside in a trial is offered the same tools as the speaker."""
    offered = []

    class Seen(bchat.MockChat):
        def reply(self, system, messages, conn=None, **kw):
            offered.append(kw.get("mail_rules"))
            return super().reply(system, messages, conn, **kw)

    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: Seen())
    out = reply.say(conn, "mailrule: AMO seminar", dry=True)
    d = out["mail_rule_draft"]
    assert d["action"] == "add" and d["match"] == "AMO seminar" and d["priority"] == "high" and d["push"] and d["source"] == "owl"
    assert out["reply"] == "Drafted a mail rule; check it and tap Save."  # a draft is an answer, not a bare reaction
    assert conn.execute("SELECT COUNT(*) FROM mail_rules").fetchone()[0] == 0  # nothing saved until the tap
    assert offered and all(offered)
    conn.execute("DROP TABLE mail_rules")  # a house without the mailbox's table: the tools are not offered
    offered.clear()
    out = reply.say(conn, "mailrule: AMO seminar", dry=True)
    assert out["mail_rule_draft"] is None and offered == [False]


def test_drafts_stay_in_the_chat_until_a_tap_answers_them(conn, monkeypatch):
    """A draft the owl offered is kept with its answer, so leaving Home and coming back shows it again; a tap clears it.
    A draft that could not be made is said once and not kept."""
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    out = reply.say(conn, "mailrule: AMO seminar", dry=True)
    mid = out["message_id"]
    assert mid and out["mail_rule_draft"]["match"] == "AMO seminar"
    again = store.state(conn)  # what the page gets after a page switch
    m = next(x for x in again["messages"] if x["id"] == mid)
    assert m["drafts"]["mail_rule_draft"]["match"] == "AMO seminar" and set(m["drafts"]) == {"mail_rule_draft"}
    assert store.resolve_draft(conn, mid, "mail_rule_draft") and not store.resolve_draft(conn, mid, "mail_rule_draft")
    assert "drafts" not in next(x for x in store.state(conn)["messages"] if x["id"] == mid)
    # a build request is kept too, under its own kind
    out = reply.say(conn, "add an archive button", dry=True)
    assert next(x for x in store.state(conn)["messages"] if x["id"] == out["message_id"])["drafts"]["draft"]["summary"].startswith("Owner asks:")
    # an error is not kept
    store.set_drafts(conn, out["message_id"], {"event_draft": {"error": "no such day"}, "draft": None})
    assert "drafts" not in next(x for x in store.state(conn)["messages"] if x["id"] == out["message_id"])


def test_api_clears_a_draft(client):
    client.post("/api/active/mode", json={"enabled": True}, headers=OWNER)
    out = client.post("/api/active/say", json={"text": "add an archive button"}, headers=OWNER).json()
    mid = out["message_id"]
    assert out["draft"] and client.get("/api/active", headers=OWNER).json()["messages"][-1]["drafts"]["draft"]
    assert client.post(f"/api/active/drafts/{mid}/draft").status_code == 403
    assert client.post(f"/api/active/drafts/{mid}/nonsense", headers=OWNER).status_code == 404
    assert client.post(f"/api/active/drafts/{mid}/draft", headers=OWNER).json() == {"ok": True}
    assert "drafts" not in client.get("/api/active", headers=OWNER).json()["messages"][-1]


def test_the_owl_says_the_morning_briefing_by_signal(conn, monkeypatch):
    """In active mode the briefing card is hidden: the briefing reaches the owl as briefing.written and it says it."""
    from apps.briefing import run as brun
    from core import signals
    day = store.utcnow().astimezone(store.tz()).date().isoformat()
    store.set_on(conn, False)  # the owner switched the owl off
    brun.announce(conn, day, "Check your Google account", "1. A takeover-looking alert.\n2. A recruiter.", log=lambda *_: None)
    said = lambda: [m for m in store.thread(conn) if m.get("topic") == f"briefing:{day}"]  # noqa: E731
    assert said() == []  # mode off: the card shows it, the signal waits
    assert conn.execute("SELECT COUNT(*) FROM signals WHERE kind = 'briefing.written'").fetchone()[0] == 1
    from core.db import kv_set
    kv_set(conn, "active.enabled", "1")
    signals.deliver(conn, to="active", log=lambda *_: None)  # the owl's next look hears it
    m = said()
    assert len(m) == 1 and m[0]["role"] == "agent" and m[0]["text"].startswith("Today's briefing: Check your Google account\n\n1. A takeover")
    assert conn.execute("SELECT model FROM active_messages WHERE id = ?", (m[0]["id"],)).fetchone()["model"] == "briefing"
    brun.announce(conn, day, "Check your Google account", "1. A takeover-looking alert.\n2. A recruiter.", log=lambda *_: None)
    assert len(said()) == 1  # the same briefing again: one signal (same key), said once
    from apps.active import signals as asig
    old = signals.Signal(id=0, kind="briefing.written", payload={"day": "2020-01-01", "headline": "h", "text": "t"}, sender="briefing",
                         origin="outside", record="", key="k", hop=0, created_at="")
    assert asig.briefing_written(conn, [old])[0].status == "skipped"


def test_no_cap_today_lifts_the_dollar_caps_until_midnight(conn, monkeypatch):
    from core.db import kv_set
    kv_set(conn, "active.enabled", "1")
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    real_today = store.today
    monkeypatch.setattr(store, "today", lambda c, now=None: {**real_today(c, now), "reply_usd": 99.0})
    with pytest.raises(reply.ReplyError, match="No cap today"):
        reply.say(conn, "what is on today?", dry=True)
    assert not store.uncapped(conn)
    store.set_uncapped(conn, True)
    assert store.uncapped(conn) and store.state(conn)["uncapped"] is True
    assert reply.say(conn, "what is on today?", dry=True)["reply"]
    assert not store.uncapped(conn, store.utcnow() + dt.timedelta(days=1))  # tomorrow the caps are back by themselves
    store.set_uncapped(conn, False)
    assert not store.uncapped(conn)


def test_api_no_cap_today_is_said_in_the_chat(client):
    client.post("/api/active/mode", json={"enabled": True}, headers=OWNER)
    assert client.post("/api/active/uncap", json={"on": True}).status_code == 403
    j = client.post("/api/active/uncap", json={"on": True}, headers=OWNER).json()
    assert j["uncapped"] is True and j["messages"][-1]["text"].startswith("No spending cap for the rest of today")
    j = client.post("/api/active/uncap", json={"on": False}, headers=OWNER).json()
    assert j["uncapped"] is False and j["messages"][-1]["text"] == "Spending caps are back on."


def test_house_and_briefing_lines_reach_the_owl_only_as_data(conn):
    """The house's lines in the owl's chat (a round's progress, a saved rule) and the morning briefing said there, which
    is another model's text from mail and feeds, reach the owl's model fenced as data, never as its own turns."""
    from apps.briefing.tests.test_chat import BAD, only_as_data

    on(conn)
    store.add_message(conn, "owner", "What is on today?")
    store.add_message(conn, "reply", "A seminar at four.")
    store.add_message(conn, "house", f"Build round #9 failed; {BAD}")
    store.add_message(conn, "agent", f"Today's briefing: {BAD}", model="briefing")
    system, messages = reply.context_for(conn, "What now?", store.cfg())
    only_as_data(messages)
    assert messages[-1]["content"][-1] == {"type": "text", "text": "What now?"}
    assert not any(BAD in b["text"] for b in system)  # nor in the system prompt


def test_what_an_answer_did_is_in_the_chat_for_the_next_one(conn):
    """A save, a new welcome line or a change of look leaves a house line, so the next answer knows it happened (on
    2026-11-20 the owl saved two notes and a minute later said no save had gone through)."""
    on(conn)
    out = reply.say(conn, "note: the KJL1 slot moved to Monday 3-6", dry=True)
    sid = out["note_saved"]
    assert sid and conn.execute("SELECT text FROM notes WHERE id = ?", (sid,)).fetchone()["text"] == "the KJL1 slot moved to Monday 3-6"
    lines = [m["text"] for m in store.thread(conn) if m["role"] == "house"]
    assert lines[-1] == f"Saved a note to the owner's notes (note #{sid}): “the KJL1 slot moved to Monday 3-6”."
    reply.say(conn, "welcome: Hoo, back again", dry=True)
    reply.say(conn, "style: pixel-tech", dry=True)
    lines = [m["text"] for m in store.thread(conn) if m["role"] == "house"]
    assert "Set the welcome line: “Hoo, back again”." in lines and any(ln.startswith("Asked this device to change its look: style") for ln in lines)
    _, messages = reply.context_for(conn, "Did that save?", store.cfg())
    data = [b["text"] for m in messages if m["role"] == "user" for b in (m["content"] if isinstance(m["content"], list) else [{"text": m["content"]}])]
    assert any(f"note #{sid}" in t and "<data>" in t for t in data)  # the next answer reads it, fenced as data


def _alert(conn, n: int, title: str, summary: str, at: dt.datetime) -> None:
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash, published_at) VALUES ('mailbox','gmail',?,?,?,?,?)",
                 (f"<a{n}>", f"ua{n}", title, f"mail:1:{n}", _iso(at)))
    iid = conn.execute("SELECT max(id) FROM items").fetchone()[0]
    conn.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_name, priority, kind, summary)"
                 " VALUES (?,'me','INBOX',1,?,'NEMO',9,'work',?)", (iid, n, summary))
    conn.commit()


class Picks:
    """Answers like the owl about the page line holding `title`, citing it by its ref."""
    model = "scripted"

    def __init__(self, title, **out):
        self.title, self.out, self.seen = title, out, []

    def think(self, system, user):
        self.seen.append(user)
        ref = next(ln.split(" ", 1)[0] for ln in user.split("<new>", 1)[1].splitlines() if self.title in ln)
        base = {"say": "", "topic": "oxgen-fault", "title": "Ox-gen fault", "refs": [ref], "changed": "",
                "look": [], "next": "done", "minutes": 0, "left": []}
        return think.Call(text=json.dumps({**base, **self.out}), model=self.model, tokens_in=100, tokens_out=20, cost_usd=0.01)


def test_a_cleared_alert_stays_quiet_until_it_really_changes(conn, monkeypatch):
    """Request #30, the owner's three checks: clear an unprompted fault message; the same alert again is quiet; a changed
    alert is raised again and said to be new."""
    on(conn)
    conn.execute("DELETE FROM mail")  # only the alerts on the page
    conn.execute("DELETE FROM events")
    conn.commit()
    _alert(conn, 10, "Ox-gen temperature fault", "Chamber temperature fault before your 2:00 reservation.", NOW - dt.timedelta(minutes=30))
    out = loop.tick(conn, NOW, thinker=Picks("Ox-gen temperature fault", say="NEMO flags an Ox-gen temperature fault before your 2 am slot."))
    assert out["outcome"] == "said"
    # 1. the owner marks it cleared (the button's route; the chat's [cleared: …] is below)
    assert store.clear(conn, out["message_id"])["topic"] == "oxgen-fault"
    assert store.thread(conn)[0]["cleared"] is True
    # 2. the same alert again, weeks later (past the repeat window): quiet, even when the owl calls it a change
    later = NOW + dt.timedelta(days=20)
    monkeypatch.setattr(store, "utcnow", lambda: later)
    _alert(conn, 11, "Ox-gen temperature fault", "Chamber temperature fault before your 2:00 reservation.", later - dt.timedelta(minutes=5))
    loop._state.update(last_run=None, last_clock=None)
    t = Picks("Ox-gen temperature fault", say="Ox-gen temperature fault again.", changed="sent again")
    assert loop.tick(conn, later, thinker=t, force=True)["outcome"] == "cleared"
    assert "<cleared>" in t.seen[0] and "oxgen-fault" in t.seen[0]
    assert store.cleared_topic(conn, "oxgen-fault")
    # 3. a changed alert: raised, said to be new, and no longer cleared
    _alert(conn, 12, "Ox-gen chiller offline", "Chiller offline; the tool is down until Monday.", later + dt.timedelta(minutes=1))
    loop._state.update(last_run=None, last_clock=None)
    monkeypatch.setattr(store, "utcnow", lambda: later + dt.timedelta(minutes=5))
    t = Picks("Ox-gen chiller offline", say="Ox-gen is down until Monday: the chiller is offline.", changed="a new fault: chiller offline")
    out = loop.tick(conn, later + dt.timedelta(minutes=5), thinker=t, force=True)
    assert out["outcome"] == "said" and out["say"].startswith("New since you cleared it:")
    assert store.cleared(conn) == []
    # the chat: "that's cleared" makes the owl write [cleared: …], and the topic is cleared again
    class Clears(bchat.MockChat):
        def reply(self, system, messages, conn=None, **kw):
            return bchat.Reply("[cleared: oxgen-fault] Noted, I'll leave it unless it changes.", "mock", 0.001, 10, 5)

    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: Clears())
    r = reply.say(conn, "the ox-gen fault is cleared")
    assert r["reply"].startswith("Noted") and store.cleared_topic(conn, "oxgen-fault")["source"] == "chat"
    assert any("Marked cleared" in m["text"] for m in store.thread(conn) if m["role"] == "house")


def test_api_marks_an_owl_message_cleared_and_back(client):
    client.post("/api/active/mode", json={"enabled": True}, headers=OWNER)
    c = db.connect()
    mid = store.add_message(c, "agent", "Ox-gen temperature fault.", topic="oxgen-fault")
    store.remember_topic(c, "oxgen-fault", "Ox-gen fault", "Ox-gen temperature fault.", [])
    assert client.post("/api/active/cleared", json={"message_id": mid}).status_code == 403
    j = client.post("/api/active/cleared", json={"message_id": mid}, headers=OWNER).json()
    assert next(m for m in j["messages"] if m["id"] == mid)["cleared"] is True and "cleared" in j["messages"][-1]["text"]
    j = client.post("/api/active/cleared", json={"message_id": mid, "on": False}, headers=OWNER).json()
    assert "cleared" not in next(m for m in j["messages"] if m["id"] == mid)
    owner_said = store.add_message(c, "owner", "hi")
    assert client.post("/api/active/cleared", json={"message_id": owner_said}, headers=OWNER).status_code == 404


def test_the_owl_drafts_a_reminder_and_keeps_it_until_a_tap(conn, monkeypatch):
    from core.db import kv_set
    kv_set(conn, "active.enabled", "1")
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    out = reply.say(conn, "remind: 45 check the EBPG", dry=True)
    d = out["reminder_draft"]
    assert d["action"] == "add" and d["text"] == "check the EBPG" and out["reply"].startswith("Drafted a reminder")
    m = next(x for x in store.state(conn)["messages"] if x["id"] == out["message_id"])
    assert m["drafts"]["reminder_draft"]["text"] == "check the EBPG"  # shown again until Save or Not now
    assert store.resolve_draft(conn, out["message_id"], "reminder_draft")


def test_the_owl_drafts_a_todo_and_says_so_once_it_is_added(conn, monkeypatch):
    """Request #43: the draft is kept with the answer; the owner's Add (the list's own route) then tells the drafts
    route it was saved, which leaves a house line from the kept draft. Not now leaves none."""
    from core.db import kv_set
    kv_set(conn, "active.enabled", "1")
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    out = reply.say(conn, "todo: replace car AirTag battery + tire pump", dry=True)
    assert out["todo_draft"] == {"action": "add", "text": "replace car AirTag battery + tire pump", "due": "", "when": ""}
    assert store.pending_draft(conn, out["message_id"], "todo_draft")[0]["text"].startswith("replace car AirTag")
    from apps.active import routes
    assert routes.draft_done(out["message_id"], "todo_draft", saved=True, login="o", c=conn) == {"ok": True}
    last = store.state(conn)["messages"][-1]
    assert last["role"] == "house" and last["text"] == "Added to the owner's to-do list: “replace car AirTag battery + tire pump”."
    assert routes.draft_done(out["message_id"], "todo_draft", saved=True, login="o", c=conn) == {"ok": False}  # once
    again = reply.say(conn, "todo: 2026-12-10 renew the badge", dry=True)
    n = len(store.state(conn)["messages"])
    assert routes.draft_done(again["message_id"], "todo_draft", login="o", c=conn) == {"ok": True}  # Not now
    assert len(store.state(conn)["messages"]) == n


def test_the_owl_drafts_ticking_and_removing_a_todo(conn, monkeypatch, tmp_path):
    """Request #46: "mark IDP meeting as done" becomes a card naming the line; the owner's tap (the list's own route)
    ticks it, and the drafts route leaves a house line saying what changed."""
    from core.db import kv_set
    kv_set(conn, "active.enabled", "1")
    f = tmp_path / "todo.md"
    f.write_text("# Work\n- [ ] IDP meeting with advisor @2026-12-12\n- [ ] Rent\n", encoding="utf-8")
    monkeypatch.setattr(bchat, "TODO_FILE", f)
    monkeypatch.setattr(bchat, "make_chat", lambda *a, **k: bchat.MockChat())
    out = reply.say(conn, "todo-done: IDP meeting", dry=True)
    d = out["todo_draft"]
    assert (d["action"], d["line"], d["expect"], d["title"]) == ("done", 1, "- [ ] IDP meeting with advisor @2026-12-12", "IDP meeting with advisor")
    from apps.active import routes
    assert routes.draft_done(out["message_id"], "todo_draft", saved=True, login="o", c=conn) == {"ok": True}
    assert store.state(conn)["messages"][-1]["text"] == "Ticked done on the owner's to-do list: “IDP meeting with advisor”."
    assert routes.todo_line({"action": "remove", "title": "Rent"}) == "Removed from the owner's to-do list: “Rent”."
    assert routes.todo_line({"action": "edit", "title": "Rent", "text": "Pay rent", "due": "2026-12-20"}) == \
        "Changed on the owner's to-do list: “Rent”, now reads “Pay rent” and due 2026-12-20."


def test_the_owners_pick_of_voice_reaches_looks_and_answers(conn, monkeypatch):
    """Settings, Agent, Voice: the pick goes into the look's prompt and the answer's context, and plain adds nothing."""
    from apps.active import think

    c = store.cfg()
    plain, _ = think.system_prompt(c, conn)
    assert store.voice(conn, c) == ("plain", "") and "the owner's pick" not in plain
    from core.db import kv_set
    kv_set(conn, store.VOICE_KEY, "texting")
    sys_text, version = think.system_prompt(c, conn)
    assert version == "think.v5" and "Your voice, the owner's pick: A friend in your lab texting you." in sys_text
    system, _ = reply.context_for(conn, "hi", c)
    assert any("in answers too: A friend in your lab texting you." in b["text"] for b in system)
    block = system[-1]["text"]  # its own paragraph: a blank line before it and before <memory>, no more
    assert ".\n\nYour voice, the owner's pick" in block and "never what is true.\n\n<memory>" in block
    kv_set(conn, store.VOICE_KEY, "no-such-voice")  # a voice taken out of app.yaml falls back to plain
    assert store.voice(conn, c)[0] == "plain"


def test_voice_routes(client):
    assert client.get("/api/active/voices").status_code == 403
    j = client.get("/api/active/voices", headers=OWNER).json()
    assert j["current"] == "plain" and {"plain", "texting", "assistant", "wry", "owl"} <= {v["name"] for v in j["voices"]}
    assert all(v["sample"] for v in j["voices"])
    assert client.post("/api/active/voice", json={"voice": "wry"}, headers=OWNER).json() == {"current": "wry"}
    assert client.post("/api/active/voice", json={"voice": "shouty"}, headers=OWNER).status_code == 422
    assert client.get("/api/active/voices", headers=OWNER).json()["current"] == "wry"
    lines = [m["text"] for m in store.thread(db.connect()) if m["role"] == "house"]
    assert lines[-1] == "The owner switched the owl's voice to “Wry colleague”."


def test_the_owl_is_on_by_default(tmp_path):
    """The owner made the owl the default (2026-12-04): a fresh house has it on; Settings can still switch it off."""
    c = db.connect(tmp_path / "fresh.sqlite")
    db.init(c)
    assert store.is_on(c)
    store.set_on(c, False)
    assert not store.is_on(c)
