"""Dev, Notes: newest first by the day a note was written, with the owner's pinned notes on top (owner, 2026-11-18)."""
import os
import subprocess
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient

import core.auth
from apps.wiki import build as wbuild
from apps.wiki import content, routes
from core import db
from core.db import kv_set
from core.web import api

OWNER = {"Tailscale-User-Login": "owner@example.com"}


def test_pinned_first_then_newest():
    notes = [{"slug": "a", "title": "A", "written_at": "2026-11-10T10:00:00Z"}, {"slug": "b", "title": "B", "written_at": "2026-11-17T10:00:00Z"},
             {"slug": "c", "title": "C", "written_at": "2026-11-14T16:30:00Z"}, {"slug": "d", "title": "D", "written_at": "2026-11-14T09:00:00Z"}]
    assert [n["slug"] for n in content.ordered([dict(n) for n in notes], [])] == ["b", "c", "d", "a"]
    out = content.ordered([dict(n) for n in notes], ["a", "d", "gone"])  # newest pin first; a pin on a deleted note is ignored
    assert [n["slug"] for n in out] == ["a", "d", "b", "c"] and [n["pinned"] for n in out] == [True, True, False, False]


def test_a_note_is_dated_by_its_commits(tmp_path):
    d = tmp_path / "notes"
    d.mkdir()
    f = d / "x.md"

    def commit(text, day):
        f.write_text(text)
        env = {**os.environ, "GIT_AUTHOR_DATE": f"{day}T10:00:00+00:00", "GIT_COMMITTER_DATE": f"{day}T10:00:00+00:00"}
        subprocess.run(["git", "add", "x.md"], cwd=d, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                        "commit", "-qm", day], cwd=d, env=env, check=True, capture_output=True)

    subprocess.run(["git", "init", "-q"], cwd=d, check=True, capture_output=True)
    commit("# X\n\nFirst.\n", "2026-11-10")
    commit("# X\n\nFirst, then more.\n", "2026-11-15")
    assert content.note_dates(f) == ("2026-11-10T10:00:00Z", "2026-11-15T10:00:00Z")
    loose = tmp_path / "loose.md"  # not in git: its file's own time
    loose.write_text("# Loose\n")
    os.utime(loose, (1794830400, 1794830400))  # 2026-11-16T12:00:00Z
    assert content.note_dates(loose) == ("2026-11-16T12:00:00Z", "2026-11-16T12:00:00Z")


def test_the_notes_page_lists_pins_then_newest(tmp_path):
    wiki = tmp_path / "wiki"
    (wiki / "notes").mkdir(parents=True)
    for slug, day in (("old", 10), ("new", 17), ("mid", 14)):
        p = wiki / "notes" / f"{slug}.md"
        p.write_text(f"# Note {slug}\n\nAbout {slug}.\n")
        when = time.mktime((2026, 11, day, 12, 0, 0, 0, 0, -1))
        os.utime(p, (when, when))
    conn = db.connect(tmp_path / "w.sqlite")
    db.init(conn)
    kv_set(conn, content.PIN_KEY, '["old"]')
    wbuild.build(conn, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki, team_dir=tmp_path / "no-team")
    page = next((tmp_path / "site" / "private").rglob("notes/index.html")).read_text()
    assert page.index('data-slug="old"') < page.index('data-slug="new"') < page.index('data-slug="mid"')
    assert "Pinned · Written Nov 10" in page and "Written Nov 17" in page and 'aria-pressed="true"' in page


def test_pin_route(tmp_path, monkeypatch):
    (tmp_path / "notes").mkdir()
    for slug in ("x", "y"):
        (tmp_path / "notes" / f"{slug}.md").write_text(f"# {slug}\n")
    monkeypatch.setattr(content, "WIKI_DIR", tmp_path)
    built = []
    monkeypatch.setattr(routes, "REBUILD", lambda: built.append(1))
    path = tmp_path / "api.sqlite"
    c = db.connect(path)
    db.init(c)
    c.close()
    real = db.connect
    monkeypatch.setattr(db, "connect", lambda p=None: real(path))
    monkeypatch.setattr(core.auth, "settings", lambda: SimpleNamespace(owner_login="owner@example.com"))
    client = TestClient(api.app)
    assert client.post("/api/wiki/notes/x/pin", json={"pinned": True}).status_code == 403
    assert client.post("/api/wiki/notes/x/pin", json={"pinned": True}, headers=OWNER).json() == {"pinned": ["x"]}
    assert client.post("/api/wiki/notes/y/pin", json={}, headers=OWNER).json() == {"pinned": ["y", "x"]}
    assert client.post("/api/wiki/notes/x/pin", json={"pinned": False}, headers=OWNER).json() == {"pinned": ["y"]}
    assert client.post("/api/wiki/notes/nope/pin", json={"pinned": True}, headers=OWNER).status_code == 404
    assert built == [1, 1, 1] and content.pinned(real(path)) == ["y"]
