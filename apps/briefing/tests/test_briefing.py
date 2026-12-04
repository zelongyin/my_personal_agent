"""Briefing furniture: context assembly, validation, dry pipeline, publish."""
from __future__ import annotations

import json

from apps.briefing import context, write
from apps.briefing import run as brun
from core import db


def seed(conn):
    conn.execute("INSERT INTO runs(app, status) VALUES ('digest','ok')")
    rid = conn.execute("SELECT MAX(id) FROM runs").fetchone()[0]
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash, raw) VALUES ('digest','rss','a','u1','Fluxonium readout at 99.9%','h1', ?)",
                 (json.dumps({"extra": {"feed": "PRX Quantum"}}),))
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('digest','hn','b','u2','A new JS framework','h2')")
    conn.execute("INSERT INTO scores(item_id, run_id, score, reason, tags, model, prompt_version) VALUES (1, ?, 9, 'Core readout result.', '[]', 'mock', '1'), (2, ?, 2, 'Unrelated.', '[]', 'mock', '1')", (rid, rid))
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash, published_at) VALUES ('mailbox','gmail','<m>','u3','Can you review by Friday?','mail:1:1', strftime('%Y-%m-%dT%H:%M:%SZ','now'))")
    conn.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_name, priority, kind, summary, needs_reply) VALUES (3,'me','INBOX',1,1,'Ada',8,'action','Ada asks for a review by Friday.',1)")
    conn.execute("INSERT INTO feedback(item_id, verdict, note) VALUES (1, 1, 'more of this')")
    conn.execute("INSERT INTO briefings(day, headline, text) VALUES ('2000-01-01', 'Old', 'Yesterday was quiet.')")
    conn.commit()


def test_context_assembles_all_blocks(tmp_path):
    conn = db.connect(tmp_path / "b.sqlite")
    db.init(conn)
    seed(conn)
    data, trace = context.assemble(conn)
    assert "[9] Fluxonium readout at 99.9% (PRX Quantum)" in data and "A new JS framework" not in data  # below 5
    assert "[8] Ada: Can you review by Friday?" in data and "needs reply" in data
    assert "useful: Fluxonium" in data and "Yesterday was quiet." in data
    assert trace["items_scored"] == 2 and trace["mail"] == 1 and trace["items_listed"] == [1]


def test_identical_mails_count_once_in_the_briefing(tmp_path):
    conn = db.connect(tmp_path / "b.sqlite")
    db.init(conn)
    seed(conn)
    for i in range(4):
        conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash, published_at) VALUES ('mailbox','gmail',?,?,'Security alert',?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))",
                     (f"<g{i}>", f"u{10 + i}", f"mail:1:{10 + i}"))
        conn.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_name, from_addr, priority, kind, summary) VALUES (?,'me','INBOX',1,?,'Google','no-reply@accounts.google.com',6,'alert','A new sign-in.')",
                     (4 + i, 10 + i))
    conn.commit()
    text, meta = context.mail_block(conn, 24)
    assert meta["mail"] == 2 and "2 new emails (5 messages; identical copies counted once)" in text
    assert text.count("Security alert") == 1 and "(×4 identical copies)" in text


def test_briefing_validation_trims():
    b = write.Briefing(headline="One two three four five six seven eight nine ten eleven twelve.", text="**Bold** " + "word " * 300)
    assert len(b.headline.split()) == 10 and not b.headline.endswith(".")
    assert len(b.text.split()) == 220 and "**" not in b.text


def test_briefing_text_is_numbered_lines():
    raw = "1) Ada wants the review by Friday; say yes.\n\n2. The fluxonium paper matters for your readout chain.\n   \n3: Markets quiet."
    b = write.Briefing(headline="Three things", text=raw)
    assert b.text.split("\n") == ["1. Ada wants the review by Friday; say yes.",
                                  "2. The fluxonium paper matters for your readout chain.", "3. Markets quiet."]
    assert write.numbered_lines("just one paragraph of prose") == "just one paragraph of prose"
    long = "\n".join(f"{i}. " + "word " * 100 for i in range(1, 5))
    assert len(write.numbered_lines(long).split()) == 220 and write.numbered_lines(long).count("\n") == 2  # cut mid-list, lines kept
    assert "numbered list" in write.user_message("x") and write.system_prompt("p", 150)[1] == "3"


def test_dry_run_writes_and_publishes(tmp_path):
    dbp, site = tmp_path / "d.sqlite", tmp_path / "site"
    conn = db.connect(dbp)
    db.init(conn)
    seed(conn)
    conn.close()
    assert brun.main(["--dry", "--db", str(dbp), "--site", str(site)]) == 0
    j = json.loads((site / "private" / "briefing.json").read_text())
    assert j["headline"] == "A quiet start to the day" and "Mock briefing" in j["text"]
    assert "speechSynthesis" in (site / "private" / "briefing.js").read_text()
    voice = (site / "private" / "voice.js").read_text()  # the speaking voice: the phone's own voices, natural ones first
    assert "window.paVoice" in voice and "premium" in voice and "pa.voice" in voice
    feed = (site / "private" / "feed.js").read_text()  # the Home feed (beta): posts and their threads
    assert "api + \"active/feed\"" in feed and "paCards" in feed and "#post-" in feed
    assert brun.main(["--dry", "--db", str(dbp), "--site", str(site)]) == 0  # exists → no second write
    c = db.connect(dbp)
    assert c.execute("SELECT COUNT(*) FROM runs WHERE app='briefing'").fetchone()[0] == 1
    assert brun.main(["--dry", "--force", "--db", str(dbp), "--site", str(site)]) == 0
    assert c.execute("SELECT COUNT(*) FROM runs WHERE app='briefing'").fetchone()[0] == 2


def test_the_chat_script_parses():
    """briefing.js runs the whole Home chat: a syntax slip there blanks it, so node checks it where node is installed."""
    import shutil
    import subprocess
    from pathlib import Path

    import pytest
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    js = Path(__file__).resolve().parents[1] / "static" / "briefing.js"
    r = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
