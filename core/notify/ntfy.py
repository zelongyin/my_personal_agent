"""Optional ntfy push (settings.notify.ntfy, off by default per ADDENDUM 01)."""
from __future__ import annotations

import httpx

from core.config import settings


def push(title: str, body: str, url: str | None = None) -> bool:
    s = settings()
    if not s.notify.ntfy or not s.notify.ntfy_topic:
        return False
    headers = {"Title": title}
    if url:
        headers["Click"] = url
    httpx.post(f"https://ntfy.sh/{s.notify.ntfy_topic}", content=body.encode(), headers=headers, timeout=20)
    return True
