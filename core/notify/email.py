"""Daily digest email (ADDENDUM 01 §A).

Transports (settings.notify.email_transport): `gmail_api` (HTTPS; default, since the host blocks SMTP)
or `smtp` (Gmail app password, SSL 465, ported from arxiv-digest). Dry runs, or missing credentials,
write the message to data/outbox/ instead of sending; so does a delivery failure.
"""
from __future__ import annotations

import datetime as dt
import re
import smtplib
import sqlite3
import ssl
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from core import db
from core.config import ROOT, secret, settings
from core.notify import gmail_api
from core.web import build as web_build

OUTBOX = ROOT / "data" / "outbox"


def _transport() -> str:
    return getattr(settings().notify, "email_transport", "gmail_api") or "gmail_api"


def _creds() -> tuple[str, str, str] | None:
    """(sender, password-or-empty, to) if this transport can send, else None."""
    s = settings()
    sender, to = secret("GMAIL_ADDRESS"), s.notify.email_to
    if not (sender and to):
        return None
    if _transport() == "gmail_api":
        return (sender, "", to) if gmail_api.configured() else None
    pw = secret("GMAIL_APP_PASSWORD").replace(" ", "")
    return (sender, pw, to) if pw else None


def _send(subject: str, html_body: str | None, text_body: str, dry: bool, name: str, log=print) -> str:
    creds = None if dry else _creds()
    if creds is None:
        OUTBOX.mkdir(parents=True, exist_ok=True)
        path = OUTBOX / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{name}.{'html' if html_body else 'txt'}"
        path.write_text(html_body or text_body, encoding="utf-8")
        reason = "dry run" if dry else f"{_transport()} credentials missing in .env, or notify.email_to unset"
        return f"written to {path} ({reason})"
    sender, pw, to = creds
    try:
        if _transport() == "gmail_api":
            return _gmail_api_send(subject, html_body, text_body, sender, to)
        return _smtp_send(subject, html_body, text_body, sender, pw, to, log)
    except (smtplib.SMTPException, OSError, RuntimeError) as e:
        OUTBOX.mkdir(parents=True, exist_ok=True)
        path = OUTBOX / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{name}.{'html' if html_body else 'txt'}"
        path.write_text(html_body or text_body, encoding="utf-8")
        raise EmailUndeliverable(f"SMTP failed ({type(e).__name__}: {e}); copy kept at {path}") from e


class EmailUndeliverable(RuntimeError):
    """The message could not be sent; a copy was written to data/outbox/."""


def _message(subject: str, html_body: str | None, text_body: str, sender: str, to: str) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = Address(display_name="pa · digest", addr_spec=sender)
    msg["To"] = to
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=sender.rsplit("@", 1)[-1])
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    return msg


def _gmail_api_send(subject: str, html_body: str | None, text_body: str, sender: str, to: str) -> str:
    mid = gmail_api.send(_message(subject, html_body, text_body, sender, to))
    return f"sent to {to} via Gmail API (id {mid})"


def _smtp_send(subject: str, html_body: str | None, text_body: str, sender: str, pw: str, to: str, log) -> str:
    msg = _message(subject, html_body, text_body, sender, to)
    ctx = ssl.create_default_context()
    sent = False
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=15) as server:
            server.login(sender, pw)
            server.send_message(msg)
            sent = True
    except (smtplib.SMTPException, OSError) as e:
        if not sent:
            raise
        log(f"  (email sent; ignoring disconnect error: {e})")
    return f"sent to {to}"


def already_sent_today(conn: sqlite3.Connection) -> bool:
    row = conn.execute("SELECT 1 FROM runs WHERE app='digest' AND notified_at IS NOT NULL"
                       " AND date(notified_at, 'localtime') = date('now', 'localtime') LIMIT 1").fetchone()
    return bool(row)


def send_digest(conn: sqlite3.Connection, run_id: int, dry: bool = False, force: bool = False, log=print) -> str:
    """Email today's digest (all of today's scored items). One email per day unless force."""
    if not settings().notify.email:
        return "email disabled in settings"
    if not force and not dry and already_sent_today(conn):
        return "already emailed today; skipped"
    ctx = web_build.email_context(conn)
    if ctx is None:
        return "nothing to send"
    html_body = web_build.env().get_template("email.html").render(**ctx)
    picks = [i for i in ctx["items"] if i["score"] >= 6]
    text = "\n".join([f"Daily digest · {ctx['date']}", f"{len(picks)} picks from {ctx['n_items']} new items", ""]
                     + [f"{n}. {i['title']} ({i['score']}/10)\n   {i['url']}" for n, i in enumerate(picks, 1)]
                     + ["", f"Everything: {ctx['private_url']}"])
    subject = f"☀️ digest · {len(picks)} picks · {ctx['date_short']}"
    out = _send(subject, html_body, text, dry, name=f"digest-{run_id}", log=log)
    if out.startswith("sent"):
        conn.execute("UPDATE runs SET notified_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = ?", (run_id,))
        conn.commit()
    return out


TOLD = "digest.failure_told"  # kv: the cause the owner was last emailed about, cleared when a run works again


def failure_cause(error: str) -> str:
    """The error without what changes from run to run (request ids, numbers), so an hourly retry reads as the same one."""
    line = re.sub(r"['\"]?request_id['\"]?\s*:\s*['\"][^'\"]*['\"]|\breq_\w+", "", str(error).strip().split("\nTraceback", 1)[0])
    return re.sub(r"\d+", "#", line)[:300]


def send_failure(conn: sqlite3.Connection, run_id: int, error: str, detail: str = "", dry: bool = False, log=print) -> str:
    """Email a failed run once per cause (owner, 2026-12-30: an empty API account emailed on every hourly retry): the
    same cause stays quiet until a run works again (failure_over); another cause is emailed."""
    cause = failure_cause(error)
    if not dry and db.kv_get(conn, TOLD) == cause:
        return "same failure as the last one emailed; skipped"
    text = (f"The digest run {run_id} failed.\n\n{error}\n{detail}\n\nLogs: journalctl -u digest.service -n 100\n\n"
            "The digest keeps retrying. You will not be emailed about this cause again until a run has worked.")
    out = _send(f"⚠️ digest run {run_id} failed", None, text, dry, name=f"failure-{run_id}", log=log)
    if out.startswith("sent"):
        db.kv_set(conn, TOLD, cause)
        conn.commit()
    return out


def failure_over(conn: sqlite3.Connection) -> None:
    """A run worked: the next failure is news again, whatever its cause."""
    if db.kv_get(conn, TOLD):
        db.kv_set(conn, TOLD, "")
        conn.commit()


def send_alert(subject: str, text: str, name: str = "alert", log=print) -> str:
    """Plain-text notification to the owner (used by furniture, e.g. mailbox key-message alerts)."""
    return _send(subject, None, text, False, name=name, log=log)


def send_test(log=print) -> str:
    return _send("pa · test email", None, "If you can read this, the digest can reach you.", False, name="test", log=log)


if __name__ == "__main__":  # python -m core.notify.email test | <run_id>
    import sys

    from core import db

    arg = sys.argv[1] if len(sys.argv) > 1 else "test"
    print(send_test() if arg == "test" else send_digest(db.connect(), int(arg), force=True))
