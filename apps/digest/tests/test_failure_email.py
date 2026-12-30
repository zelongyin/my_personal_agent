"""A failed digest run emails the owner once per cause, not on every hourly retry (owner, 2026-12-30)."""
from core import db
from core.notify import email

CREDIT = ("BadRequestError: Error code: 400 - {{'type': 'error', 'error': {{'type': 'invalid_request_error', 'message': 'Your credit "
          "balance is too low to access the Anthropic API.'}}, 'request_id': 'req_{}'}}")


def test_one_email_per_cause_until_a_run_works(tmp_path, monkeypatch):
    c = db.connect(tmp_path / "a.sqlite")
    db.init(c)
    sent, answer = [], ["sent to owner"]
    monkeypatch.setattr(email, "_send", lambda subject, html, text, dry, name, log=print: sent.append(text) or answer[0])
    email.send_failure(c, 1, CREDIT.format("011CiYNE"), "Traceback")
    assert email.send_failure(c, 2, CREDIT.format("9zzQ"), "Traceback").endswith("skipped") and len(sent) == 1
    email.send_failure(c, 3, "OperationalError: database is locked")  # another cause is news
    assert len(sent) == 2
    email.failure_over(c)  # a run worked, so the same cause is news again
    email.send_failure(c, 4, "OperationalError: database is locked")
    assert len(sent) == 3


def test_an_email_that_did_not_go_out_does_not_count_as_told(tmp_path, monkeypatch):
    c = db.connect(tmp_path / "a.sqlite")
    db.init(c)
    sent = []
    monkeypatch.setattr(email, "_send", lambda *a, **k: sent.append(1) or "written to data/outbox (credentials missing)")
    email.send_failure(c, 1, "OSError: no network")
    email.send_failure(c, 2, "OSError: no network")
    assert len(sent) == 2
