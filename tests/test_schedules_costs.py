"""core/schedules.py (pause list, time changes into app.yaml and timer files) and core/costs.py (spend by day and app)."""
import datetime as dt
import shutil

import pytest

from core import costs, db, schedules


@pytest.fixture
def house(tmp_path, monkeypatch):
    """A copy of the app.yaml and timer files to edit."""
    base = tmp_path / "house"
    for rel in ("apps/digest/app.yaml", "apps/calendar/app.yaml", "ops/systemd/digest.timer", "ops/systemd/calendar.timer"):
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(schedules.ROOT / rel, base / rel)
    monkeypatch.setattr(schedules, "BASE", base)
    monkeypatch.setattr(schedules, "FILE", tmp_path / "schedules.yaml")
    return base


def test_pause_and_resume(house):
    assert schedules.enabled("digest") and schedules.paused() == set()
    assert schedules.set_enabled("digest", False) == ["digest"]
    assert not schedules.enabled("digest") and schedules.enabled("mailbox")
    assert schedules.set_enabled("markets-intraday", False) == ["digest", "markets-intraday"]
    assert schedules.set_enabled("digest", True) == ["markets-intraday"]
    assert schedules.set_enabled("markets-intraday", True) == [] and (house.parent / "schedules.yaml").read_text().endswith("paused: []\n")
    with pytest.raises(KeyError):
        schedules.set_enabled("nope", False)


def test_change_a_time_writes_yaml_and_timer(house, monkeypatch):
    out = schedules.set_schedule("digest", "06:45")
    assert out["schedule"] == "daily at 06:45" and out["apply"] == "cd ~/pa && make install-units"
    assert 'schedule: "06:45"' in (house / "apps/digest/app.yaml").read_text()
    timer = (house / "ops/systemd/digest.timer").read_text()
    assert "OnCalendar=*-*-* 06:45:00 America/Los_Angeles" in timer and timer.count("OnCalendar=") == 1
    out = schedules.set_schedule("calendar", "*:10/30")
    assert out["schedule"] == "every 30 minutes" and "OnCalendar=*-*-* *:10/30:00 America/Los_Angeles" in (house / "ops/systemd/calendar.timer").read_text()
    # the evening push is in-house: no timer, "off" allowed
    out = schedules.set_schedule("calendar-evening", "off")
    assert out["value"] is None and "apply" not in out and "evening_push: null" in (house / "apps/calendar/app.yaml").read_text()
    out = schedules.set_schedule("calendar-evening", "20:30")
    assert 'evening_push: "20:30"' in (house / "apps/calendar/app.yaml").read_text()
    for bad in (("digest", "6am"), ("digest", "25:00"), ("calendar-evening", "noon"), ("digest-retry", "08:00")):
        with pytest.raises(ValueError):
            schedules.set_schedule(*bad)
    with pytest.raises(KeyError):
        schedules.set_schedule("nope", "06:00")


def test_listing_shape(house, tmp_path):
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    conn.execute("INSERT INTO runs(app, kind, status, started_at, cost_usd) VALUES ('digest', 'daily', 'partial', '2026-11-12T14:00:10Z', 0.011)")
    conn.commit()
    schedules.set_enabled("diary", False)
    rows = {r["id"]: r for r in schedules.listing(conn)}
    assert set(rows) == schedules.IDS
    assert rows["digest"]["schedule"].startswith("daily at") and rows["digest"]["editable"] and rows["digest"]["last_run"]["status"] == "partial"
    assert rows["digest-retry"]["schedule"] == "hourly, 07:15–13:15" and not rows["digest-retry"]["editable"]
    assert rows["diary"]["enabled"] is False and rows["calendar-evening"]["unit"] is None
    assert schedules.describe("*:05/15") == "every 15 minutes" and schedules.describe(None) == "off"
    assert schedules._when("Fri 2026-11-13 17:20:33 PST") == "Fri 17:20" and schedules._when("n/a") == ""


def test_costs_by_day_and_app(tmp_path):
    conn = db.connect(tmp_path / "t.sqlite")
    db.init(conn)
    conn.executemany("INSERT INTO runs(app, kind, status, started_at, cost_usd, tokens_in, tokens_out) VALUES (?,?,?,?,?,?,?)", [
        ("digest", "daily", "ok", "2026-11-13T14:00:10Z", 0.02, 1000, 100),   # Nov 13 06:00 PT
        ("mailbox", "daily", "ok", "2026-11-13T15:00:10Z", 0.001, 50, 5),
        ("mailbox", "daily", "ok", "2026-11-13T06:00:10Z", 0.002, 60, 6),     # Nov 12 22:00 PT
        ("markets", "daily", "ok", "2026-11-13T22:30:00Z", 0.0, 0, 0),
    ])
    conn.execute("INSERT INTO briefings(day, headline, text) VALUES ('2026-11-13', 'h', 't')")
    conn.execute("INSERT INTO briefing_chat(day, role, text, created_at, cost_usd, tokens_in, tokens_out) VALUES ('2026-11-13', 'agent', 'hi', '2026-11-13T18:00:00Z', 0.05, 2000, 200)")
    conn.commit()
    c = costs.summary(conn, days=7, today=dt.date(2026, 11, 13))
    assert c["apps"][:2] == ["chat", "digest"] and c["labels"]["chat"] == "Agent chat"
    assert c["days"][0]["day"] == "2026-11-13" and c["days"][0]["apps"]["chat"] == 0.05 and c["days"][0]["apps"]["mailbox"] == 0.001 and c["days"][0]["total"] == 0.071
    assert c["days"][1]["apps"]["mailbox"] == 0.002
    assert c["spent"] == {"today": 0.071, "week": 0.073, "month": 0.073, "days": 0.073}
    assert c["tokens"]["digest"] == {"in": 1000, "out": 100, "runs": 1} and c["caps"]["daily"] == 0.5
