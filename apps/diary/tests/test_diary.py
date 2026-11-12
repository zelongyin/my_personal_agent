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
    assert drun.main(["--dry", "--day", "2026-01-05", "--db", str(dbp), "--out", str(out)]) == 0
    md = (out / "2026-01-05.md").read_text()
    assert md.startswith("# Monday, January 5\n\nMock diary entry") and "Spent $" in md
    assert drun.main(["--dry", "--day", "2026-01-05", "--db", str(dbp), "--out", str(out)]) == 0  # exists → skip
    c = db.connect(dbp)
    assert c.execute("SELECT COUNT(*) FROM runs WHERE app = 'diary'").fetchone()[0] == 1
    assert [t["key"] for t in content.tabs(tmp_path / "wiki", tmp_path / "no-team")] == ["diary", "history"]  # no Team tab without agent/team/; History is always there
    from apps.wiki.build import build as wiki_build

    wiki_build(c, site_root=site, wiki_dir=tmp_path / "wiki", log=lambda *_: None)
    assert "Mock diary entry" in (site / "private" / "wiki" / "diary" / "2026-01-05.html").read_text()
    assert "Monday, January 5" in (site / "private" / "wiki" / "diary" / "index.html").read_text()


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
