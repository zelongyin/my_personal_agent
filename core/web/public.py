"""The public entrance (wiki/notes/public-portal.md): the private site and the API on 127.0.0.1:8090, reached only through
the owner's Cloudflare tunnel behind Cloudflare Access.

Every request, pages included, must carry Cloudflare's signed pass for the owner (core/auth.check_pass); without it the
answer is 403, and 503 while the entrance is not set up or Cloudflare's keys cannot be had. Then:

- pages, and the API's read routes listed in READS (each reviewed to read only; tests/test_public.py fails on a GET
  route not listed here, so a new one is refused here until it is reviewed);
- of the writes, only WRITES: chatting with the owl, Board replies and owner tickets, and only from the portal's own
  origin. What they write is stamped `via: public` (core/auth.entrance), and a Board reply or ticket is kept on the Board,
  never sent to a live session or the build queue from here: a message, never a yes.

Everything else is refused, with where to go instead. Tailscale-User-Login is dropped from every request: it means
nothing on this path. The tailnet's own entrance (pa-static, pa-api) is untouched."""
from __future__ import annotations

import json
import re
from pathlib import Path

from core import auth

REFUSED = "Not from the public entrance. Use the house on your tailnet, or Claude Code, for this."

# The API's GET routes, each read to check it only reads (2026-12-07). A new GET route is refused here until added.
READS = (
    "/api/active", "/api/active/call/{}", "/api/active/compare", "/api/active/feed", "/api/active/history", "/api/active/kokoro",
    "/api/active/log", "/api/active/memory", "/api/active/posts/{}", "/api/active/reminders", "/api/active/voices",
    "/api/board", "/api/brief/chat", "/api/brief/chat/history", "/api/calendar/feedback", "/api/calendar/rules",
    "/api/cdb/projects",  # reviewed 2026-12-07: reads cdb's config and last snapshot only
    "/api/cdb/entries",   # reviewed 2026-12-11: reads our own ledger of saved entries, nothing of cdb's
    "/api/cdb/form",      # reviewed 2026-12-11: reads cdb's types, tool names, templates and recent steps
    "/api/cdb/pins",      # reviewed 2026-12-12: reads the chips the owner pinned, ids only
    "/api/cdb/sticker",   # reviewed 2026-12-12: reads what one QR sticker is on, by code
    "/api/beamwrite/writes", "/api/beamwrite/writes/{}",  # reviewed 2026-12-12: read the beam-write log only
    "/api/gdocs/sheet",   # reviewed 2026-12-12: reads whether a sheet read runs, and the sheets' titles and tab names
    "/api/calendar/writable", "/api/construction", "/api/construction/rounds/{}/diff", "/api/conversation", "/api/costs",
    "/api/entrance", "/api/feedback", "/api/feedback/all", "/api/feedback/search", "/api/gdocs/{}/refresh", "/api/health",
    "/api/history", "/api/jobs", "/api/mail/rules", "/api/mail/state", "/api/markets/watchlist", "/api/me", "/api/pieces",
    "/api/profile", "/api/push/devices", "/api/push/key", "/api/push/log", "/api/schedules", "/api/signals",
    "/api/sources", "/api/suggestions", "/api/taste/proposal", "/api/timeline", "/api/todo", "/api/wiki/recipes/{}",
)
# The writes the public entrance carries: the owl's chat, a post and a comment for the owl, a Board reply, a ticket,
# and the second pass on a spoken message (it writes only its cost).
WRITES = (
    ("POST", "/api/active/say"), ("POST", "/api/active/posts"), ("POST", "/api/active/posts/{}/comment"),
    ("POST", "/api/board/{}"), ("POST", "/api/tickets"), ("POST", "/api/active/voice/clean"), ("POST", "/api/active/speak"),
)


def _pattern(template: str) -> re.Pattern:
    return re.compile("^" + re.escape(template).replace(r"\{\}", r"[A-Za-z0-9_-]{1,120}") + "$")


_READS = [_pattern(t) for t in READS]
_WRITES = [(m, _pattern(t)) for m, t in WRITES]


def allowed(method: str, path: str) -> bool:
    """Whether the public entrance carries this API call at all (the pass and the origin are checked apart)."""
    if method in ("GET", "HEAD"):
        return any(p.match(path) for p in _READS)
    return any(m == method and p.match(path) for m, p in _WRITES)


SECURITY = [(b"x-pa-entrance", b"public"), (b"x-frame-options", b"DENY"), (b"x-content-type-options", b"nosniff"),
            (b"referrer-policy", b"same-origin")]


class PublicEntrance:
    """The ASGI app of the public entrance: the pass check, the allowlist and the origin check, then the house's own API
    (core.web.api) or the private site's files."""

    def __init__(self, api_app=None, site_dir: str | Path | None = None, keys: auth.AccessKeys | None = None):
        if api_app is None:
            from core.web.api import app as api_app
        if site_dir is None:
            from core.config import settings
            site_dir = settings().paths.site_private
        from starlette.staticfiles import StaticFiles

        self.api, self.keys = api_app, keys or auth.KEYS
        self.static = StaticFiles(directory=str(site_dir), html=True, check_dir=False)

    async def _say(self, send, status: int, detail: str) -> None:
        body = json.dumps({"detail": detail, "entrance": "public"}).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                                (b"cache-control", b"no-store"), *SECURITY]})
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":  # nothing to start: the owl's loop runs in pa-api only
            while True:
                msg = await receive()
                if msg["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif msg["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        if scope["type"] != "http":  # no websockets here
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            return
        # a tailnet name means nothing on this path: dropped before anything can read it
        headers = [(k, v) for k, v in scope.get("headers") or [] if k.lower() != b"tailscale-user-login"]
        scope = {**scope, "headers": headers}
        h = {k.lower(): v for k, v in headers}
        try:
            cfg = auth.access_config()
            who = auth.check_pass((h.get(b"cf-access-jwt-assertion") or b"").decode("latin-1"), cfg, self.keys)
        except auth.PassUnavailable as e:
            return await self._say(send, 503, str(e))
        except auth.PassRefused as e:
            return await self._say(send, 403, str(e))
        method, path = scope["method"].upper(), scope["path"]
        scope[auth.ENTRANCE], scope[auth.PASS_OWNER] = "public", who
        if method not in ("GET", "HEAD"):
            origin = (h.get(b"origin") or b"").decode("latin-1").rstrip("/")
            if origin != cfg["origin"]:
                return await self._say(send, 403, "a write must come from the portal's own page")

        api = path == "/api" or path.startswith("/api/")

        async def stamped(msg):
            if msg["type"] == "http.response.start":
                keep = [(k, v) for k, v in msg.get("headers") or [] if k.lower() not in (b"cache-control", *(s[0] for s in SECURITY))]
                msg = {**msg, "headers": keep + [(b"cache-control", b"private, no-store" if api else b"private, no-cache"), *SECURITY]}
            await send(msg)

        if api:
            if not allowed(method, path):
                return await self._say(send, 403, REFUSED)
            return await self.api(scope, receive, stamped)
        if method not in ("GET", "HEAD"):
            return await self._say(send, 403, REFUSED)
        return await self.static(scope, receive, stamped)


def app_factory() -> PublicEntrance:
    return PublicEntrance()
