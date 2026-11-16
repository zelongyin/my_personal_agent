"""Each reader of the owner's feedback leaves a receipt for exactly what it put in its prompt."""
from __future__ import annotations

from core import db


def test_readers_leave_receipts(tmp_path):
    from apps.briefing import context
    from apps.digest.rank import score
    from apps.mailbox import triage
    c = db.connect(tmp_path / "r.sqlite")
    db.init(c)
    c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (1,'digest','arxiv','a','u','Paper','h1')")
    c.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash) VALUES (2,'mailbox','gmail','b','u','Mail','h2')")
    c.execute("INSERT INTO mail(item_id, account, folder, uidvalidity, uid, from_addr, status, done_at) VALUES (2,'a','INBOX',1,1,'s@x','done','2026-11-15T10:00:00Z')")
    c.execute("INSERT INTO feedback(id, item_id, verdict, note) VALUES (10, 1, 1, 'more')")
    c.execute("INSERT INTO feedback(id, item_id, verdict, note) VALUES (11, 2, -1, NULL)")
    c.execute("INSERT INTO notes(id, kind, text) VALUES (5, 'text', 'a note')")
    c.execute("INSERT INTO event_feedback(google_id, item_id, calendar, summary, verdict) VALUES ('g1', 2, 'From the agent', 'E', -1)")
    c.commit()
    assert "more" in score.vote_examples(c)
    assert "Mail" in triage.examples(c) and "E" in triage.event_examples(c)
    context.feedback_block(c)
    got = {(r["reader"], r["kind"], r["ref"]) for r in c.execute("SELECT reader, kind, ref FROM feedback_uses")}
    assert got == {("paper scorer", "vote", "10"), ("mail triage", "done", "2"), ("mail triage", "vote", "11"),
                   ("mail event finder", "event", "g1"), ("morning briefing", "vote", "10"), ("morning briefing", "vote", "11"),
                   ("morning briefing", "note", "5")}
