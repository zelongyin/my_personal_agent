"""Dev/prod server: private static site on 127.0.0.1:8080 and the API on 127.0.0.1:8081.

    python -m core.web.serve          # both
    python -m core.web.serve static   # 8080 only (systemd: pa-static.service)
    python -m core.web.serve api      # 8081 only (systemd: pa-api.service)
    python -m core.web.serve public   # 127.0.0.1:8090, the public entrance (systemd: pa-public.service), core/web/public.py
Nothing here ever binds 0.0.0.0; exposure is via `tailscale serve` (ops/tailscale-serve.md), and for the public entrance
only through the owner's Cloudflare tunnel behind Cloudflare Access (wiki/notes/public-portal.md).
"""
from __future__ import annotations

import functools
import http.server
import sys
import threading
from pathlib import Path

from core.config import settings


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # keep journald readable
        if not str(args[1] if len(args) > 1 else "").startswith("2"):
            super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def serve_static(block: bool = True) -> None:
    s = settings()
    root = Path(s.paths.site_private)
    root.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(QuietHandler, directory=str(root))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(s.web.private_port)), handler)
    print(f"private site: http://127.0.0.1:{s.web.private_port}/  ({root})", flush=True)
    if block:
        srv.serve_forever()
    else:
        threading.Thread(target=srv.serve_forever, daemon=True).start()


def serve_api() -> None:
    import uvicorn

    from apps.active import loop

    s = settings()
    loop.start_background(log=lambda m: print(m, flush=True))  # the active agent's loop (idle while the mode is off)
    uvicorn.run("core.web.api:app", host="127.0.0.1", port=int(s.web.api_port), log_level="info")


def serve_public() -> None:
    """The public entrance: the pass check on every request, pages, reviewed reads and a few writes. It answers 503 while
    config/settings.yaml has no complete `public:` block. No loop starts here; the owl's runs in pa-api."""
    import uvicorn

    s = settings()
    uvicorn.run("core.web.public:app_factory", factory=True, host="127.0.0.1", port=int(s.public.port or 8090),
                log_level="info", proxy_headers=False, server_header=False)


def main(argv: list[str]) -> None:
    what = argv[1] if len(argv) > 1 else "both"
    if what == "static":
        serve_static()
    elif what == "api":
        serve_api()
    elif what == "public":
        serve_public()
    else:
        serve_static(block=False)
        serve_api()


if __name__ == "__main__":
    main(sys.argv)
