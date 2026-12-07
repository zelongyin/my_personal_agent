"""The Cloudflare tunnel for the public entrance (systemd: pa-tunnel.service; wiki/notes/public-portal.md).

`python -m core.web.tunnel` starts `cloudflared tunnel run` with a bare environment that holds only TUNNEL_TOKEN, read
from .env, so cloudflared never sees the house's other secrets. The token is never printed. The owner installs
cloudflared and puts the token in .env; nothing here runs until they enable the unit."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from core.config import ENV_FILE, _parse_env_file

PLACES = ("/usr/bin/cloudflared", "/usr/local/bin/cloudflared")


class NotReady(Exception):
    """The owner has not put the tunnel's token in .env, or cloudflared is not installed: the tunnel stays down."""


def command(env_file: Path = ENV_FILE) -> tuple[str, list[str], dict[str, str]]:
    """(program, argv, environment) for cloudflared, or NotReady with the reason."""
    token = _parse_env_file(env_file).get("TUNNEL_TOKEN", "")
    if not token:
        raise NotReady("no TUNNEL_TOKEN in .env: the tunnel stays down")
    exe = shutil.which("cloudflared") or next((p for p in PLACES if Path(p).exists()), "")
    if not exe:
        raise NotReady("cloudflared is not installed: see the Board item public-portal")
    env = {"TUNNEL_TOKEN": token, "PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp")}
    return exe, [exe, "--no-autoupdate", "tunnel", "run"], env


def main() -> None:
    try:
        exe, argv, env = command()
    except NotReady as e:  # a clean exit, so systemd does not keep retrying before the owner is ready
        print(e, file=sys.stderr)
        raise SystemExit(0) from None
    sys.stdout.flush()
    os.execve(exe, argv, env)


if __name__ == "__main__":
    main()
