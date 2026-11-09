"""Send mail through the Gmail API over HTTPS (DigitalOcean blocks SMTP ports).

Needs in .env: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN (see core/notify/gmail_oauth.py).
Scope used: gmail.send only. Access tokens are fetched per send and never stored.
"""
from __future__ import annotations

import base64
from email.message import EmailMessage

import httpx

from core.config import secret

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
SCOPE = "https://www.googleapis.com/auth/gmail.send"


def configured() -> bool:
    return all(secret(k) for k in ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN"))


def access_token(client: httpx.Client) -> str:
    r = client.post(TOKEN_URL, data={
        "client_id": secret("GMAIL_CLIENT_ID"), "client_secret": secret("GMAIL_CLIENT_SECRET"),
        "refresh_token": secret("GMAIL_REFRESH_TOKEN"), "grant_type": "refresh_token"})
    if r.status_code != 200:
        raise RuntimeError(f"gmail token refresh failed: HTTP {r.status_code} {r.text[:200]}")
    return r.json()["access_token"]


def send(msg: EmailMessage, transport: httpx.BaseTransport | None = None) -> str:
    """Send a prepared EmailMessage. Returns the Gmail message id."""
    with httpx.Client(timeout=30, transport=transport) as client:
        tok = access_token(client)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        r = client.post(SEND_URL, json={"raw": raw}, headers={"Authorization": f"Bearer {tok}"})
        if r.status_code != 200:
            raise RuntimeError(f"gmail send failed: HTTP {r.status_code} {r.text[:200]}")
        return r.json().get("id", "?")
