"""Wiki furniture: folders become tabs, a recipe renders its steps and grid, the bottom bar is private only."""
import textwrap

from apps.wiki import build as wbuild
from apps.wiki import content
from core.web import build as web_build


def test_live_wiki_builds_recipe_pages(tmp_path):
    out = wbuild.build(None, site_root=tmp_path, log=lambda *_: None)
    names = {str(p.relative_to(tmp_path / "private")) for p in out}
    assert {"wiki/index.html", "wiki/recipes/index.html", "wiki/recipes/oxgen-etch.html"} <= names
    page = (tmp_path / "private" / "wiki" / "recipes" / "oxgen-etch.html").read_text()
    assert 'class="on">Recipes' in page and 'class="sections"' in page and 'data-section="wiki" aria-current="page"' in page
    assert "Ar Cl2 Etch" in page and "500 W" in page and "± 25.0 W" in page  # step, value, alarm level
    assert page.count('class="rx-step"') == 8 and 'href="../../app.css"' in page
    assert not (tmp_path / "public").exists()  # private only


def test_tabs_follow_folders_and_notes_render(tmp_path):
    wiki = tmp_path / "wiki"
    (wiki / "notes").mkdir(parents=True)
    (wiki / "recipes").mkdir()
    no_team = tmp_path / "no-team"  # no agent/team/ here, so no Team tab
    assert content.tabs(wiki, no_team) == []
    (wiki / "notes" / "tool-ids.md").write_text(textwrap.dedent("""\
        # Tool IDs

        The ICP300 is **220303** on the badge reader.

        | tool | id |
        |---|---|
        | ICP300 | 220303 |
        """))
    assert [t["key"] for t in content.tabs(wiki, no_team)] == ["notes"]
    out = wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki, team_dir=no_team)
    names = {str(p.relative_to(tmp_path / "site" / "private")) for p in out}
    assert names == {"wiki/index.html", "wiki/notes/index.html", "wiki/notes/tool-ids.html"}
    page = (tmp_path / "site" / "private" / "wiki" / "notes" / "tool-ids.html").read_text()
    assert "<h1>Tool IDs</h1>" in page and "<strong>220303</strong>" in page and "<table>" in page
    assert 'class="on">Notes' in page and "Recipes" not in page.split("<main>")[0]  # only folders with files are tabs


def test_recipe_values_become_pairs():
    assert content.pairs("Off") == [("Off", "")]
    assert content.pairs({"Pressure": "20.0 mTorr", "Auto park": ""}) == [("Pressure", "20.0 mTorr"), ("Auto park", "")]
    assert content.pairs(None) == []


def test_public_pages_have_no_section_bar():
    e = web_build.env()
    t = e.from_string('{% extends "base.html" %}')
    ctx = {"tab": "home", "root": "", "archived": False, "day": None, "build_id": "x"}
    assert 'class="sections"' not in t.render(**ctx, public=True)
    private = t.render(**ctx, public=False)
    assert 'class="sections"' in private and 'data-section="agent" aria-current="page"' in private
    assert "apps.wiki.build" in web_build.FURNITURE_BUILDERS


def test_team_tab_renders_roles_and_handoffs(tmp_path):
    team = tmp_path / "team"
    (team / "shared").mkdir(parents=True)
    (team / "shared" / "memory.md").write_text("# Shared memory\n\n- Owner reads on a phone.\n")
    (team / "wiki").mkdir()
    (team / "wiki" / "charter.md").write_text("# Wiki\n\n**Owns:** the Wiki section.\n")
    (team / "wiki" / "memory.md").write_text("# Wiki memory\n\n- Shipped 2026-11-10.\n")
    (team / "wiki" / "log.md").write_text("# Wiki handoffs\n\n## 2026-11-10 · wiki\n**Did:** first.\n\n## 2026-11-11 · wiki\n**Did:** second.\n")
    (team / "wiki" / "notes").mkdir()
    (team / "wiki" / "notes" / "a.md").write_text("---\nname: a-note\ndescription: why\n---\n\nBody here.\n")
    assert content.handoffs(team / "wiki" / "log.md")[0]["head"] == "2026-11-11 · wiki"  # newest first
    wiki = tmp_path / "wiki"
    (wiki / "recipes").mkdir(parents=True)
    assert [t["key"] for t in content.tabs(wiki, team)] == ["team"]
    out = wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki, team_dir=team)
    names = {str(p.relative_to(tmp_path / "site" / "private")) for p in out}
    assert {"wiki/team/index.html", "wiki/team/wiki.html"} <= names
    index = (tmp_path / "site" / "private" / "wiki" / "team" / "index.html").read_text()
    assert "Owner reads on a phone" in index and "Last handoff: 2026-11-11 · wiki" in index and "the Wiki section." in index
    role = (tmp_path / "site" / "private" / "wiki" / "team" / "wiki.html").read_text()
    assert role.index("second.") < role.index("first.") and "<strong>Did:</strong>" in role and "a-note" in role and "Body here." in role
    assert 'class="on">Team' in role
