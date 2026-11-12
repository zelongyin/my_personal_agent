"""Mailbox furniture: parsing, storage, triage parsing, newsletter export, dry pipeline, API."""
from __future__ import annotations

from email.message import EmailMessage

import pytest

from apps.mailbox import imap, news, store, triage
from apps.mailbox import run as mrun
from apps.mailbox.text import article_links, parse_html
from core import db

HTML = """<html><body><div><h2><a href="https://news.example.com/a/quantum-chip-breakthrough">Researchers unveil new quantum chip design</a></h2>
<p>A longer story about transmons.</p><a href="https://news.example.com/b/markets-fall-on-rate-fears">Markets fall as rate fears return to Wall Street</a>
<a href="https://twitter.com/x">Share on Twitter</a> <a href="https://list-manage.com/unsub">Unsubscribe from this list</a>
<a href="https://news.example.com/c">Read more</a></div><style>.x{}</style></body></html>"""


def message(subject="Hello", frm="Ada Lovelace <ada@example.com>", list_id=None, html=None, text="Plain body here.", mid="<m1@example.com>"):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"], msg["Message-ID"] = frm, "Zelong <z@example.com>", subject, mid
    msg["Date"] = "Mon, 09 Nov 2026 10:00:00 -0800"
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
        self.raw = {5: message(mid="<p@x>", subject="Meeting tomorrow?"), 6: message(mid="<q@x>", frm="no-reply@svc.com", subject="Your code")}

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
    assert version == "2" and "<examples>\n" + ex + "\n</examples>" in system and "{{" not in system
