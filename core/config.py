"""Load config/settings.yaml and .env. The only module that reads the environment.

Usage: python -m core.config check   # compare .env against config/.env.example
"""
from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_FILE = ROOT / "config" / "settings.yaml"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / "config" / ".env.example"


class _Section(BaseModel):
    model_config = ConfigDict(extra="allow")

    def __getattr__(self, name: str) -> Any:  # dotted access to extra keys
        extra = self.__pydantic_extra__ or {}
        if name in extra:
            v = extra[name]
            return _Section(**v) if isinstance(v, dict) else v
        raise AttributeError(name)


class Owner(_Section):
    name: str = "Owner"
    agent_name: str = "Personal agent"


class Construction(_Section):
    """The feedback inbox batched into build rounds (core/construction.py); the reminder goes to the phone."""

    reminder: str = "weekly"      # off | daily | weekly
    reminder_day: str = "sun"     # weekly only: mon tue wed thu fri sat sun
    reminder_time: str = "18:00"  # local time, HH:MM
    min_pending: int = 1          # stay quiet below this many waiting items
    builder_auth: str = "login"   # login (the Claude Code login, as Remote Control) | api_key (ANTHROPIC_API_KEY from .env)
    builder_model: str = ""       # "" = Claude Code's default
    builder_effort: str = ""      # "" = default; low | medium | high
    round_cap_usd: float = 10.0   # --max-budget-usd for one round (nominal under login auth; ~$0.25 per turn in this repo)


def system_tz() -> str:
    """This machine's own time zone, as `timedatectl set-timezone` leaves it (/etc/localtime points into the zoneinfo
    tree); then $TZ; then UTC. /etc/timezone is not read: on this server it still said Etc/UTC after the zone was set."""
    try:
        path = os.path.realpath("/etc/localtime")
        if "/zoneinfo/" in path:
            return path.split("/zoneinfo/", 1)[1]
    except OSError:
        pass
    return os.environ.get("TZ", "").lstrip(":") or "UTC"


class Public(_Section):
    """The public entrance (core/web/public.py, wiki/notes/public-portal.md): the owner's Cloudflare Access application.
    None of these is a secret. With any of the four empty the entrance stays shut and answers 503."""

    team: str = ""         # the Zero Trust team name: https://<team>.cloudflareaccess.com
    aud: str = ""          # the Access application's Application Audience (AUD) tag
    owner_email: str = ""  # the one Google address Access lets through
    origin: str = ""       # the portal's own origin, e.g. https://agent.example.com; a write must come from it
    port: int = 8090       # bound on 127.0.0.1 only; cloudflared carries the tunnel's requests to it


class Settings(_Section):
    tz: str = Field("auto", validate_default=True)  # "auto" = this machine's own zone (system_tz); or an IANA name such as Europe/Berlin
    owner_login: str = ""
    owner: Owner = Owner()
    construction: Construction = Construction()
    public: Public = Public()

    @field_validator("tz", mode="before")
    @classmethod
    def _tz(cls, v: Any) -> str:
        v = str(v or "").strip()
        return system_tz() if v.lower() in ("", "auto") else v


def _resolve_paths(data: dict[str, Any]) -> dict[str, Any]:
    paths = data.get("paths") or {}
    data["paths"] = {k: str((ROOT / v).resolve()) if not Path(v).is_absolute() else v for k, v in paths.items()}
    return data


@lru_cache(maxsize=1)
def settings(path: Path | None = None) -> Settings:
    data = yaml.safe_load((path or SETTINGS_FILE).read_text()) or {}
    return Settings(**_resolve_paths(data))


def _parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


@lru_cache(maxsize=1)
def env() -> dict[str, str]:
    """Secrets: .env values, overridden by the process environment (systemd EnvironmentFile)."""
    merged = _parse_env_file(ENV_FILE)
    for k in _parse_env_file(ENV_EXAMPLE):
        if os.environ.get(k):
            merged[k] = os.environ[k]
    return merged


def secret(name: str, required: bool = False) -> str:
    v = env().get(name, "")
    if required and not v:
        raise RuntimeError(f"{name} is not set in .env")
    return v


def scrub(text: str) -> str:
    """Replace every secret value from .env that appears in `text` with <secret>. Providers echo keys in error
    messages and URLs; anything stored in `runs.error`, shown on a page or handed to a model goes through here."""
    out = str(text or "")
    for v in env().values():
        if v and len(v) >= 8 and v in out:
            out = out.replace(v, "<secret>")
    return out


def check() -> int:
    expected = set(_parse_env_file(ENV_EXAMPLE))
    have = env()
    missing = sorted(k for k in expected if not have.get(k))
    unknown = sorted(k for k in have if k not in expected)
    if ENV_FILE.exists() and (ENV_FILE.stat().st_mode & 0o077):
        print(f"!! {ENV_FILE} should be chmod 600")
    print("empty :", ", ".join(missing) or "-")
    print("extra :", ", ".join(unknown) or "-")
    return 0


if __name__ == "__main__":
    sys.exit(check() if (len(sys.argv) > 1 and sys.argv[1] == "check") else 2)
