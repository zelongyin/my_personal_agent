"""Construction: the feedback inbox batched into build rounds, and the reminder that nudges the owner."""
from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from core import config as cfg
from core import construction as con
from core import db
from core.notify import push

LA = ZoneInfo("America/Los_Angeles")


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "c.sqlite")
    db.init(c)
    c.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('digest','arxiv','x','u','Fluxonium readout','h')")
    c.commit()
    yield c
    c.close()


def test_pending_brief_queue_and_dismiss(conn, tmp_path):
    assert con.pending(conn)["count"] == 0 and "Nothing is waiting" in con.brief(conn)
    a = con.file_request(conn, "owner@example.com", "Add a button that clears today's brief", source="briefing-chat",
                         context={"day": "2026-11-10", "headline": "Check your Google account", "summary": "Owner wants an archive button",
                                  "thread": [{"role": "owner", "text": "hi"}, {"role": "agent", "text": "hello"}]})
    b = con.file_request(conn, "owner@example.com", "Make the news tab load faster")
    conn.execute("INSERT INTO feedback(item_id, verdict, note) VALUES (1, -1, 'too many duplicates')")
    conn.execute("INSERT INTO feedback(item_id, verdict) VALUES (1, 1) ON CONFLICT(item_id) DO NOTHING")
    conn.execute("INSERT INTO notes(kind, text) VALUES ('text', 'liked the Mpemba writeup')")
    conn.execute("INSERT INTO notes(kind, file_path) VALUES ('image', 'x.png')")  # images are not part of a round
    conn.commit()
    p = con.pending(conn)
    assert [r["id"] for r in p["requests"]] == [a, b] and p["requests"][0]["source"] == "briefing-chat"
    assert p["requests"][1]["source"] == "feedback-tab" and len(p["votes"]) == 1 and len(p["notes"]) == 1 and p["count"] == 4
    text = con.brief(conn, p)
    assert "> Add a button" in text and "Check your Google account" in text and "too many duplicates" in text and "liked the Mpemba" in text and "core/doors/" in text
    # provenance: the unconfirmed summary, the headline and the thread are fenced as data; the owner's note is quoted, the fetched title fenced
    fenced = text.split("\n```data\n")[1:]
    assert len(fenced) == 2 and "Agent's unconfirmed summary: Owner wants an archive button" in fenced[0] and "- owner: hi" in fenced[0]
    assert "1. not useful — “too many duplicates”" in text and fenced[1].startswith("1. Fluxonium readout\n```")
    assert text.index("too many duplicates") < text.index("\n```data\n", text.index("## Votes"))
    assert con.dismiss(conn, b) and not con.dismiss(conn, b)
    assert con.pending(conn)["count"] == 3
    with pytest.raises(con.ConstructionError):
        con.file_request(conn, "o", "   ")

    j = con.queue(conn, login="owner@example.com", workdir=tmp_path / "jobs")
    assert j["n_requests"] == 1 and j["n_votes"] == 1 and j["n_notes"] == 1
    path = Path(j["brief_path"])
    assert path.exists() and path.read_text().startswith("# Construction round")
    job = conn.execute("SELECT * FROM jobs WHERE id = ?", (j["job_id"],)).fetchone()
    assert job["kind"] == "repo-change" and job["status"] == "queued" and job["output_path"] == str(path)
    row = conn.execute("SELECT handled_at, job_id FROM inbox WHERE id = ?", (a,)).fetchone()
    assert row["handled_at"] and row["job_id"] == j["job_id"]
    p2 = con.pending(conn)
    assert p2["count"] == 0 and p2["last_job"]["id"] == j["job_id"] and "Previous round" in con.brief(conn, p2)
    with pytest.raises(con.ConstructionError):
        con.queue(conn, workdir=tmp_path / "jobs")
    # a vote after the round counts for the next one; the old one does not come back
    conn.execute("INSERT INTO feedback(item_id, verdict, note) VALUES (1, 1, 'now this is useful')"
                 " ON CONFLICT(item_id) DO UPDATE SET verdict = 1, note = 'now this is useful', created_at = strftime('%Y-%m-%dT%H:%M:%fZ','now', '+1 second')")
    conn.commit()
    assert [v["note"] for v in con.pending(conn)["votes"]] == ["now this is useful"]


def test_due_follows_the_configured_slot():
    weekly = {"reminder": "weekly", "reminder_day": "sun", "reminder_time": "18:00", "min_pending": 1}
    sun_1805 = dt.datetime(2026, 11, 15, 18, 5, tzinfo=LA)
    assert con.due(sun_1805, None, weekly)
    assert not con.due(sun_1805, "2026-11-15", weekly)  # already today
    assert not con.due(dt.datetime(2026, 11, 15, 17, 59, tzinfo=LA), None, weekly)  # too early
    assert not con.due(dt.datetime(2026, 11, 16, 18, 5, tzinfo=LA), None, weekly)  # Monday
    assert con.due(dt.datetime(2026, 11, 16, 18, 5, tzinfo=LA), "2026-11-15", {**weekly, "reminder": "daily"})
    assert not con.due(sun_1805, None, {**weekly, "reminder": "off"})


def test_remind_pushes_once_per_day_when_enough_is_waiting(conn, monkeypatch):
    sent = []
    monkeypatch.setattr(push, "SENDER", lambda sub, payload: sent.append(payload))
    monkeypatch.setattr(con, "reminder_settings", lambda: {"reminder": "daily", "reminder_day": "sun", "reminder_time": "18:00", "min_pending": 2})
    conn.execute("INSERT INTO push_subscriptions(endpoint, sub) VALUES ('https://p/1', '{\"endpoint\": \"https://p/1\"}')")
    conn.commit()
    now = dt.datetime(2026, 11, 10, 18, 7, tzinfo=LA)
    assert con.remind(conn, now=now, log=lambda *_: None)["why"].startswith("0 waiting")
    con.file_request(conn, "o", "Add an archive button")
    assert con.remind(conn, now=now, log=lambda *_: None)["sent"] is False  # 1 < min_pending 2
    con.file_request(conn, "o", "Tone down the security alerts")
    out = con.remind(conn, now=now, log=lambda *_: None)
    assert out["sent"] and out["delivered"] == 1 and "2 things waiting" in out["title"] and len(sent) == 1
    assert '"url": "feedback.html#construction"' in sent[0] and "Add an archive button" in sent[0]
    assert con.remind(conn, now=now, log=lambda *_: None)["why"] == "not due"  # once a day
    assert db.kv_get(conn, con.KV_LAST_REMINDER) == "2026-11-10"
    assert con.remind(conn, now=now + dt.timedelta(days=1), dry=True, log=lambda *_: None)["why"] == "dry" and len(sent) == 1


def test_save_reminder_rewrites_only_its_block(tmp_path, monkeypatch):
    f = tmp_path / "settings.yaml"
    shutil.copy(cfg.SETTINGS_FILE, f)
    monkeypatch.setattr(cfg, "SETTINGS_FILE", f)
    before = f.read_text()
    out = con.save_reminder({"reminder": "daily", "reminder_time": "9:30", "min_pending": 3}, path=f)
    assert out == {"reminder": "daily", "reminder_day": "sun", "reminder_time": "09:30", "min_pending": 3}
    after = f.read_text()
    assert after.count("construction:") == 1 and '  reminder_time: "09:30"' in after and "doors:\n" in after
    assert before.split("construction:")[0] == after.split("construction:")[0]  # everything above untouched
    assert before.split("doors:")[1] == after.split("doors:")[1]  # and everything below
    cfg.settings.cache_clear()
    assert cfg.settings(f).construction.reminder_time == "09:30"
    cfg.settings.cache_clear()
    for bad in ({"reminder": "hourly"}, {"reminder_day": "someday"}, {"reminder_time": "25:00"}):
        with pytest.raises(con.ConstructionError):
            con.save_reminder(bad, path=f)
    # a file without the block gets one appended
    g = tmp_path / "bare.yaml"
    g.write_text("tz: UTC\n")
    con.save_reminder({"reminder": "off"}, path=g)
    assert g.read_text().startswith("tz: UTC\n\nconstruction:") and '  reminder: "off"' in g.read_text()
    cfg.settings.cache_clear()


def test_file_request_keeps_one_waiting_row_per_thing_asked(conn, tmp_path):
    # a Yes tapped again on the same idea updates the waiting row instead of adding another
    a = con.file_request(conn, "o", "Approved idea “diary-weekly”: weekly diary", source="ideas", context={"idea": "diary-weekly", "who": "backend"}, role="backend")
    b = con.file_request(conn, "o", "Approved idea “diary-weekly”: weekly diary Owner's note: Sundays", source="ideas", context={"idea": "diary-weekly", "who": "backend"}, role="backend")
    assert a == b
    p = con.pending(conn)
    assert len(p["requests"]) == 1 and p["requests"][0]["text"].endswith("Sundays") and p["requests"][0]["role"] == "backend"
    # a different idea is a different request; the same words typed twice on the Feedback tab are one
    assert con.file_request(conn, "o", "Approved idea “other”: x", source="ideas", context={"idea": "other", "who": "wiki"}) != a
    t1 = con.file_request(conn, "o", "Make the news tab quieter")
    assert con.file_request(conn, "o", "  Make the news tab quieter ") == t1
    assert con.file_request(conn, "o", "Make the news tab quieter", source="briefing-chat", context={"day": "2026-11-12"}) != t1  # another door, its own row
    assert len(con.pending(conn)["requests"]) == 4
    # once the request went into a round it is handled; asking again is a new request
    con.queue(conn, workdir=tmp_path / "jobs")
    assert con.file_request(conn, "o", "Approved idea “diary-weekly”: again", source="ideas", context={"idea": "diary-weekly", "who": "backend"}) not in (a, b)


def test_a_round_says_when_it_starts_and_ends(conn, tmp_path):
    """round.update carries the round's requests and their doors, so the chat that filed one can say how it went."""
    import json

    from core.jobs.kinds import repo_change as rc
    rid = con.file_request(conn, "o", "Let the owl edit mail rules", source="active-chat", context={"summary": "s", "confirmed": True})
    job = con.queue(conn, workdir=tmp_path / "jobs", inbox_ids=[rid], include_feedback=False)["job_id"]
    p = json.loads(conn.execute("SELECT payload FROM jobs WHERE id = ?", (job,)).fetchone()["payload"])
    rc.tell(conn, job, p, "building", log=lambda *_: None)
    rc.tell(conn, job, p, "failed", 2.5, "tests failed", log=lambda *_: None)
    rows = [json.loads(r["payload"]) for r in conn.execute("SELECT payload FROM signals WHERE kind = 'round.update' ORDER BY id")]
    assert [r["status"] for r in rows] == ["building", "failed"] and rows[0]["requests"] == [{"id": rid, "source": "active-chat"}]
    assert rows[1]["cost_usd"] == 2.5 and rows[1]["error"] == "tests failed"
    said = [r["text"] for r in conn.execute("SELECT text FROM active_messages ORDER BY id")]
    assert any(f"round #{job} started" in t for t in said) and any(f"round #{job} failed" in t for t in said)


def test_a_request_a_finished_round_left_goes_back_to_the_queue(conn, tmp_path):
    a = con.file_request(conn, "o", "Owl house search")
    b = con.file_request(conn, "o", "Calendar rule cards")
    j = con.queue(conn, workdir=tmp_path / "jobs")["job_id"]
    assert con.requeue(conn, a) is None  # its round is still queued
    conn.execute("UPDATE jobs SET status = 'done' WHERE id = ?", (j,))
    conn.commit()
    assert con.requeue(conn, a) == j
    assert [r["id"] for r in con.pending(conn)["requests"]] == [a]
    assert con.requeue(conn, a) is None  # waiting already
    note = conn.execute("SELECT text FROM conversation WHERE inbox_id = ? AND role = 'system' ORDER BY id DESC LIMIT 1", (a,)).fetchone()["text"]
    assert note == f"back in the queue from build round #{j}, by the owner"
    assert conn.execute("SELECT job_id FROM inbox WHERE id = ?", (b,)).fetchone()["job_id"] == j  # the other stays with its round
