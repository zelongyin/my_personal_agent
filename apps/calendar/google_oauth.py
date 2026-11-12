"""Widen the house's Google consent to the calendar (keeps Gmail sending). Two steps, so it works from the phone:

    uv run python -m apps.calendar.google_oauth url        # prints the URL to open and allow
    uv run python -m apps.calendar.google_oauth finish URL # paste the localhost URL the browser landed on

The new refresh token replaces GMAIL_REFRESH_TOKEN in .env (same client, scopes: gmail.send + calendar).
"""
from __future__ import annotations

import sys
import urllib.parse

import httpx

from core.config import secret
from core.notify.gmail_api import AUTH_URL, TOKEN_URL
from core.notify.gmail_api import SCOPE as GMAIL_SCOPE
from core.notify.gmail_oauth import REDIRECT, write_env

from .google import SCOPES

ALL_SCOPES = " ".join((GMAIL_SCOPE, *SCOPES))


def url() -> str:
    params = {"client_id": secret("GMAIL_CLIENT_ID", required=True), "redirect_uri": REDIRECT, "response_type": "code",
              "scope": ALL_SCOPES, "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true"}
    return AUTH_URL + "?" + urllib.parse.urlencode(params)


def finish(pasted: str) -> None:
    code = urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query).get("code", [pasted])[0]
    r = httpx.post(TOKEN_URL, data={"code": code, "client_id": secret("GMAIL_CLIENT_ID", required=True), "client_secret": secret("GMAIL_CLIENT_SECRET", required=True),
                                    "redirect_uri": REDIRECT, "grant_type": "authorization_code"}, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"token exchange failed: HTTP {r.status_code}")
    j = r.json()
    if not j.get("refresh_token"):
        raise SystemExit("No refresh_token came back. Remove the app at myaccount.google.com/permissions and run `url` again.")
    write_env("GMAIL_REFRESH_TOKEN", j["refresh_token"])
    print("GMAIL_REFRESH_TOKEN replaced in .env; scopes:", j.get("scope", "?").replace("https://www.googleapis.com/auth/", ""))


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "url":
        print(url())
    elif len(sys.argv) >= 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        print(__doc__)
