"""One-time OAuth setup for the Gmail API sender. Run by the OWNER:

    uv run python -m core.notify.gmail_oauth

Prerequisites in .env: GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET (Desktop-app OAuth client).
The script prints a URL; open it on any device, sign in as the sending Gmail account, allow
"Send email on your behalf". The browser is redirected to http://localhost:8765/?code=... which
will not load (the server is remote): copy that whole URL from the address bar and paste it here.
The refresh token is written straight into .env; nothing is printed.
"""
from __future__ import annotations

import re
import urllib.parse

import httpx

from core.config import ENV_FILE, secret
from core.notify.gmail_api import AUTH_URL, SCOPE, TOKEN_URL

REDIRECT = "http://localhost:8765/"


def write_env(key: str, value: str) -> None:
    text = ENV_FILE.read_text()
    line = f"{key}={value}"
    if re.search(rf"^{key}=.*$", text, flags=re.M):
        text = re.sub(rf"^{key}=.*$", line, text, flags=re.M)
    else:
        text = text.rstrip("\n") + "\n" + line + "\n"
    ENV_FILE.write_text(text)
    ENV_FILE.chmod(0o600)


def main() -> None:
    cid, csec = secret("GMAIL_CLIENT_ID"), secret("GMAIL_CLIENT_SECRET")
    if not (cid and csec):
        raise SystemExit("Put GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET in .env first (see core/doors/README.md → Email).")
    params = {"client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPE,
              "access_type": "offline", "prompt": "consent"}
    print("\n1. Open this URL, sign in as the SENDING Gmail account, click Allow:\n")
    print(AUTH_URL + "?" + urllib.parse.urlencode(params))
    print("\n2. The browser lands on a localhost page that fails to load. Copy the full URL from the address bar.\n")
    pasted = input("Paste it here: ").strip()
    code = urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query).get("code", [pasted])[0]
    r = httpx.post(TOKEN_URL, data={"code": code, "client_id": cid, "client_secret": csec,
                                    "redirect_uri": REDIRECT, "grant_type": "authorization_code"}, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"token exchange failed: HTTP {r.status_code} {r.text[:300]}")
    tok = r.json().get("refresh_token")
    if not tok:
        raise SystemExit("No refresh_token in the response. Remove the app at myaccount.google.com/permissions and retry.")
    write_env("GMAIL_REFRESH_TOKEN", tok)
    print("\nDone: GMAIL_REFRESH_TOKEN written to .env (chmod 600). Test with:  uv run python -m core.notify.email test")


if __name__ == "__main__":
    main()
