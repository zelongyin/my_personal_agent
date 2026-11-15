"""Read/write config/feeds.yaml (the RSS list) and read config/feeds_suggested.yaml. Used by the API."""
from __future__ import annotations

from pathlib import Path

import yaml

from core.config import ROOT

FEEDS = ROOT / "config" / "feeds.yaml"
SUGGESTED = ROOT / "config" / "feeds_suggested.yaml"
HEADER = ("# RSS/Atom feeds for apps/digest. Managed from the News tab (Sources section) or by hand.\n"
          "# Fields: name, url, kind, enabled (default true). kind is the tab its items go to: research (Research), news (News)\n"
          "# or markets (under the prices on Markets); news if missing. How other sources are sorted: apps/digest/module.md.\n"
          "# Feeds must be fetchable by a plain client (no browser spoofing).\n")
KINDS = ("research", "news", "markets")  # which tab the feed's items land on


def load_feeds(path: Path | None = None) -> list[dict]:
    path = path or FEEDS
    return (yaml.safe_load(path.read_text()) or {}).get("rss", []) if path.exists() else []


def save_feeds(feeds: list[dict], path: Path | None = None) -> None:
    path = path or FEEDS
    tmp = path.with_suffix(".tmp")
    tmp.write_text(HEADER + yaml.safe_dump({"rss": feeds}, sort_keys=False, allow_unicode=True, width=120))
    tmp.replace(path)


def load_suggested(path: Path | None = None) -> list[dict]:
    path = path or SUGGESTED
    return (yaml.safe_load(path.read_text()) or {}).get("suggested", []) if path.exists() else []


def add_feed(name: str, url: str, kind: str = "news", path: Path | None = None) -> list[dict]:
    kind = kind if kind in KINDS else "news"
    feeds = load_feeds(path)
    for f in feeds:
        if f["url"].rstrip("/") == url.rstrip("/"):
            f.pop("enabled", None)  # re-adding an existing feed re-enables it
            f["kind"] = kind
            save_feeds(feeds, path)
            return feeds
    feeds.append({"name": name, "url": url, "kind": kind})
    save_feeds(feeds, path)
    return feeds


def set_enabled(url: str, enabled: bool | None = None, kind: str | None = None, path: Path | None = None) -> list[dict]:
    """Update a feed's enabled flag and/or kind."""
    feeds = load_feeds(path)
    for f in feeds:
        if f["url"].rstrip("/") == url.rstrip("/"):
            if enabled is True:
                f.pop("enabled", None)
            elif enabled is False:
                f["enabled"] = False
            if kind in KINDS:
                f["kind"] = kind
    save_feeds(feeds, path)
    return feeds


def remove_feed(url: str, path: Path | None = None) -> list[dict]:
    feeds = [f for f in load_feeds(path) if f["url"].rstrip("/") != url.rstrip("/")]
    save_feeds(feeds, path)
    return feeds


def feed_kinds(path: Path | None = None) -> dict[str, str]:
    """feed name -> kind, for items fetched before `kind` was recorded on them."""
    return {f["name"]: f.get("kind", "news") for f in load_feeds(path)}
