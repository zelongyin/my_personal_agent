"""`make doctor`: what this house has, what it is missing, and which tier it is running at. Read-only.

    python -m core.doctor            # full report; exit 1 if something required is broken
    python -m core.doctor --no-net   # skip the Anthropic key check

Levels: OK = fine, -- = optional piece not set up (the furniture that needs it stays off), !! = required and broken.
"""
from __future__ import annotations

import datetime as dt
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from core.config import ENV_FILE, ROOT, env, settings

APPS = ("digest", "mailbox", "markets", "briefing", "diary")
UNITS = ("pa-static.service", "pa-api.service", "digest.timer", "mailbox.timer", "markets.timer", "briefing.timer", "diary.timer", "construction.timer", "worker.service")
# Which secrets each piece of furniture needs. Only the first group is required for the house to run at all.
NEEDS = [
    ("core (digest, briefing, web)", ["ANTHROPIC_API_KEY"], True),
    ("mailbox", ["GMAIL_ADDRESS", "GMAIL_APP_PASSWORD"], False),
    ("markets", ["TWELVEDATA_API_KEY|ALPHAVANTAGE_API_KEY"], False),
    ("digest email (notify.email)", ["GMAIL_ADDRESS", "GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN"], False),
    ("push notifications", ["VAPID_PRIVATE_KEY"], False),
    ("doors: slack", ["SLACK_BOT_TOKEN", "SLACK_APP_TOKEN"], False),
    ("doors: telegram", ["TELEGRAM_BOT_TOKEN"], False),
]
bad = 0


def say(level: str, what: str, detail: str = "") -> None:
    global bad
    if level == "!!":
        bad += 1
    print(f"{level} {what:<34} {detail}")


def head(title: str) -> None:
    print(f"\n{title}")


def have(spec: str, e: dict) -> bool:
    return any(e.get(k) for k in spec.split("|"))


def check_config() -> None:
    head("Config")
    s = settings()
    try:
        ZoneInfo(s.tz)
        import yaml as _yaml

        from core.config import SETTINGS_FILE
        raw = str((_yaml.safe_load(SETTINGS_FILE.read_text()) or {}).get("tz") or "auto")
        say("OK", "timezone", s.tz + (" (auto: this server's own zone)" if raw.lower() == "auto" else " (set in config/settings.yaml)"))
    except Exception:  # noqa: BLE001
        say("!!", "timezone", f"{s.tz!r} is not a valid zone")
    say("OK" if s.owner.agent_name else "!!", "owner.agent_name", s.owner.agent_name or "set it in config/settings.yaml")
    say("OK" if s.owner_login else "--", "owner_login", s.owner_login or "empty: the private API refuses everyone (fine for tier 0 on localhost)")
    prof = ROOT / "profile.md"
    if not prof.exists():
        say("!!", "profile.md", "missing: cp profile.example.md profile.md and write yours (or run /setup)")
    elif "REPLACE ME" in prof.read_text(encoding="utf-8"):
        say("!!", "profile.md", "still has REPLACE ME placeholders")
    else:
        say("OK", "profile.md", f"{len(prof.read_text(encoding='utf-8').split())} words")
    feeds = (yaml.safe_load((ROOT / "config" / "feeds.yaml").read_text()) or {}).get("rss") or []
    say("OK" if feeds else "--", "feeds", f"{sum(1 for f in feeds if f.get('enabled', True))} RSS feeds on (config/feeds.yaml)")
    mk = ROOT / "config" / "markets.yaml"
    wl = ((yaml.safe_load(mk.read_text()) or {}).get("watchlist") or []) if mk.exists() else []
    say("OK" if wl else "--", "markets watchlist", f"{len(wl)} symbols" if wl else "empty (config/markets.yaml)")


def check_secrets() -> None:
    head("Secrets (.env)")
    if not ENV_FILE.exists():
        say("!!", ".env", "missing: cp config/.env.example .env && chmod 600 .env")
    elif ENV_FILE.stat().st_mode & 0o077:
        say("!!", ".env permissions", f"{oct(ENV_FILE.stat().st_mode & 0o777)}: run chmod 600 .env")
    else:
        say("OK", ".env", "present, mode 600")
    e = env()
    for name, keys, required in NEEDS:
        missing = [k for k in keys if not have(k, e)]
        if not missing:
            say("OK", name, "keys set")
        else:
            say("!!" if required else "--", name, "needs " + ", ".join(missing))


def check_anthropic(net: bool) -> None:
    head("Anthropic")
    key = env().get("ANTHROPIC_API_KEY")
    if not key:
        say("!!", "API key", "ANTHROPIC_API_KEY is empty; nothing can be scored or written")
        return
    if not net:
        say("OK", "API key", "set (not tested: --no-net)")
        return
    try:
        import anthropic

        anthropic.Anthropic(api_key=key, max_retries=0, timeout=20).models.list(limit=1)
        say("OK", "API key", f"accepted; reader {settings().llm.reader_model}")
    except Exception as ex:  # noqa: BLE001
        say("!!", "API key", f"rejected: {type(ex).__name__}")


def check_data() -> None:
    head("Data")
    dbp = Path(settings().paths.db)
    if not dbp.exists():
        say("--", "database", f"{dbp} not created yet: make setup")
        return
    conn = sqlite3.connect(dbp)
    conn.row_factory = sqlite3.Row
    n_items = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    say("OK", "database", f"{dbp.name}, {n_items} items, {dbp.stat().st_size // 1024} KB")
    for app in APPS:
        r = conn.execute("SELECT started_at, status, cost_usd, error FROM runs WHERE app = ? ORDER BY id DESC LIMIT 1", (app,)).fetchone()
        if r is None:
            say("--", f"last {app} run", "never")
        else:
            lvl = "OK" if r["status"] == "ok" else "!!" if r["status"] == "failed" else "--"
            err = (r["error"] or "").split(":")[0][:40]  # the kind of error only; provider messages can echo keys
            say(lvl, f"last {app} run", f"{r['started_at'][:16]}Z {r['status']} ${r['cost_usd'] or 0:.3f} {err}")
    spent = conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM runs WHERE started_at >= date('now', '-1 day')").fetchone()[0]
    cap = settings().budgets.daily_cost_cap_usd
    say("OK" if spent < cap else "!!", "spend, last 24h", f"${spent:.3f} of ${cap:.2f} cap")
    index = Path(settings().paths.site_private) / "index.html"
    if index.exists():
        age = dt.datetime.now() - dt.datetime.fromtimestamp(index.stat().st_mtime)
        say("OK", "site", f"built {int(age.total_seconds() // 3600)}h ago ({index.parent})")
    else:
        say("--", "site", "not built: make run (or make run DRY=1)")


def check_team() -> None:
    """Each role's last handoff in agent/team/<role>/log.md (CLAUDE.md: a task ends with a handoff)."""
    head("Team memory")
    team = ROOT / "agent" / "team"
    roles = sorted(p for p in team.iterdir() if p.is_dir() and p.name != "shared") if team.exists() else []
    if not roles:
        say("--", "agent/team", "no roles yet (see agent/team/README.md)")
        return
    for role in roles:
        log_file = role / "log.md"
        dates = re.findall(r"^## (\d{4}-\d{2}-\d{2})", log_file.read_text(encoding="utf-8"), re.M) if log_file.exists() else []
        say("OK" if dates else "--", role.name, f"last handoff {max(dates)}" if dates else "no handoff yet")


def run(cmd: list[str]) -> str | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None


def check_services() -> None:
    head("Services")
    if not shutil.which("systemctl"):
        say("--", "systemd", "not on this host: tier 0, run things by hand with make")
    else:
        for u in UNITS:
            state = run(["systemctl", "is-active", u]) or "?"
            say("OK" if state == "active" else "--", u, state if state != "inactive" else "not running: make install-units")
    if not shutil.which("tailscale"):
        say("--", "tailscale", "not installed: the app is reachable on 127.0.0.1:8080 only")
        return
    st = run(["tailscale", "status", "--self", "--peers=false"]) or ""
    say("OK" if st else "--", "tailscale", st.split("\n")[0] if st else "not running")
    serve = run(["tailscale", "serve", "status"]) or ""
    if "8080" in serve and "8081" in serve:
        say("OK", "tailscale serve", "static + api mapped (ops/tailscale-serve.md)")
    else:
        say("--", "tailscale serve", "not mapped: see ops/tailscale-serve.md")
    login = settings().owner_login.lower()
    if login and st and login.split("@")[0] + "@" not in st.lower():  # `tailscale status` prints the login truncated at the @
        say("--", "owner_login", "does not match the tailscale login on this node (ok if the owner logs in from elsewhere)")


def check_backup() -> None:
    """main against the GitHub backup: the post-commit hook pushes in the background, so a failure would go unnoticed."""
    head("Backup")
    git = ["git", "-C", str(ROOT)]
    if not run([*git, "remote", "get-url", "origin"]):
        say("--", "GitHub backup", "no origin remote: main is backed up nowhere")
        return
    local, pushed = run([*git, "rev-parse", "main"]) or "", run([*git, "rev-parse", "--verify", "-q", "origin/main"]) or ""
    log_file = ROOT / "data" / "git-push.log"
    lines = log_file.read_text(encoding="utf-8").strip().splitlines() if log_file.exists() else []
    if local and local == pushed:
        say("OK", "GitHub backup", f"current: main {local[:7]} is on GitHub")
    else:
        ahead = run([*git, "rev-list", "--count", "origin/main..main"]) if pushed else "?"
        say("--", "GitHub backup", f"{ahead} commit(s) on main not on GitHub yet"
            + (f"; last push failure: {lines[-1][:160]}" if lines else "; a push runs after each commit"))
    loose = run([*git, "status", "--porcelain", "--", "wiki/diary"]) or ""
    if loose:
        say("--", "diary pages", f"{len(loose.splitlines())} not in git yet (the diary saves them at its next run)")


def main(argv: list[str]) -> int:
    print(f"{settings().owner.agent_name} · doctor · {ROOT}")
    check_config()
    check_secrets()
    check_anthropic(net="--no-net" not in argv)
    check_data()
    check_services()
    check_backup()
    check_team()
    print(f"\n{'all required pieces fine' if not bad else str(bad) + ' required problem(s) marked !!'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
