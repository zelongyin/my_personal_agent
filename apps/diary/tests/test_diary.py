"""Diary furniture: facts for a day, dry entry written, rendered into the Wiki's Diary tab."""
from __future__ import annotations

from apps.briefing.tests.test_briefing import seed
from apps.diary import collect
from apps.diary import run as drun
from apps.wiki import content
from core import db


def test_collect_reads_the_day(tmp_path):
    conn = db.connect(tmp_path / "d.sqlite")
    db.init(conn)
    seed(conn)
    import datetime as dt
    from zoneinfo import ZoneInfo

    from core.config import settings
    day = dt.datetime.now(ZoneInfo(settings().tz)).date().isoformat()  # seed rows are stamped now; days are local
    data, footer, trace = collect.collect(conn, day)
    assert "digest ran 1x" in data and "Ada" not in data  # votes listed by title, mail only as counts
    assert "Email: 1 messages triaged, 1 marked priority 7 or more" in data
    assert footer.startswith("Runs: digest 1×") and trace["runs"] == 1


def test_dry_run_writes_entry_and_wiki_tab(tmp_path):
    dbp, site, out = tmp_path / "d.sqlite", tmp_path / "site", tmp_path / "wiki" / "diary"
    conn = db.connect(dbp)
    db.init(conn)
    seed(conn)
    conn.close()
    assert drun.main(["--dry", "--day", "2026-01-05", "--db", str(dbp), "--out", str(out)]) == 0  # a Monday, weekly cadence: nothing
    assert not (out / "2026-01-05.md").exists()
    assert drun.main(["--dry", "--daily", "--day", "2026-01-05", "--db", str(dbp), "--out", str(out)]) == 0
    md = (out / "2026-01-05.md").read_text()
    assert md.startswith("# Monday, January 5\n\nMock diary entry") and "Spent $" in md
    assert drun.main(["--dry", "--daily", "--day", "2026-01-05", "--db", str(dbp), "--out", str(out)]) == 0  # exists → skip
    c = db.connect(dbp)
    assert c.execute("SELECT COUNT(*) FROM runs WHERE app = 'diary'").fetchone()[0] == 1
    assert [t["key"] for t in content.tabs(tmp_path / "wiki", tmp_path / "no-team")] == ["diary", "history"]  # no Team tab without agent/team/; History is always there
    from apps.wiki.build import build as wiki_build

    wiki_build(c, site_root=site, wiki_dir=tmp_path / "wiki", log=lambda *_: None)
    assert "Mock diary entry" in (site / "private" / "dev" / "diary" / "2026-01-05.html").read_text()
    assert "Monday, January 5" in (site / "private" / "dev" / "diary" / "index.html").read_text()


def test_handoffs_for_the_day_feed_the_writer(tmp_path):
    team = tmp_path / "team"
    (team / "backend").mkdir(parents=True)
    (team / "backend" / "log.md").write_text(
        "# log\n\n## 2026-01-04 · back end\n**Did:** old thing.\n**Why:** reasons.\n\n"
        "## 2026-01-05 · back end\n**Did:** added the diary (`c69e9ff`).\n**Why:** the owner wanted a readable day.\n**Open:** nothing.\n")
    hs = collect.handoffs("2026-01-05", team)
    assert hs == [("backend", "added the diary (`c69e9ff`). Why: the owner wanted a readable day.")]
    assert collect.handoffs("2026-01-06", team) == []
    conn = db.connect(tmp_path / "d.sqlite")
    db.init(conn)
    data, _, trace = collect.collect(conn, "2026-01-05", team)
    assert "agents reported" in data and "backend: added the diary" in data and trace["handoffs"] == 1


def test_sunday_entry_looks_back_over_the_week(tmp_path):
    team = tmp_path / "team"
    (team / "backend").mkdir(parents=True)
    (team / "backend" / "log.md").write_text("# log\n\n## 2026-01-07 · back end\n**Did:** midweek thing.\n**Why:** reasons.\n")
    dbp = tmp_path / "d.sqlite"
    conn = db.connect(dbp)
    db.init(conn)
    conn.execute("INSERT INTO runs(app, status, started_at, cost_usd) VALUES ('digest','ok','2026-01-06T15:00:00Z', 0.5), ('digest','failed','2026-01-10T15:00:00Z', 0)")
    conn.execute("INSERT INTO briefings(day, headline, text) VALUES ('2026-01-07', 'Midweek headline', 'x')")
    conn.commit()
    assert collect.week_days("2026-01-11") == [f"2026-01-{d:02d}" for d in range(5, 12)]  # Monday to Sunday
    data, footer, trace = collect.collect(conn, "2026-01-11", team, weekly=True)
    assert "## The week" in data and "The week January 5 to January 11" in data
    assert "digest 2x (1 failed), $0.50" in data and "Spent $0.50 in total" in data
    assert "Briefing headlines: 01-07 Midweek headline" in data and "01-07 backend: midweek thing" in data
    assert footer.endswith("Week: 2 runs, $0.50, 0 commits.") and trace["weekly"] and trace["week"]["runs"] == 2
    daily, _, t2 = collect.collect(conn, "2026-01-11", team)
    assert "## The week" not in daily and not t2["weekly"]
    from apps.diary import write

    assert "Sunday" in write.system_prompt(260, weekly=True)[0] and "260 words" in write.system_prompt(260, weekly=True)[0]
    assert "Sunday" not in write.system_prompt(150)[0] and "{{" not in write.system_prompt(150)[0]
    conn.close()
    out = tmp_path / "wiki" / "diary"
    assert drun.main(["--dry", "--day", "2026-01-11", "--db", str(dbp), "--out", str(out)]) == 0  # a Sunday → weekly by default
    md = (out / "2026-01-11.md").read_text()
    assert md.startswith("# Sunday, January 11") and "Week: 2 runs" in md
    assert drun.main(["--dry", "--daily", "--force", "--day", "2026-01-11", "--db", str(dbp), "--out", str(out)]) == 0
    assert "Week:" not in (out / "2026-01-11.md").read_text()
