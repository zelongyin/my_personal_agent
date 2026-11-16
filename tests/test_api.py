import pytest
from fastapi.testclient import TestClient

import core.auth
from core import db
from core.web import api


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('digest','rss','x','u','T','h')")
    c.execute("INSERT INTO runs(app, status, n_new) VALUES ('digest','ok',3)")
    c.commit()
    c.close()
    real_connect = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real_connect(path))
    monkeypatch.setattr(api, "settings", lambda: _S())
    monkeypatch.setattr(core.auth, "settings", lambda: _S())
    return TestClient(api.app)


class _S:
    owner_login = "owner@example.com"

    class owner:
        name = "Owner"
        agent_name = "Test agent"

    class budgets:
        job_default_budget_tokens = 1000
        job_default_budget_seconds = 60

    class web:
        api_port = 8081


OWNER = {"Tailscale-User-Login": "owner@example.com"}


def test_health_is_open(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["last_run"]["status"] == "ok"


def test_feedback_requires_owner_header(client):
    body = {"item_id": 1, "verdict": 1, "note": "good"}
    assert client.post("/api/feedback", json=body).status_code == 403
    assert client.post("/api/feedback", json=body, headers={"Tailscale-User-Login": "intruder@example.com"}).status_code == 403
    assert client.post("/api/feedback", json=body, headers=OWNER).status_code == 200
    assert client.post("/api/feedback", json={"item_id": 99, "verdict": 1}, headers=OWNER).status_code == 404
    assert client.post("/api/feedback", json={"item_id": 1, "verdict": 5}, headers=OWNER).status_code == 422


def test_jobs_and_inbox(client):
    r = client.post("/api/jobs", json={"kind": "explain-html", "item_id": 1}, headers=OWNER)
    assert r.status_code == 200 and r.json()["status"] == "queued"
    assert client.post("/api/jobs", json={"kind": "rm-rf"}, headers=OWNER).status_code == 422
    assert client.get("/api/jobs", headers=OWNER).json()[0]["kind"] == "explain-html"
    r = client.post("/api/inbox", json={"text": "add a room for HF papers"}, headers=OWNER)
    assert r.status_code == 200
    conv = client.get("/api/conversation", headers=OWNER).json()
    assert conv[0]["role"] == "owner" and conv[0]["text"].startswith("add a room")
    assert client.post("/api/inbox", json={"text": "x"}).status_code == 403


def test_prefix_stripped_by_tailscale_serve_is_accepted(client):
    assert client.get("/health").status_code == 200
    assert client.post("/feedback", json={"item_id": 1, "verdict": -1}, headers=OWNER).status_code == 200


def test_notes_and_timeline(client, tmp_path, monkeypatch):
    _S.paths = type("P", (), {"site_private": str(tmp_path / "priv")})
    assert client.post("/api/notes", json={"text": "https://example.com/x"}, headers=OWNER).json()["kind"] == "link"
    assert client.post("/api/notes", json={"text": "a thought"}, headers=OWNER).json()["kind"] == "text"
    assert client.post("/api/notes", json={"text": ""}, headers=OWNER).status_code == 422
    assert client.post("/api/notes", json={"text": "x", "url": "ftp://nope"}, headers=OWNER).status_code == 422
    r = client.post("/api/notes/upload", files={"file": ("p.png", b"\x89PNG....", "image/png")}, data={"text": "pic"}, headers=OWNER)
    assert r.status_code == 200 and (tmp_path / "priv" / r.json()["file_path"]).exists()
    assert client.post("/api/notes/upload", files={"file": ("p.exe", b"MZ", "application/octet-stream")}, headers=OWNER).status_code == 415
    client.post("/api/feedback", json={"item_id": 1, "verdict": 1, "note": "nice"}, headers=OWNER)
    tl = client.get("/api/timeline", headers=OWNER).json()
    assert [e["type"] for e in tl][:1] == ["vote"] and len(tl) == 4
    nid = [e for e in tl if e["type"] == "note" and e["kind"] == "text"][0]["id"]
    assert client.delete(f"/api/notes/{nid}", headers=OWNER).status_code == 200
    assert len(client.get("/api/timeline", headers=OWNER).json()) == 3
    assert client.get("/api/timeline").status_code == 403


def test_vote_is_one_row_per_item_and_clearing_deletes(client):
    for v in (1, -1, 1):
        assert client.post("/api/feedback", json={"item_id": 1, "verdict": v}, headers=OWNER).status_code == 200
    votes = [e for e in client.get("/api/timeline", headers=OWNER).json() if e["type"] == "vote"]
    assert len(votes) == 1 and votes[0]["verdict"] == 1
    assert {k: {f: v[f] for f in ("verdict", "note")} for k, v in client.get("/api/feedback", headers=OWNER).json().items()} == {"1": {"verdict": 1, "note": ""}}
    client.post("/api/feedback", json={"item_id": 1, "verdict": 0}, headers=OWNER)
    assert [e for e in client.get("/api/timeline", headers=OWNER).json() if e["type"] == "vote"] == []


def test_note_persists_across_votes_and_note_only_rows(client):
    client.post("/api/feedback", json={"item_id": 1, "verdict": 1}, headers=OWNER)
    client.post("/api/feedback", json={"item_id": 1, "verdict": 1, "note": "IBM is great"}, headers=OWNER)
    client.post("/api/feedback", json={"item_id": 1, "verdict": -1}, headers=OWNER)            # vote tap keeps the note
    assert {k: {f: v[f] for f in ("verdict", "note")} for k, v in client.get("/api/feedback", headers=OWNER).json().items()} == {"1": {"verdict": -1, "note": "IBM is great"}}
    client.post("/api/feedback", json={"item_id": 1, "verdict": 0}, headers=OWNER)             # clear vote, note stays
    assert {k: {f: v[f] for f in ("verdict", "note")} for k, v in client.get("/api/feedback", headers=OWNER).json().items()} == {"1": {"verdict": 0, "note": "IBM is great"}}
    client.post("/api/feedback", json={"item_id": 1, "verdict": 0, "note": ""}, headers=OWNER)  # clear everything
    assert client.get("/api/feedback", headers=OWNER).json() == {}


def test_sources_endpoints(client, tmp_path, monkeypatch):
    from core import sources_cfg
    p = tmp_path / "feeds.yaml"
    sources_cfg.save_feeds([{"name": "A", "url": "https://a.example/feed/"}], p)
    monkeypatch.setattr(sources_cfg, "FEEDS", p)
    monkeypatch.setattr(api, "_probe_feed", lambda url: ("Probed Title", 7))
    d = client.get("/api/sources", headers=OWNER).json()
    assert d["rss"][0]["name"] == "A" and d["suggested"]
    r = client.post("/api/sources/rss", json={"url": "https://x.example/rss"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["name"] == "Probed Title"
    assert client.post("/api/sources/rss", json={"url": "notaurl!"}, headers=OWNER).status_code == 422
    client.patch("/api/sources/rss", json={"url": "https://a.example/feed/", "enabled": False}, headers=OWNER)
    assert client.get("/api/sources", headers=OWNER).json()["rss"][0]["enabled"] is False
    client.delete("/api/sources/rss?url=https://x.example/rss", headers=OWNER)
    assert len(client.get("/api/sources", headers=OWNER).json()["rss"]) == 1
    assert client.get("/api/sources").status_code == 403


def test_mail_done_and_state(client, monkeypatch, tmp_path):
    from apps.mailbox import build as mbuild

    monkeypatch.setattr(mbuild, "build", lambda c, site_root=None, log=print: None)
    c = db.connect()
    c.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('mailbox','gmail','<m@x>','u','Subj','mail:1:1')")
    iid = c.execute("SELECT id FROM items WHERE external_id='<m@x>'").fetchone()["id"]
    c.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid) VALUES (?, 'me', 'INBOX', 1, 1)", (iid,))
    c.commit()
    assert client.post(f"/api/mail/{iid}/done", json={"done": True}).status_code in (401, 403)
    r = client.post(f"/api/mail/{iid}/done", json={"done": True}, headers=OWNER)
    assert r.status_code == 200 and r.json()["status"] == "done"
    assert client.get("/api/mail/state", headers=OWNER).json() == {str(iid): "done"}
    assert client.post(f"/api/mail/{iid}/done", json={"done": False}, headers=OWNER).json()["status"] == "open"
    assert client.post("/api/mail/999/done", json={"done": True}, headers=OWNER).status_code == 404


def test_push_routes(client, monkeypatch):
    from core.notify import push

    monkeypatch.setattr(push, "public_key", lambda: "BKEY")
    monkeypatch.setattr(push, "SENDER", lambda s, p: None)
    assert client.get("/api/push/key").status_code in (401, 403)
    assert client.get("/api/push/key", headers=OWNER).json() == {"key": "BKEY"}
    sub = {"endpoint": "https://push.example/1", "keys": {"p256dh": "x", "auth": "y"}}
    assert client.post("/api/push/subscribe", json={"subscription": sub, "label": "t"}, headers=OWNER).json()["devices"] == 1
    assert client.post("/api/push/subscribe", json={"subscription": {"endpoint": "nope"}}, headers=OWNER).status_code == 422
    assert client.post("/api/push/test", headers=OWNER).json()["delivered"] == 1
    assert len(client.get("/api/push/devices", headers=OWNER).json()) == 1
    client.delete("/api/push/subscribe", params={"endpoint": sub["endpoint"]}, headers=OWNER)
    assert client.get("/api/push/devices", headers=OWNER).json() == []


def test_brief_chat_routes(client, monkeypatch):
    from apps.briefing import chat as bchat

    assert client.get("/api/brief/chat").status_code == 403
    r = client.get("/api/brief/chat", headers=OWNER)
    assert r.status_code == 200 and r.json()["day"] is None and r.json()["turns"] == []
    assert client.post("/api/brief/chat", json={"text": "hi"}, headers=OWNER).status_code == 422  # no briefing yet
    c = db.connect()
    c.execute("INSERT INTO briefings(day, headline, text, data) VALUES ('2026-01-02', 'H', 'Body.', '- [9] A paper')")
    c.commit()
    c.close()
    monkeypatch.setattr(bchat, "make_chat", lambda dry, model, effort: bchat.MockChat())
    r = client.post("/api/brief/chat", json={"text": "Why?"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["reply"].startswith('Mock answer to "Why?"') and r.json()["day"] == "2026-01-02"
    assert len(client.get("/api/brief/chat?day=2026-01-02", headers=OWNER).json()["turns"]) == 2
    assert client.get("/api/brief/chat?day=nope", headers=OWNER).status_code == 422
    assert client.delete("/api/brief/chat?day=2026-01-02", headers=OWNER).json()["removed"] == 2


def test_construction_routes(client, tmp_path, monkeypatch):
    from core import config as cfg
    from core import construction as con

    class S:
        tz = "America/Los_Angeles"

        class owner:
            name = "Owner"
            agent_name = "Test agent"

        class budgets:
            job_default_budget_tokens = 1000
            job_default_budget_seconds = 60

        class paths:
            jobs_workdir = str(tmp_path / "jobs")

        class construction:
            reminder, reminder_day, reminder_time, min_pending = "weekly", "sun", "18:00", 1

    monkeypatch.setattr(con, "settings", lambda: S())
    f = tmp_path / "settings.yaml"
    f.write_text("tz: UTC\n")
    monkeypatch.setattr(cfg, "SETTINGS_FILE", f)

    assert client.get("/api/construction").status_code == 403
    j = client.get("/api/construction", headers=OWNER).json()
    assert j["count"] == 0 and "Nothing is waiting" in j["brief"] and j["reminder"]["reminder"] == "weekly"
    assert client.post("/api/construction/build", headers=OWNER).status_code == 422

    r = client.post("/api/construction/request", json={"text": "Add an archive button"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["inbox_id"]
    assert client.post("/api/feedback", json={"item_id": 1, "verdict": -1, "note": "dupes"}, headers=OWNER).status_code == 200
    j = client.get("/api/construction", headers=OWNER).json()
    assert j["count"] == 2 and j["requests"][0]["source"] == "feedback-tab" and j["votes"][0]["note"] == "dupes"

    r = client.post("/api/construction/build", headers=OWNER).json()
    assert r["ok"] and r["n_requests"] == 1 and r["n_votes"] == 1 and (tmp_path / "jobs" / str(r["job_id"]) / "brief.md").exists()
    j = client.get("/api/construction", headers=OWNER).json()
    assert j["count"] == 0 and j["last_job"]["id"] == r["job_id"] and j["last_job"]["status"] == "queued"

    iid = client.post("/api/construction/request", json={"text": "Make the news tab quieter"}, headers=OWNER).json()["inbox_id"]
    assert client.delete(f"/api/construction/request/{iid}", headers=OWNER).status_code == 200
    assert client.delete(f"/api/construction/request/{iid}", headers=OWNER).status_code == 404
    assert client.get("/api/construction", headers=OWNER).json()["count"] == 0

    assert client.put("/api/construction/reminder", json={"reminder": "hourly"}, headers=OWNER).status_code == 422
    r = client.put("/api/construction/reminder", json={"reminder": "daily", "reminder_time": "8:15"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["reminder"]["reminder_time"] == "08:15" and 'reminder: "daily"' in f.read_text()
    r = client.post("/api/construction/reminder/test", headers=OWNER).json()
    assert r["delivered"] == 0 and r["ok"] is False  # no device subscribed in the test DB
    cfg.settings.cache_clear()


def test_suggestions_round_trip(client, tmp_path, monkeypatch):
    from apps.board import suggestions as sg
    f = tmp_path / "suggestions.yaml"
    f.write_text("# header kept\nitems:\n- id: a\n  text: Try it\n  who: backend\n  since: 2026-11-11\n  status: open\n  reply: ''\n")
    monkeypatch.setattr(sg, "FILE", f)
    assert client.get("/api/suggestions").status_code == 403
    assert client.get("/api/suggestions", headers=OWNER).json()["items"][0]["status"] == "open"
    r = client.post("/api/suggestions/a", json={"status": "yes", "reply": "do it  next week"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["status"] == "yes" and r.json()["reply"] == "do it next week" and r.json()["replied"]
    assert f.read_text().startswith("# header kept\n") and "status: 'yes'" in f.read_text()  # yes is a YAML boolean, so it is quoted
    assert r.json()["inbox_id"] and "Approved idea “a”" in client.get("/api/construction", headers=OWNER).json()["requests"][-1]["text"]
    import json as _json

    from core import db as _db
    att = _json.loads(_db.connect().execute("SELECT attachments FROM inbox WHERE id = ?", (r.json()["inbox_id"],)).fetchone()[0])
    assert att[0]["role"] == "backend" and att[0]["source"] == "ideas"  # the posting role's memory rides on the round
    assert client.post("/api/suggestions/zzz", json={"status": "no"}, headers=OWNER).status_code == 404
    assert client.post("/api/suggestions/a", json={"status": "maybe"}, headers=OWNER).status_code == 422
    assert client.post("/api/suggestions/a", json={"status": "open"}, headers=OWNER).json()["replied"] == ""
    # feedback without a verdict is kept on the open idea and sent to the posting role's inbox
    from core.notify import sessions
    r = client.post("/api/suggestions/a", json={"status": "open", "reply": "only if it stays cheap"}, headers=OWNER).json()
    assert r["status"] == "open" and r["reply"] == "only if it stays cheap" and "reply: only if it stays cheap" in f.read_text()
    assert "only if it stays cheap" in (sessions.TEAM / "backend" / "inbox.md").read_text()


def test_board_replies_and_work(client, tmp_path, monkeypatch):
    from apps.board import board
    f = tmp_path / "board.yaml"
    f.write_text("items:\n- id: a\n  title: Backup\n  text: Decide where the backup goes.\n  who: owner\n")
    monkeypatch.setattr(board, "FILE", f)
    assert client.get("/api/board").status_code == 403
    assert client.get("/api/board", headers=OWNER).json()["items"][0]["title"] == "Backup"
    r = client.post("/api/board/a", json={"text": "B2, nightly"}, headers=OWNER)
    assert r.status_code == 200 and r.json()["replies"][0]["text"] == "B2, nightly" and "inbox_id" not in r.json()
    r = client.post("/api/board/a", json={"text": "set it up", "work": True}, headers=OWNER)
    assert r.json()["inbox_id"] and "board item “Backup”" in client.get("/api/construction", headers=OWNER).json()["requests"][-1]["text"]
    # each reply goes one way: Do now is not filed for a build round, Queue is (and the item records which)
    n = len(client.get("/api/construction", headers=OWNER).json()["requests"])
    r = client.post("/api/board/a", json={"text": "do it today", "route": "now"}, headers=OWNER).json()
    assert r["replies"][-1]["now"] and not r["replies"][-1]["work"] and len(client.get("/api/construction", headers=OWNER).json()["requests"]) == n
    r = client.post("/api/board/a", json={"text": "next round is fine", "route": "queue"}, headers=OWNER).json()
    assert r["replies"][-1]["work"] and r["replies"][-1]["inbox_id"] == r["inbox_id"] and r["replies"][-1]["at"]
    assert client.post("/api/board/zzz", json={"text": "x"}, headers=OWNER).status_code == 404
    assert client.post("/api/board/a", json={"text": ""}, headers=OWNER).status_code == 422


def test_brief_chat_new_and_history(client):
    assert client.post("/api/brief/chat/new").status_code == 403
    r = client.post("/api/brief/chat/new", headers=OWNER)
    assert r.status_code == 200 and r.json()["turns"] == []
    assert client.get("/api/brief/chat/history", headers=OWNER).json() == {"threads": []}


def test_brief_chat_file_draft(client):
    assert client.post("/api/brief/chat/file", json={"question": "x", "summary": "y"}).status_code == 403
    assert client.post("/api/brief/chat/file", json={"question": "x", "summary": "y"}, headers=OWNER).status_code == 422  # no briefing yet


def test_profile_pictures(client, tmp_path, monkeypatch):
    import base64
    monkeypatch.setattr(_S, "paths", type("P", (), {"site_private": str(tmp_path)}), raising=False)
    assert client.get("/api/profile").status_code == 403
    assert client.get("/api/profile", headers=OWNER).json() == {"owner": "", "agent": ""}
    jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff fake jpeg").decode()
    r = client.post("/api/profile/avatar", json={"who": "owner", "image": jpg}, headers=OWNER).json()
    assert r["owner"].startswith("avatars/owner.jpg?v=") and r["agent"] == "" and (tmp_path / "avatars" / "owner.jpg").exists()
    assert client.post("/api/profile/avatar", json={"who": "owner", "image": "data:text/plain;base64,eA=="}, headers=OWNER).status_code == 422
    assert client.post("/api/profile/avatar", json={"who": "someone", "image": jpg}, headers=OWNER).status_code == 422
    assert client.delete("/api/profile/avatar/owner", headers=OWNER).json()["owner"] == ""
