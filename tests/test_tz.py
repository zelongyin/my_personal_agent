"""The house's time zone: "auto" follows this machine's own zone; an IANA name is used as written."""
from __future__ import annotations

from core import config


def test_auto_follows_the_system_zone(monkeypatch):
    monkeypatch.setattr(config.os.path, "realpath", lambda p: "/usr/share/zoneinfo/Europe/Berlin")
    assert config.system_tz() == "Europe/Berlin"
    assert config.Settings(tz="auto").tz == "Europe/Berlin" and config.Settings(tz="").tz == "Europe/Berlin"
    assert config.Settings().tz == "Europe/Berlin"
    assert config.Settings(tz="Asia/Tokyo").tz == "Asia/Tokyo"


def test_without_a_zoneinfo_link_tz_then_utc(monkeypatch):
    monkeypatch.setattr(config.os.path, "realpath", lambda p: "/etc/localtime")
    monkeypatch.setenv("TZ", ":America/New_York")
    assert config.system_tz() == "America/New_York"
    monkeypatch.delenv("TZ")
    assert config.system_tz() == "UTC"
