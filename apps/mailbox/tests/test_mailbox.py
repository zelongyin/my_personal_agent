"""Mailbox furniture: parsing, storage, triage parsing, newsletter export, dry pipeline, API."""
from __future__ import annotations

import json
import time
from email.message import EmailMessage
from email.utils import formatdate

import pytest

from apps.mailbox import imap, news, store, triage
from apps.mailbox import run as mrun
from apps.mailbox.text import article_links, parse_html
from core import db

HTML = """<html><body><div><h2><a href="https://news.example.com/a/quantum-chip-breakthrough">Researchers unveil new quantum chip design</a></h2>
<p>A longer story about transmons.</p><a href="https://news.example.com/b/markets-fall-on-rate-fears">Markets fall as rate fears return to Wall Street</a>
<a href="https://twitter.com/x">Share on Twitter</a> <a href="https://list-manage.com/unsub">Unsubscribe from this list</a>
<a href="https://news.example.com/c">Read more</a></div><style>.x{}</style></body></html>"""


def message(subject="Hello", frm="Ada Lovelace <ada@example.com>", list_id=None, html=None, text="Plain body here.",
            mid="<m1@example.com>", date="Mon, 09 Nov 2026 10:00:00 -0800"):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"], msg["Message-ID"] = frm, "Zelong <z@example.com>", subject, mid
    msg["Date"] = date
    if list_id:
        msg["List-Id"] = list_id
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    return msg.as_bytes()


def test_parse_message_and_html():
    m = imap.parse_message(message(html=HTML, list_id='"Example News" <news.example.com>'), uid=7, uidvalidity=1, thread_id="42", labels=["\\Inbox"])
    assert m.from_addr == "ada@example.com" and m.from_name == "Ada Lovelace" and m.subject == "Hello"
    assert m.date and m.date.isoformat().startswith("2026-11-09T10:00:00-08:00")
    assert m.list_name == "Example News" and m.external_id == "<m1@example.com>" and "rfc822msgid" in m.gmail_url
    assert m.text == "Plain body here." and "<a" in m.html
    text, links = parse_html(HTML)
    assert "transmons" in text and ".x{}" not in text
    arts = article_links(links)
    assert [a["title"][:10] for a in arts] == ["Researcher", "Markets fa"]  # social, unsubscribe and "Read more" dropped


def test_fetch_header_parsing():
    uid, thrid, labels = imap._parse_fetch_header(b'12 (X-GM-THRID 1783 X-GM-LABELS (\\Inbox "Quantum stuff") UID 345 BODY[] {100}')
    assert (uid, thrid) == (345, "1783") and labels == ["\\Inbox", "Quantum stuff"]


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "m.sqlite")
    db.init(c)
    return c


def test_store_triage_status(conn):
    mails = [imap.parse_message(message(mid="<a@x>"), 1, 9), imap.parse_message(message(mid="<b@x>", subject="This week", list_id="<l.x>", html=HTML), 2, 9)]
    ids = store.save(conn, "me@gmail.com", "INBOX", mails)
    assert len(ids) == 2 and store.save(conn, "me@gmail.com", "INBOX", mails) == []  # idempotent
    assert store.last_uid(conn, "me@gmail.com", "INBOX", 9) == 2
    assert conn.execute("SELECT app FROM items WHERE id=?", (ids[0],)).fetchone()["app"] == "mailbox"
    res = triage.MockTriage().triage(triage.inputs_for(conn, store.untriaged_ids(conn)))
    run_id = conn.execute("INSERT INTO runs(app) VALUES ('mailbox')").lastrowid
    store.apply_triage(conn, run_id, res.rows, "mock", "1")
    rows = {r["item_id"]: r for r in store.listing(conn)}
    assert rows[ids[1]]["kind"] == "newsletter" and rows[ids[0]]["priority"] == 6 and store.untriaged_ids(conn) == []
    assert store.set_status(conn, ids[0], True)["status"] == "done"
    assert store.set_status(conn, ids[0], False)["done_at"] is None


def test_identical_copies_fold_into_one(conn):
    """Four identical 'Security alert' mails (same sender, same subject) show as one card; Done covers all of them."""
    alerts = [imap.parse_message(message(mid=f"<g{i}@x>", frm="Google <no-reply@accounts.google.com>", subject="Security alert"), 10 + i, 9) for i in range(4)]
    other = [imap.parse_message(message(mid="<h@x>", frm="Google <no-reply@accounts.google.com>", subject="Re: Security alert"), 20, 9),
             imap.parse_message(message(mid="<k@x>", frm="Ada <ada@example.com>", subject="Security alert"), 21, 9)]
    ids = store.save(conn, "me@gmail.com", "INBOX", alerts + other)
    conn.execute("UPDATE mail SET priority=9, kind='alert', summary='New sign-in.'")
    conn.commit()
    rows = store.listing(conn)
    assert len(rows) == 2  # Google's five (one with a Re:) → one; Ada's own → one
    g = next(r for r in rows if r["from_addr"] == "no-reply@accounts.google.com")
    assert g["copies"] == 5 and len(g["copy_ids"]) == 4 and g["item_id"] not in g["copy_ids"]
    assert next(r for r in rows if r["from_addr"] == "ada@example.com")["copies"] == 1
    assert store.dupe_key("A@X", " Fwd: RE:  Hello   there ") == ("a@x", "hello there")
    # the same subject a week apart (a weekly newsletter) is not a copy
    week = [{"item_id": 1, "from_addr": "n@x", "title": "This week", "status": "open", "published_at": "2026-11-09T10:00:00Z"},
            {"item_id": 2, "from_addr": "n@x", "title": "This week", "status": "open", "published_at": "2026-11-02T10:00:00Z"}]
    assert [r["copies"] for r in store.collapse(week)] == [1, 1]
    assert store.set_status(conn, g["item_id"], True)["status"] == "done"
    assert conn.execute("SELECT COUNT(*) FROM mail WHERE status='done'").fetchone()[0] == 5  # Ada's stays open
    rows = store.listing(conn)
    assert [r["status"] for r in rows] == ["open", "done"] and rows[1]["copies"] == 5
    assert store.set_status(conn, ids[0], False, with_copies=False)["status"] == "open"
    assert conn.execute("SELECT COUNT(*) FROM mail WHERE status='done'").fetchone()[0] == 4
    # the alert goes out once per group (Google's reopened one, Ada's) and marks every open copy alerted
    conn.execute("UPDATE mail SET status='open'")
    conn.commit()
    assert mrun.alert(conn, {"alert_threshold": 8}, dry=True, log=lambda *_: None) == 2
    assert conn.execute("SELECT COUNT(*) FROM mail WHERE alerted_at IS NULL").fetchone()[0] == 0


def test_triage_parse_drops_invalid():
    rows, inv, miss = triage.parse({"messages": [
        {"id": "1", "priority": 9, "kind": "action", "summary": "Sign the form by Friday.", "needs_reply": True},
        {"id": "1", "priority": 9, "kind": "action", "summary": "dup", "needs_reply": True},
        {"id": "2", "priority": 11, "kind": "work", "summary": "x", "needs_reply": False},
        {"id": "9", "priority": 1, "kind": "other", "summary": "x", "needs_reply": False},
    ]}, {"1", "2", "3"})
    assert [r.id for r in rows] == ["1"] and inv == 3 and miss == 2


def test_newsletter_export(conn):
    ids = store.save(conn, "me@gmail.com", "INBOX", [imap.parse_message(message(mid="<n@x>", list_id='"Example News" <l.x>', html=HTML), 3, 9)])
    conn.execute("UPDATE mail SET kind='newsletter', priority=3 WHERE item_id=?", (ids[0],))
    conn.commit()
    assert news.export(conn, client=None, log=lambda *_: None) == 2
    assert news.export(conn, client=None, log=lambda *_: None) == 0  # exported once
    r = conn.execute("SELECT source, url, title, raw FROM items WHERE app='digest' AND source='newsletter' ORDER BY id").fetchall()
    assert len(r) == 2 and "Example News" in r[0]["raw"] and r[0]["url"].startswith("https://news.example.com/a/")


class FakeImap:
    def __init__(self):
        # yesterday: the page lists a window (app.yaml show_days), so a pinned date would age out of it
        y = formatdate(time.time() - 86400, localtime=True)
        self.raw = {5: message(mid="<p@x>", subject="Meeting tomorrow?", date=y),
                    6: message(mid="<q@x>", frm="no-reply@svc.com", subject="Your code", date=y)}

    def select(self, folder, readonly=True):
        return "OK", [b"2"]

    def response(self, key):
        return key, [b"77"]

    def uid(self, cmd, *args):
        if cmd == "search":
            return "OK", [b"5 6"]
        parts = []
        for u in [int(x) for x in args[0].split(",")]:
            parts.append((f"1 (X-GM-THRID 9 X-GM-LABELS (\\Inbox) UID {u} BODY[] {{1}}".encode(), self.raw[u]))
            parts.append(b")")
        return "OK", parts

    def logout(self):
        pass


def test_dry_pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr(mrun, "IMAP_CONNECT", lambda u, p: FakeImap())
    monkeypatch.setattr(mrun, "secret", lambda k, required=False: {"GMAIL_ADDRESS": "me@gmail.com", "GMAIL_APP_PASSWORD": "pw"}.get(k, ""))
    dbp, site = tmp_path / "d.sqlite", tmp_path / "site"
    assert mrun.main(["--dry", "--db", str(dbp), "--site", str(site)]) == 0
    html = (site / "private" / "mailbox.html").read_text()
    assert "Meeting tomorrow?" in html and "Your code" in html and 'data-verdict="1"' in html
    c = db.connect(dbp)
    assert c.execute("SELECT status FROM runs WHERE app='mailbox'").fetchone()["status"] == "ok"
    assert c.execute("SELECT COUNT(*) FROM mail WHERE priority IS NOT NULL").fetchone()[0] == 2
    assert mrun.main(["--dry", "--db", str(dbp), "--site", str(site)]) == 0  # second run: nothing new, still ok
    assert c.execute("SELECT COUNT(*) FROM mail").fetchone()[0] == 2


def test_done_marks_and_votes_become_triage_examples(conn):
    mails = [imap.parse_message(message(mid="<a@x>"), 1, 9), imap.parse_message(message(mid="<b@x>", subject="This week", list_id="<l.x>", html=HTML), 2, 9)]
    ids = store.save(conn, "me@gmail.com", "INBOX", mails)
    assert triage.examples(conn) == "(nothing yet)" and triage.examples(None) == "(nothing yet)"
    res = triage.MockTriage().triage(triage.inputs_for(conn, store.untriaged_ids(conn)))
    store.apply_triage(conn, conn.execute("INSERT INTO runs(app) VALUES ('mailbox')").lastrowid, res.rows, "mock", "1")
    store.set_status(conn, ids[0], True)
    conn.execute("INSERT INTO feedback(item_id, verdict, note) VALUES (?, -1, 'never need these')", (ids[1],))
    conn.commit()
    ex = triage.examples(conn)
    lines = ex.splitlines()
    assert len(lines) == 2 and any(ln.startswith("- done (given 6, personal):") for ln in lines)
    assert any(ln.startswith("- not useful (given 3):") and "This week" in ln and 'they wrote: "never need these"' in ln for ln in lines)
    system, version = triage.system_prompt(conn)
    assert version == "6" and "<examples>\n" + ex + "\n</examples>" in system and "{{" not in system
    assert "<rules>\n(none in force)\n</rules>" in system and system.index("<rules>") < system.index("<examples>")


def test_triage_event_is_optional_and_malformed_events_are_dropped():
    from apps.mailbox import triage as tri
    rows, inv, miss = tri.parse({"messages": [
        {"id": "1", "priority": 6, "kind": "notification", "summary": "Seminar.", "needs_reply": False,
         "event": {"title": " AMO seminar:  Scarlett Yu ", "date": "2026-11-12", "start": "13:00", "end": "14:00", "location": "Varian 355"}},
        {"id": "2", "priority": 2, "kind": "promotion", "summary": "Ad.", "needs_reply": False, "event": None},
        {"id": "3", "priority": 5, "kind": "work", "summary": "Bad date.", "needs_reply": False,
         "event": {"title": "x", "date": "Nov 12", "start": "1pm", "end": "", "location": ""}},
    ]}, {"1", "2", "3"})
    assert inv == 0 and miss == 0 and len(rows) == 3
    assert rows[0].event.title == "AMO seminar: Scarlett Yu" and rows[0].event.location == "Varian 355"
    assert rows[1].event is None and rows[2].event is None and rows[2].priority == 5  # the message keeps its triage


def test_mail_events_go_to_the_from_mail_calendar_once(conn, monkeypatch):
    import datetime as dt
    import json

    from apps.calendar import write
    from apps.calendar.tests.test_write import FakeGoogle
    from apps.mailbox import events

    class Fake(FakeGoogle):
        def _get(self, path, **params):
            j = super()._get(path, **params)
            j["items"].append({"id": "frommail-id", "accessRole": "owner", "summary": "From the agent"})
            return j

    write.CLIENT = Fake()
    try:
        day = (dt.date.today() + dt.timedelta(days=3)).isoformat()
        ev = {"title": "AMO seminar: Scarlett Yu", "date": day, "start": "13:00", "end": "14:00", "location": "Varian 355"}
        for item_id, subject, e in ((1, "[amo-seminars] Seminar Announcement", ev), (2, "[amo-seminars] Reminder - Seminar", ev),
                                    (3, "Old talk", {**ev, "date": "2026-01-05", "title": "Old talk"})):
            conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (?, 'mailbox', 'gmail', ?, 'u', ?, ?)", (item_id, f"x{item_id}", subject, f"h{item_id}"))
            conn.execute("INSERT INTO mail(item_id, account, uidvalidity, uid, from_addr, event) VALUES (?, 'me@example.com', 1, ?, 'amo-seminars@lists.stanford.edu', ?)",
                         (item_id, item_id, json.dumps(e)))
        conn.commit()
        import apps.calendar.build as cbuild
        import apps.calendar.policy as policy
        monkeypatch.setattr(cbuild, "build", lambda *a, **k: [])
        policy.RANKER = policy.MockPolicy()
        try:
            n, errors = events.to_calendar(conn, {"events_calendar": "From the agent"}, dry=False, log=lambda *_: None)
        finally:
            policy.RANKER = None
        assert (n, errors) == (1, [])
        method, path, body = write.CLIENT.calls[-1]
        assert method == "POST" and path == "/calendars/frommail-id/events" and body["summary"] == "AMO seminar: Scarlett Yu"
        assert body["location"] == "Varian 355" and body["description"].startswith("From mail: [amo-seminars] Seminar Announcement")
        rows = {r["item_id"]: dict(r) for r in conn.execute("SELECT * FROM mail_events")}
        assert rows[1]["google_id"] == "new-ev" and rows[2]["note"] == "already on a calendar" and rows[3]["note"] == "past"
        assert conn.execute("SELECT calendar, summary FROM events").fetchone()[:] == ("Google · From the agent", "AMO seminar: Scarlett Yu")
        assert conn.execute("SELECT by_login FROM event_writes").fetchone()[0] == "mailbox"
        # nothing pending any more; a second pass writes nothing
        assert events.to_calendar(conn, {"events_calendar": "From the agent"}, dry=False, log=lambda *_: None) == (0, [])
        # the calendar does not exist yet: a clear error, the message stays pending for the next run
        write.CLIENT = FakeGoogle()
        conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (4, 'mailbox', 'gmail', 'x4', 'u', 'Talk', 'h4')")
        conn.execute("INSERT INTO mail(item_id, account, uidvalidity, uid, from_addr, event) VALUES (4, 'me@example.com', 1, 4, 'a@b', ?)",
                     (json.dumps({**ev, "title": "Another talk"}),))
        conn.commit()
        n, errors = events.to_calendar(conn, {"events_calendar": "From the agent"}, dry=False, log=lambda *_: None)
        assert n == 0 and "create it once in Google Calendar" in errors[0] and len(events.pending(conn)) == 1
    finally:
        write.CLIENT = None


def test_mail_event_dedupe_matches_a_same_time_event_with_a_shared_word(conn):
    import datetime as dt
    from zoneinfo import ZoneInfo

    from apps.calendar import signals as events  # the calendar decides since event.found (2026-11-16)
    tz = ZoneInfo("America/Los_Angeles")
    conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc) VALUES"
                 " ('Google · LINQS Meetings Calendar', 'l1', 'Group Meeting', 0, '2026-11-13T20:00:00Z', '2026-11-13T22:00:00Z'),"
                 " ('Stanford · Work', 's1', 'CQED Journal Club', 0, '2026-11-13T20:00:00Z', '2026-11-13T21:00:00Z')")
    conn.commit()
    assert events.already_there(conn, {"title": "LINQS group meeting: project overviews", "date": "2026-11-13", "start": "12:00"}, tz)
    assert events.already_there(conn, {"title": "group meeting", "date": "2026-11-13", "start": "12:00"}, tz)
    assert not events.already_there(conn, {"title": "AMO seminar: Scarlett Yu", "date": "2026-11-13", "start": "12:00"}, tz)  # same time, nothing in common
    assert not events.already_there(conn, {"title": "Group Meeting", "date": "2026-11-13", "start": "13:00"}, tz)  # other time
    assert not events.already_there(conn, {"title": "Group retreat", "date": "2026-11-13", "start": ""}, tz)  # all-day: exact title only
    assert dt.date.fromisoformat("2026-11-13")


def test_newsletter_kinds_file_a_sender_elsewhere_or_off(conn):
    from core.web.build import tab_of

    assert news.kind_for("gurufocus@gurufocus.com", "", "GuruFocus", {"gurufocus.com": "markets"}) == "markets"
    assert news.kind_for("no_reply@marketing.us.moomoo.com", "", "Moomoo US", {"moomoo.com": "markets"}) == "markets"  # a parent domain
    assert news.kind_for("a@b.com", '"Example News" <l.x>', "", {"example news": "off"}) == "off"  # by list name
    assert news.kind_for("a@b.com", "", "", {"other.com": "markets"}) == "news"
    ids = store.save(conn, "me@gmail.com", "INBOX", [imap.parse_message(message(mid="<n@x>", list_id='"Example News" <l.x>', html=HTML), 3, 9)])
    conn.execute("UPDATE mail SET kind='newsletter', priority=3 WHERE item_id=?", (ids[0],))
    conn.commit()
    assert news.export(conn, client=None, log=lambda *_: None, kinds={"news.example.com": "markets", "example news": "markets"}) == 2
    raw = json.loads(conn.execute("SELECT raw FROM items WHERE source='newsletter' LIMIT 1").fetchone()["raw"])
    assert raw["extra"]["kind"] == "markets" and tab_of({"source": "newsletter", "extra": raw["extra"]}, {}) == "markets"
    assert news.restamp(conn, {"example news": "research"}) == 2 and news.restamp(conn, {"example news": "research"}) == 0
    raw = json.loads(conn.execute("SELECT raw FROM items WHERE source='newsletter' LIMIT 1").fetchone()["raw"])
    assert tab_of({"source": "newsletter", "extra": raw["extra"]}, {}) == "research"
    ids = store.save(conn, "me@gmail.com", "INBOX", [imap.parse_message(message(mid="<m@x>", list_id='"Promo" <p.x>', html=HTML), 4, 9)])
    conn.execute("UPDATE mail SET kind='newsletter', priority=2 WHERE item_id=?", (ids[0],))
    conn.commit()
    assert news.export(conn, client=None, log=lambda *_: None, kinds={"promo": "off"}) == 0  # off: kept in the mailbox only
    assert conn.execute("SELECT news_at FROM mail WHERE item_id=?", (ids[0],)).fetchone()[0]



def test_a_bare_off_in_yaml_is_honoured_not_silently_dropped():
    """YAML 1.1 reads `off` as the boolean False; kind_for must still treat it as off."""
    import yaml

    from apps.mailbox.news import kind_for

    kinds = yaml.safe_load("CVS ExtraCare: off\nquoted: 'off'\ngurufocus.com: markets\n")
    assert kinds["CVS ExtraCare"] is False                       # this is what tripped it up
    assert kind_for("deals@cvs.com", None, "CVS ExtraCare", kinds) == "off"
    assert kind_for("a@b.com", None, "quoted", kinds) == "off"
    assert kind_for("x@gurufocus.com", None, "GuruFocus", kinds) == "markets"
    assert kind_for("someone@example.com", None, "Nobody", kinds) == "news"


def test_send_times_reach_the_reader_in_local_time_with_the_weekday():
    """Stored in UTC, a Sunday-evening reminder read as Monday (the NEMO booking, 2026-11-15)."""
    from apps.mailbox.triage import local_date
    assert local_date("2026-11-16T02:00:25Z") == "Sun 2026-11-15 18:00 PST (UTC-08:00)"
    assert local_date("2026-07-01T19:30:00Z") == "Wed 2026-07-01 12:30 PDT (UTC-07:00)"
    assert local_date("") == "" and local_date("not a date") == "not a date"


def test_event_verdicts_reach_the_reader_with_their_notes(tmp_path):
    from apps.mailbox import triage
    c = db.connect(tmp_path / "e.sqlite")
    db.init(c)
    c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (7,'mailbox','gmail','x','u','[NEMO] heidelberg reservation reminder','h')")
    c.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_addr, from_name) VALUES (7,'a','INBOX',1,1,'snf@stanford.edu','snf-access')")
    c.execute("INSERT INTO mail_events(item_id, calendar, google_id, event) VALUES (7, 'From the agent', 'g1', '{\"date\": \"2026-11-20\", \"start\": \"09:00\"}')")
    c.execute("INSERT INTO event_feedback(google_id, item_id, calendar, summary, verdict, note) VALUES ('g1',7,'From the agent','Heidelberg tool reservation',-1,'wrong date')")
    c.execute("INSERT INTO event_feedback(google_id, item_id, calendar, summary, verdict, note) VALUES ('g2',NULL,'From the agent','PhD defense',1,NULL)")
    c.execute("INSERT INTO event_feedback(google_id, item_id, calendar, summary, verdict, note) VALUES ('g3',NULL,'From the agent','Taken back',0,NULL)")
    c.commit()
    ex = triage.event_examples(c)
    assert "- not wanted: event “Heidelberg tool reservation” on 2026-11-20 09:00, from snf-access: [NEMO] heidelberg reservation reminder — they wrote: \"wrong date\"" in ex
    assert "- wanted: event “PhD defense”" in ex and "Taken back" not in ex
    system, version = triage.system_prompt(c)
    assert version == "6" and "<event_examples>\n" + ex + "\n</event_examples>" in system
    assert triage.event_examples(None) == "(none yet)"


def test_similar_mail_is_bundled_with_a_short_summary():
    """Mail an owner's rule matched, and one mailing list's mail, fold into one bundle; one person's mail never does."""
    rule_names = {2: "EBPG", 4: "EBPG", 3: "Mercedes service"}
    def m(i, title, rules=None, list_id="", frm="x@y", t="2026-12-0%dT18:00:00Z", p=8):
        return {"item_id": i, "title": title, "rules": json.dumps(rules or []), "list_id": list_id, "from_addr": frm,
                "published_at": t % (1 + i % 7), "priority": p}
    rows = [m(1, "[NEMO] [EBL: EBPG 2] EBPG 2 UP", [4]), m(2, "Advisor: draft due", p=9),
            m(3, "Re: [NEMO] ebpg2 wednesday reservation", [2]), m(4, "[EBL: EBPG 1] EBPG1 Free till 6", [4]),
            m(5, "Seminar Tuesday", list_id='"AMO" <amo.lists.stanford.edu>'), m(6, "Seminar Thursday", list_id='"AMO" <amo.lists.stanford.edu>'),
            m(7, "Advisor: second note", p=9)]
    out = store.bundles(rows, rule_names)
    assert [x.get("item_id") or x["label"] for x in out] == ["EBPG", 2, 5, 6, 7]  # the bundle sits where its first member was
    b = out[0]
    assert b["bundle"] and b["n"] == 3 and b["top"] == 8 and [r["item_id"] for r in b["rows"]] == [1, 3, 4]
    assert b["summary"].startswith("EBPG1 Free till 6 · ebpg2 wednesday reservation · EBPG 2 UP")  # newest first, tags gone
    assert b["first"] and b["last"]
    # two mails of one list are not enough (three are), and one person's mails are never bundled
    out = store.bundles(rows + [m(8, "Seminar Friday", list_id='"AMO" <amo.lists.stanford.edu>')], rule_names)
    amo = next(x for x in out if x.get("bundle") and x["label"] == "AMO")
    assert amo["n"] == 3 and all(not (x.get("bundle") and "Advisor" in x["label"]) for x in out)
    assert store.short_subject("Fwd: [NEMO] [EBL: EBPG 2] Released 10:30-11am") == "Released 10:30-11am"
    assert store.short_subject("[NEMO]") == "[NEMO]"  # nothing left after the tags: keep the subject
    assert store.bundles([m(1, "a", [4])], rule_names) == [m(1, "a", [4])]  # one alone is not a bundle


def test_a_time_change_mail_moves_its_event_instead_of_adding_a_second(conn, monkeypatch):
    """The owner, 2026-12-07: a defense announced for 9:00, then a TIME CHANGE mail for 10:00, became two events on From
    the agent. The second mail now moves the first event; a different talk the same day is still added."""
    import datetime as dt
    import json

    from apps.calendar import write
    from apps.calendar.tests.test_write import FakeGoogle
    from apps.mailbox import events

    class Fake(FakeGoogle):
        def _get(self, path, **params):
            j = super()._get(path, **params)
            j["items"].append({"id": "frommail-id", "accessRole": "owner", "summary": "From the agent"})
            return j

    import apps.calendar.build as cbuild
    import apps.calendar.policy as policy
    monkeypatch.setattr(cbuild, "build", lambda *a, **k: [])
    policy.RANKER = policy.MockPolicy()
    write.CLIENT = Fake()
    try:
        day = (dt.date.today() + dt.timedelta(days=4)).isoformat()
        first = {"title": "Yawen Xiao PhD defense", "date": day, "start": "09:00", "end": "10:00", "location": "Spilker 232"}

        def mail(item_id, subject, ev):
            conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (?, 'mailbox', 'gmail', ?, 'u', ?, ?)",
                         (item_id, f"x{item_id}", subject, f"h{item_id}"))
            conn.execute("INSERT INTO mail(item_id, account, uidvalidity, uid, from_addr, event) VALUES (?, 'me@example.com', 1, ?, 'a@b', ?)",
                         (item_id, item_id, json.dumps(ev)))
            conn.commit()
            return events.to_calendar(conn, {"events_calendar": "From the agent"}, dry=False, log=lambda *_: None)

        assert mail(1, "PhD defense: Yawen Xiao", first) == (1, [])
        assert write.CLIENT.calls[-1][0] == "POST"
        assert mail(2, "TIME CHANGE: Yawen Xiao defense", {**first, "title": "Time change: Yawen Xiao PhD defense", "start": "10:00",
                                                          "end": "11:00"}) == (1, [])
        method, path, body = write.CLIENT.calls[-1]
        assert method == "PATCH" and path.startswith("/calendars/frommail-id/events/") and body["start"]["dateTime"] == f"{day}T10:00:00"
        rows = conn.execute("SELECT summary, start_utc FROM events WHERE calendar = 'Google · From the agent'").fetchall()
        assert len(rows) == 1 and rows[0]["summary"] == "Yawen Xiao PhD defense"
        assert conn.execute("SELECT note FROM mail_events WHERE item_id = 2").fetchone()[0].startswith("moved from")
        assert conn.execute("SELECT COUNT(*) FROM event_writes WHERE action = 'edit'").fetchone()[0] == 1
        assert mail(3, "Another talk", {**first, "title": "AMO seminar", "start": "15:00", "end": "16:00"}) == (1, [])
        assert write.CLIENT.calls[-1][0] == "POST"  # another event the same day is its own
    finally:
        policy.RANKER = None
        write.CLIENT = None


def test_crossed_out_text_stays_visible():
    from apps.mailbox.text import html_to_text

    assert html_to_text("<p>Time: <s>9:00 AM</s> <b>10:00 AM</b></p>") == "Time: ~~9:00 AM~~ 10:00 AM"
    assert html_to_text('<p><span style="text-decoration: line-through">Room 101 <span>(old)</span></span> Room 202</p>') \
        == "~~Room 101 (old)~~ Room 202"
    assert html_to_text("<del>Tuesday</del> Wednesday<br>at <strike>3pm</strike>4pm") == "~~Tuesday~~ Wednesday\nat ~~3pm~~4pm"
    assert html_to_text("<p>No marks <s> </s> here</p>") == "No marks here"


def test_a_time_given_in_another_zone_is_moved_into_the_owners(conn, monkeypatch):
    """DL1732, 2026-11-28: the mail said 21:35 New York time and the house wrote 21:35 Pacific, so it also missed the
    owner's own Gmail event at 18:35. The triage now names the zone, and the event is checked and written in the owner's."""
    import datetime as dt
    import json
    from zoneinfo import ZoneInfo

    from apps.calendar import write
    from apps.calendar.tests.test_write import FakeGoogle
    from apps.mailbox import events
    from apps.mailbox.triage import MailEvent

    assert MailEvent(title="x", date="2026-12-20", tz="America/New_York").tz == "America/New_York"
    assert MailEvent(title="x", date="2026-12-20", tz="Eastern").tz == "" and MailEvent(title="x", date="2026-12-20", tz="../etc").tz == ""
    la = ZoneInfo("America/Los_Angeles")
    flight = {"title": "Flight DL1732 JFK to SFO", "date": "2026-12-20", "start": "21:35", "end": "00:55", "tz": "America/New_York"}
    assert {k: events.localize(flight, la)[k] for k in ("date", "start", "end")} == {"date": "2026-12-20", "start": "18:35", "end": "21:55"}
    talk = events.localize({"title": "Talk", "date": "2026-12-20", "start": "09:00", "end": "10:00", "tz": "Asia/Shanghai"}, la)
    assert (talk["date"], talk["start"]) == ("2026-12-19", "17:00")
    plain = {"title": "Seminar", "date": "2026-12-20", "start": "13:00", "end": "14:00", "tz": ""}
    assert events.localize(plain, la) == plain and events.localize({**plain, "tz": "America/Los_Angeles"}, la)["start"] == "13:00"

    import apps.calendar.build as cbuild
    import apps.calendar.policy as policy
    monkeypatch.setattr(cbuild, "build", lambda *a, **k: [])
    monkeypatch.setattr(events, "settings", lambda: type("S", (), {"tz": "America/Los_Angeles"})())
    policy.RANKER = policy.MockPolicy()
    write.CLIENT = FakeGoogle()
    try:
        day = (dt.date.today() + dt.timedelta(days=6)).isoformat()
        leaves = dt.datetime.fromisoformat(f"{day}T21:35").replace(tzinfo=ZoneInfo("America/New_York")).astimezone(dt.UTC)
        conn.execute("INSERT INTO events(calendar, uid, summary, all_day, start_utc, end_utc, href) VALUES ('Google · Gmail', 'fl',"
                     " 'Flight to San Francisco (DL 1732)', 0, ?, ?, 'h')", (leaves.strftime("%Y-%m-%dT%H:%M:%SZ"), leaves.strftime("%Y-%m-%dT%H:%M:%SZ")))
        conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (7, 'mailbox', 'gmail', 'x7', 'u', 'Your trip', 'h7')")
        conn.execute("INSERT INTO mail(item_id, account, uidvalidity, uid, from_addr, event) VALUES (7, 'me@example.com', 1, 7, 'delta@x', ?)",
                     (json.dumps({**flight, "date": day}),))
        conn.commit()
        assert events.to_calendar(conn, {"events_calendar": "From the agent"}, dry=False, log=lambda *_: None) == (0, [])
        row = conn.execute("SELECT note, event FROM mail_events WHERE item_id = 7").fetchone()
        assert row["note"] == "already on a calendar" and "Time as written: 21:35–00:55 New York time" in json.loads(row["event"])["description"]
        assert write.CLIENT.calls == []  # nothing written: the owner's own copy is the event
    finally:
        policy.RANKER = None
        write.CLIENT = None
