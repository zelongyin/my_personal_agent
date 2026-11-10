"""Gmail over IMAP with an app password (port 993 is open on this host; SMTP is not).

Read-only by construction: the mailbox is selected read-only and bodies are fetched with BODY.PEEK, so
nothing is ever marked read, moved or deleted. Gmail extensions give thread ids and labels.
"""
from __future__ import annotations

import datetime as dt
import email
import email.policy
import imaplib
import re
from email.header import decode_header, make_header
from email.utils import getaddresses, parseaddr, parsedate_to_datetime
from urllib.parse import quote

from pydantic import BaseModel, Field

from .text import html_to_text

HOST = "imap.gmail.com"
FETCH_PARTS = "(X-GM-THRID X-GM-LABELS BODY.PEEK[])"
_HDR = re.compile(rb"X-GM-THRID (\d+)|UID (\d+)|X-GM-LABELS \((.*?)\)(?= [A-Z]|\))")


class Mail(BaseModel):
    uid: int
    uidvalidity: int
    message_id: str = ""
    thread_id: str = ""
    labels: list[str] = Field(default_factory=list)
    from_name: str = ""
    from_addr: str = ""
    to: list[str] = Field(default_factory=list)
    subject: str = ""
    date: dt.datetime | None = None
    list_id: str = ""
    list_name: str = ""
    text: str = ""
    html: str = ""

    @property
    def gmail_url(self) -> str:
        mid = self.message_id.strip("<>")
        return f"https://mail.google.com/mail/u/0/#search/rfc822msgid%3A{quote(mid, safe='')}" if mid else "https://mail.google.com/"

    @property
    def external_id(self) -> str:
        return self.message_id or f"uid:{self.uidvalidity}:{self.uid}"


def list_display(list_id: str) -> str:
    """'"Example News" <news.example.com>' → 'Example News'; '<l.x>' → 'l.x'."""
    name = re.sub(r"\s*<[^>]*>\s*$", "", list_id or "").strip('" ')
    return name or (list_id or "").strip("<> ")


def decode(s: str | None) -> str:
    if not s:
        return ""
    try:
        return " ".join(str(make_header(decode_header(s))).split())
    except Exception:  # noqa: BLE001
        return " ".join(str(s).split())


def _body(msg: email.message.EmailMessage) -> tuple[str, str]:
    text, html = "", ""
    try:
        part = msg.get_body(preferencelist=("plain",))
        if part is not None:
            text = part.get_content()
    except Exception:  # noqa: BLE001
        pass
    try:
        part = msg.get_body(preferencelist=("html",))
        if part is not None:
            html = part.get_content()
    except Exception:  # noqa: BLE001
        pass
    if not text and html:
        text = html_to_text(html)
    return (text or "").strip(), html or ""


def parse_message(raw: bytes, uid: int, uidvalidity: int, thread_id: str = "", labels: list[str] | None = None) -> Mail:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    name, addr = parseaddr(decode(msg.get("From")))
    date = None
    try:
        date = parsedate_to_datetime(msg.get("Date"))
        if date.tzinfo is None:
            date = date.replace(tzinfo=dt.UTC)
    except (TypeError, ValueError):
        pass
    list_id = decode(msg.get("List-Id"))
    list_name = list_display(list_id)
    text, html = _body(msg)
    return Mail(
        uid=uid, uidvalidity=uidvalidity, message_id=(msg.get("Message-ID") or "").strip(), thread_id=thread_id,
        labels=labels or [], from_name=name or addr.split("@")[0], from_addr=addr.lower(),
        to=[a.lower() for _, a in getaddresses([decode(msg.get("To", "")), decode(msg.get("Cc", ""))]) if a],
        subject=decode(msg.get("Subject")) or "(no subject)", date=date, list_id=list_id, list_name=list_name,
        text=text, html=html,
    )


def _parse_fetch_header(hdr: bytes) -> tuple[int | None, str, list[str]]:
    uid, thrid, labels = None, "", []
    for m in _HDR.finditer(hdr):
        if m.group(1):
            thrid = m.group(1).decode()
        elif m.group(2):
            uid = int(m.group(2))
        elif m.group(3) is not None:
            labels = [x.strip('"').replace("\\\\", "\\") for x in re.findall(rb'"[^"]*"|\S+', m.group(3))
                      for x in [x.decode("utf-8", "replace")]]
    return uid, thrid, labels


def connect(user: str, password: str) -> imaplib.IMAP4_SSL:
    m = imaplib.IMAP4_SSL(HOST, 993, timeout=60)
    m.login(user, password.replace(" ", ""))
    return m


def fetch_new(m: imaplib.IMAP4_SSL, folder: str, last_uid: int | None, cold_start_days: int, max_n: int,
              log=print) -> tuple[int, list[Mail]]:
    """Messages after `last_uid` (or from the last `cold_start_days` days on first run). Returns (uidvalidity, mails)."""
    typ, data = m.select(f'"{folder}"', readonly=True)
    if typ != "OK":
        raise RuntimeError(f"select {folder}: {data}")
    uidvalidity = int((m.response("UIDVALIDITY")[1] or [b"0"])[0] or 0)
    if last_uid:
        typ, data = m.uid("search", None, f"UID {last_uid + 1}:*")
    else:
        since = (dt.date.today() - dt.timedelta(days=cold_start_days)).strftime("%d-%b-%Y")
        typ, data = m.uid("search", None, f"SINCE {since}")
    uids = [int(u) for u in (data[0] or b"").split() if not last_uid or int(u) > last_uid]
    uids = sorted(uids)[-max_n:]
    mails: list[Mail] = []
    for i in range(0, len(uids), 20):
        batch = uids[i:i + 20]
        typ, data = m.uid("fetch", ",".join(map(str, batch)), FETCH_PARTS)
        if typ != "OK":
            raise RuntimeError(f"fetch: {data}")
        for part in data:
            if not isinstance(part, tuple) or len(part) < 2:
                continue
            uid, thrid, labels = _parse_fetch_header(part[0])
            if uid is None:
                continue
            try:
                mails.append(parse_message(part[1], uid, uidvalidity, thrid, labels))
            except Exception as e:  # noqa: BLE001 - one bad message must not stop the run
                log(f"  mail uid {uid}: unparseable ({type(e).__name__}: {e})")
    return uidvalidity, mails
