"""Read/write config/feeds.yaml (the RSS list) and read config/feeds_suggested.yaml. Used by the API."""
from __future__ import annotations

from pathlib import Path

import yaml

from core.config import ROOT

FEEDS = ROOT / "config" / "feeds.yaml"
SUGGESTED = ROOT / "config" / "feeds_suggested.yaml"
HEADER = ("# RSS/Atom feeds for apps/digest. Managed from the Feeds tab (Sources section) or by hand.\n"
          "# Fields: name, url, enabled (default true). Feeds must be fetchable by a plain client (no browser spoofing).\n")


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


def add_feed(name: str, url: str, path: Path | None = None) -> list[dict]:
    feeds = load_feeds(path)
    for f in feeds:
        if f["url"].rstrip("/") == url.rstrip("/"):
            f.pop("enabled", None)  # re-adding an existing feed re-enables it
            save_feeds(feeds, path)
            return feeds
    feeds.append({"name": name, "url": url})
    save_feeds(feeds, path)
    return feeds


def set_enabled(url: str, enabled: bool, path: Path | None = None) -> list[dict]:
    feeds = load_feeds(path)
    for f in feeds:
        if f["url"].rstrip("/") == url.rstrip("/"):
            if enabled:
                f.pop("enabled", None)
            else:
                f["enabled"] = False
    save_feeds(feeds, path)
    return feeds


def remove_feed(url: str, path: Path | None = None) -> list[dict]:
    feeds = [f for f in load_feeds(path) if f["url"].rstrip("/") != url.rstrip("/")]
    save_feeds(feeds, path)
    return feeds
