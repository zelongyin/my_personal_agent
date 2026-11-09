"""Dev server: private static site on 127.0.0.1:8080. (API on 8081 arrives with core/web/api.py.)"""
from __future__ import annotations

import functools
import http.server
from pathlib import Path

from core.config import settings


def main() -> None:
    s = settings()
    root = Path(s.paths.site_private)
    root.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    port = int(s.web.private_port)
    print(f"private site: http://127.0.0.1:{port}/  ({root})")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


if __name__ == "__main__":
    main()
