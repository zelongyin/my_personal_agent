"""The feedback timeline: every kind the owner gives, by day, each tagged from a record of where it went."""
from __future__ import annotations

import datetime as dt
import json
from zoneinfo import ZoneInfo

import pytest

from apps.feedback import feed
from core import db
from core.feedback_uses import used

LA = ZoneInfo("America/Los_Angeles")
NOW = dt.datetime(2026, 11, 16, 9, 0, tzinfo=LA)


def z(t: dt.datetime) -> str:
    return t.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def house(tmp_path):
    c = db.connect(tmp_path / "f.sqlite")
    db.init(c)
    today, yday = z(NOW - dt.timedelta(hours=1)), z(NOW - dt.timedelta(days=1))
    c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (1,'digest','arxiv','a','u','Fluxonium readout','h1')")
    c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (2,'mailbox','gmail','b','u','[NEMO] reminder','h2')")
    c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (3,'digest','rss','c','u','IBM news','h3')")
    c.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_addr, from_name, done_at) VALUES (2,'a','INBOX',1,1,'s@x','snf-access',?)", (today,))
    c.execute("INSERT INTO feedback(id, item_id, verdict, note, created_at) VALUES (10, 1, 1, 'more like this', ?)", (today,))
    c.execute("INSERT INTO feedback(id, item_id, verdict, note, created_at) VALUES (11, 3, -1, NULL, ?)", (yday,))
    c.execute("INSERT INTO notes(id, kind, text, created_at) VALUES (5, 'text', 'liked the Mpemba writeup', ?)", (yday,))
    c.execute("INSERT INTO event_feedback(google_id, item_id, calendar, summary, verdict, note, at) VALUES ('g1',2,'From the agent','Heidelberg',-1,'wrong date',?)", (today,))
    # the owl: two ratings, one folded into memory update #1, one waiting
    c.execute("INSERT INTO active_messages(id, role, text) VALUES (1, 'agent', 'Your Heidelberg slot is Monday')")
    c.execute("INSERT INTO active_messages(id, role, text) VALUES (2, 'agent', 'A transfer was authorized')")
    c.execute("INSERT INTO active_ratings(id, message_id, verdict, note, created_at) VALUES (1, 1, -1, 'wrong day', ?)", (yday,))
    c.execute("INSERT INTO active_ratings(id, message_id, verdict, created_at) VALUES (2, 2, 1, ?)", (today,))
    c.execute("INSERT INTO active_distills(id, model, n_ratings, status, created_at) VALUES (1, 'm', 1, 'applied', ?)", (today,))
    c.execute("INSERT INTO active_distill_inputs(run_id, rating_id) VALUES (1, 1)")
    # requests: one deployed in round #7, one waiting, one dismissed; a board reply that went to the agents' work
    c.execute("INSERT INTO jobs(id, kind, status, payload) VALUES (7, 'repo-change', 'done', ?)", (json.dumps({"deploy": {"at": today}}),))
    c.execute("INSERT INTO inbox(id, door, door_user_id, text, attachments, created_at, handled_at, job_id) VALUES (20,'web','o','Add an archive button',?,?,?,7)",
              (json.dumps([{"type": "build_request", "source": "briefing-chat"}]), yday, today))
    c.execute("INSERT INTO inbox(id, door, door_user_id, text, attachments, created_at) VALUES (21,'web','o','Approved idea “house-history”',?,?)",
              (json.dumps([{"type": "build_request", "source": "ideas", "idea": "house-history"}]), today))
    c.execute("INSERT INTO inbox(id, door, door_user_id, text, attachments, created_at, handled_at) VALUES (22,'web','o','Furniture manifest',?,?,?)",
              (json.dumps([{"type": "build_request", "source": "ideas"}]), yday, today))
    c.execute("INSERT INTO conversation(inbox_id, role, text) VALUES (22, 'system', 'dismissed by the owner before a build round')")
    c.execute("INSERT INTO inbox(id, door, door_user_id, text, attachments, created_at) VALUES (23,'web','o','From the board item “Backup”: use restic',?,?)",
              (json.dumps([{"type": "build_request", "source": "board", "board_item": "backup"}]), today))
    c.execute("INSERT INTO mail_rules(id, match, priority, push, until, note, source, created_at) VALUES (1,'AMO seminar',8,1,'2026-11-22','this week','owl',?)", (today,))
    c.execute("INSERT INTO mail_rules(id, match, priority, push, until, source, created_at, removed_at) VALUES (2,'old',8,0,'2026-11-20','app',?,?)", (yday, today))
    c.commit()
    # receipts: the triage read vote 10 and the Done mark in its latest run; the scorer read vote 11 once, then moved on
    used(c, "paper scorer", "vote", [11], now=z(NOW - dt.timedelta(hours=20)))
    used(c, "paper scorer", "vote", [10], now=z(NOW - dt.timedelta(minutes=30)))
    used(c, "mail triage", "done", [2], now=z(NOW - dt.timedelta(minutes=5)))
    used(c, "build round #7", "note", [5], now=yday)
    (tmp_path / "wiki").mkdir()
    (tmp_path / "wiki" / "board.yaml").write_text(
        "items:\n- id: backup\n  title: Backup\n  text: Choose where the backup goes\n  who: owner\n  role: backend\n"
        "  replies:\n  - text: use restic\n    'on': '2026-11-16'\n    work: true\n  - text: looks fine\n    'on': '2026-11-15'\n")
    (tmp_path / "wiki" / "suggestions.yaml").write_text(
        "items:\n- id: gdocs\n  title: Google Docs\n  who: architect\n  status: 'no'\n  reply: not now\n  replied: '2026-11-15'\n"
        "- id: house-history\n  who: architect\n  status: 'yes'\n  replied: '2026-11-16'\n")
    return c, tmp_path


def by(j, kind, ref=None):
    return [e for d in j["days"] for e in d["entries"] if e["kind"] == kind and (ref is None or e["id"] == str(ref))]


def test_every_kind_shows_with_where_it_went(house):
    c, root = house
    j = feed.timeline(c, 30, now=NOW, root=root)
    assert j["counts"] == {"vote": 2, "note": 1, "done": 1, "event": 1, "rating": 2, "reply": 2, "answer": 1, "request": 3, "rule": 2}
    assert [d["label"] for d in j["days"]] == ["Today, Mon Nov 16", "Yesterday, Sun Nov 15"]
    tags = lambda e: [(t["text"], t["state"]) for t in e["tags"]]  # noqa: E731
    assert tags(by(j, "vote", 10)[0]) == [("In the paper scorer now", "live")]
    assert tags(by(j, "vote", 11)[0]) == [("Was in the paper scorer until Nov 15", "past")]
    assert tags(by(j, "done", 2)[0]) == [("In the mail triage now", "live")]
    assert tags(by(j, "note", 5)[0]) == [("Build round #7, deployed", "done")]
    assert by(j, "event")[0]["tags"][0]["state"] == "none" and "next mail check" in by(j, "event")[0]["tags"][0]["text"]
    assert tags(by(j, "rating", 1)[0]) == [("Folded into the owl's memory, update #1", "done")]
    assert ("In the owl's looks now", "live") in tags(by(j, "rating", 2)[0]) and "(1 of 15)" in by(j, "rating", 2)[0]["tags"][1]["text"]
    work = by(j, "reply", "backup:0")[0]
    assert work["text"] == "use restic" and tags(work) == [("Sent to the backend role", "done"), ("Request #23, waiting for a build round", "waiting")]
    assert tags(by(j, "reply", "backup:1")[0]) == [("Sent to the backend role", "done")]
    assert tags(by(j, "answer", "gdocs")[0]) == [("Declined; the architect role reads it at its next task", "off"), ("Your note goes to the architect role", "done")]
    assert {e["id"] for e in by(j, "request")} == {"20", "21", "22"}  # the board's request shows under its reply
    assert tags(by(j, "request", 20)[0]) == [("Request #20 → build round #7, deployed", "done")]
    assert tags(by(j, "request", 21)[0]) == [("Request #21, waiting for a build round", "waiting")]
    assert tags(by(j, "request", 22)[0])[0] == ("Request #22, dismissed", "off")
    assert tags(by(j, "rule", 1)[0]) == [("Mail triage follows it until 2026-11-22", "live")]
    assert tags(by(j, "rule", 2)[0])[0][1] == "off"
    assert {r["reader"] for r in j["readers"]} == {"paper scorer", "mail triage"}  # build rounds are not listed as readers
    assert "profile.md" in j["profile"]


def test_search_finds_the_owners_words_and_closed_board_replies(house):
    c, root = house
    (root / "wiki" / "board-closed.yaml").write_text(
        "closed:\n- id: stanford-mail\n  title: Forward Stanford mail\n  text: Forward it\n  role: backend\n  closed: '2026-11-16'\n"
        "  replies:\n  - text: forwarded restic logs too\n    'on': '2026-11-16'\n  - text: agent answer\n    by: backend\n    'on': '2026-11-16'\n")
    j = feed.search(c, "Restic", now=NOW, root=root)
    assert {e["id"] for e in j["entries"]} == {"backup:0", "stanford-mail:0"} and j["n"] == 2
    closed = next(e for e in j["entries"] if e["id"] == "stanford-mail:0")
    assert ("Item closed 2026-11-16", "past") in [(t["text"], t["state"]) for t in closed["tags"]]
    assert feed.search(c, "  ", now=NOW, root=root)["n"] == 0


def test_a_short_window_and_a_house_without_the_newer_tables(house, tmp_path):
    c, root = house
    later = NOW + dt.timedelta(days=40)
    assert feed.timeline(c, 30, now=later, root=root)["days"] == []
    bare = db.connect(tmp_path / "bare.sqlite")
    bare.execute("CREATE TABLE feedback (id INTEGER PRIMARY KEY)")
    j = feed.timeline(bare, 30, now=NOW, root=tmp_path / "nowhere")
    assert j["days"] == [] and j["readers"] == []


def test_receipts_are_one_row_per_reader_and_never_commit_an_open_transaction(house):
    c, _ = house
    used(c, "mail triage", "done", [2])
    used(c, "mail triage", "done", [2])
    assert c.execute("SELECT uses FROM feedback_uses WHERE reader = 'mail triage' AND ref = '2'").fetchone()[0] == 3
    c.execute("INSERT INTO notes(kind, text) VALUES ('text', 'half done')")  # the caller's transaction, still open
    used(c, "morning briefing", "note", [5])
    assert c.in_transaction  # left for the caller to commit
    c.rollback()
    assert c.execute("SELECT COUNT(*) FROM feedback_uses WHERE reader = 'morning briefing'").fetchone()[0] == 0
    assert used(c, "x", "nonsense", [1]) == 0 and used(None, "x", "vote", [1]) == 0 and used(c, "x", "vote", []) == 0


def test_trends_are_plain_counts_of_the_same_entries(house):
    c, root = house
    j = feed.timeline(c, 30, now=NOW, root=root)
    st = j["stats"]
    assert st["total"] == sum(j["counts"].values()) == 15
    assert len(st["per_day"]) == 30 and st["per_day"][-1]["day"] == "2026-11-16" and sum(d["n"] for d in st["per_day"]) == 15
    assert [w["week"] for w in st["weeks"]] == ["2026-11-16", "2026-11-09"]  # Mondays, newest first
    assert sum(w["n"] for w in st["weeks"]) == 15 and st["up"] == sum(w["up"] for w in st["weeks"])
    assert sum(st["outcomes"].values()) == 15 and st["used"] == st["outcomes"]["live"] + st["outcomes"]["done"] + st["outcomes"]["past"]
    assert feed.outcome({"tags": [{"state": "waiting"}, {"state": "live"}]}) == "live" and feed.outcome({"tags": []}) == "none"


def test_a_vote_cited_in_profile_md_says_so(house):
    c, root = house
    (root / "profile.md").write_text("# Taste\n\n## Learned from votes\n- Prefers hardware readout papers <!-- votes: 10 -->\n\n"
                                     "## For now\n- (until 2026-11-10) More on IBM <!-- votes: 11 -->\n")
    j = feed.timeline(c, 30, now=NOW, root=root)
    v10, v11 = by(j, "vote", 10)[0]["tags"], by(j, "vote", 11)[0]["tags"]
    assert v10[0] == {"text": "In profile.md", "state": "done", "title": "Prefers hardware readout papers"}
    assert v11[0]["text"] == "Was in profile.md until 2026-11-10" and v11[0]["state"] == "past"
