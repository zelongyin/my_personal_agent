"""Wiki furniture: folders become tabs, a recipe renders its steps and grid, the bottom bar is private only."""
import textwrap

from apps.wiki import build as wbuild
from apps.wiki import content
from core.web import build as web_build


def built(out, priv):
    """Site-relative names of the pages a build wrote, without the redirect stubs left at the old wiki/<kind>/ paths."""
    return {str(p.relative_to(priv)) for p in out if p.suffix == ".html" and "http-equiv" not in p.read_text()}


def test_live_wiki_builds_recipe_pages(tmp_path):
    out = wbuild.build(None, site_root=tmp_path, log=lambda *_: None)
    names = built(out, tmp_path / "private")
    assert {"wiki/index.html", "dev/index.html", "lab/index.html",
            "lab/recipes/index.html", "lab/recipes/oxgen-etch.html"} <= names
    page = (tmp_path / "private" / "lab" / "recipes" / "oxgen-etch.html").read_text()
    assert 'class="on">Recipes' in page and 'class="sections"' in page and 'data-section="lab" aria-current="page"' in page
    assert "Ar Cl2 Etch" in page and "500 W" in page and "± 25.0 W" in page  # step, value, alarm level
    assert page.count('class="rx-step"') == 8 and 'href="../../app.css"' in page
    assert not (tmp_path / "public").exists()  # private only


def test_tabs_follow_folders_and_notes_render(tmp_path):
    wiki = tmp_path / "wiki"
    (wiki / "notes").mkdir(parents=True)
    (wiki / "recipes").mkdir()
    no_team = tmp_path / "no-team"  # no agent/team/ here, so no Team tab
    assert [t["key"] for t in content.tabs(wiki, no_team)] == ["history"]  # the History tab is always there
    (wiki / "notes" / "tool-ids.md").write_text(textwrap.dedent("""\
        # Tool IDs

        The ICP300 is **220303** on the badge reader.

        | tool | id |
        |---|---|
        | ICP300 | 220303 |
        """))
    assert [t["key"] for t in content.tabs(wiki, no_team)] == ["notes", "history"]
    out = wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki, team_dir=no_team)
    names = built(out, tmp_path / "site" / "private")
    assert names == {"wiki/index.html", "dev/index.html", "lab/index.html", "dev/history/index.html", "dev/notes/index.html", "dev/notes/tool-ids.html"}
    page = (tmp_path / "site" / "private" / "dev" / "notes" / "tool-ids.html").read_text()
    assert 'data-section="dev" aria-current="page"' in page and 'href="../../dev/history/index.html"' in page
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
    assert private.count("data-section=") == 4   # Agent, Lab, Dev, Wiki
    assert ">Lab</a>" in private and ">Dev</a>" in private and ">Wiki</a>" in private
    assert "apps.wiki.build" in web_build.FURNITURE_BUILDERS


def test_team_tab_is_a_directory_with_subpages(tmp_path):
    team = tmp_path / "team"
    (team / "shared" / "notes").mkdir(parents=True)
    (team / "shared" / "memory.md").write_text("# Shared memory\n\n- Owner reads on a phone.\n- Work on main.\n")
    (team / "shared" / "notes" / "s.md").write_text("---\nname: shared-note\ndescription: d\n---\n\nShared body.\n")
    (team / "wiki" / "notes").mkdir(parents=True)
    (team / "wiki" / "charter.md").write_text("# Wiki\n\n**Owns:** the Wiki section (`apps/wiki/`).\n\n**Usually invoked as:** a session.\n")
    (team / "wiki" / "memory.md").write_text("# Wiki memory\n\n- Shipped 2026-11-10.\n")
    (team / "wiki" / "log.md").write_text("# Wiki handoffs\n\n## 2026-11-10 · wiki (first session)\n**Did:** first thing (`abc`).\n\n## 2026-11-11 · wiki\n**Did:** second thing.\n**Why:** reasons.\n")
    (team / "wiki" / "notes" / "a.md").write_text("---\nname: a-note\ndescription: why\n---\n\nBody here.\n")
    roles = content.team_roles(team)
    assert [r["slug"] for r in roles] == ["wiki"]
    wiki = roles[0]
    assert wiki["owns"] == "the Wiki section (`apps/wiki/`)." and wiki["invoked"] == "a session." and wiki["memory_lines"] == 1
    assert [h["date"] for h in wiki["handoffs"]] == ["2026-11-11", "2026-11-10"]  # newest first
    assert wiki["handoffs"][1]["who"] == "wiki (first session)" and wiki["handoffs"][1]["summary"] == "first thing (abc)."
    assert wiki["handoffs"][1]["id"] == "h1" and wiki["handoffs"][0]["id"] == "h2"  # anchors follow file order
    assert content.team_feed(roles)[0]["role"] == "Wiki" and content.team_feed(roles)[0]["date"] == "2026-11-11"
    shared = content.team_shared(team)
    assert shared["title"] == "Shared" and shared["memory_lines"] == 2 and shared["notes"][0]["title"] == "shared-note"
    wiki_dir = tmp_path / "wiki"
    (wiki_dir / "recipes").mkdir(parents=True)
    assert [t["key"] for t in content.tabs(wiki_dir, team)] == ["history", "team"]
    out = wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki_dir, team_dir=team)
    priv = tmp_path / "site" / "private"
    names = built(out, priv)
    assert names == {"wiki/index.html", "dev/index.html", "lab/index.html", "dev/history/index.html", "dev/team/index.html",
                     "dev/team/shared/index.html", "dev/team/shared/memory.html", "dev/team/shared/notes/s.html",
                     "dev/team/wiki/index.html", "dev/team/wiki/memory.html", "dev/team/wiki/handoffs.html", "dev/team/wiki/notes/a.html"}
    index = (priv / "dev" / "team" / "index.html").read_text()
    assert 'href="../../app.css"' in index
    assert "Shared memory" in index and "2 facts" in index and 'href="wiki/index.html"' in index  # member cards
    assert "Latest handoffs" in index and "second thing." in index and 'href="wiki/handoffs.html#h2"' in index
    assert "Owner reads on a phone" not in index  # the shared memory lives on its own page now
    role = (priv / "dev" / "team" / "wiki" / "index.html").read_text()
    assert 'class="on">Team' in role and 'href="../../../app.css"' in role
    assert "Charter" in role and "Latest handoff" in role and "second thing." in role and "first thing" not in role
    assert 'href="notes/a.html"' in role and 'href="memory.html"' in role and 'aria-current="page">Overview' in role
    hands = (priv / "dev" / "team" / "wiki" / "handoffs.html").read_text()
    assert hands.index("second thing.") < hands.index("first thing") and 'id="h2"' in hands and "<strong>Why:</strong>" in hands
    note = (priv / "dev" / "team" / "wiki" / "notes" / "a.html").read_text()
    assert "Body here." in note and 'href="../../../../app.css"' in note and 'href="../index.html"' in note
    shared_page = (priv / "dev" / "team" / "shared" / "index.html").read_text()
    assert "Owner reads on a phone." in shared_page and "Handoffs" not in shared_page and 'href="notes/s.html"' in shared_page


def test_blog_articles_render_newest_first_with_contents_and_related_notes(tmp_path):
    wiki = tmp_path / "wiki"
    (wiki / "blog").mkdir(parents=True)
    (wiki / "notes").mkdir()
    (wiki / "notes" / "architecture.md").write_text("# How the house works\n\nOne picture.\n")
    (wiki / "blog" / "2026-11-11-a-home.md").write_text(
        "---\ntitle: A home, not a tool\ndate: 2026-11-11\nauthor: the back end\nsummary: Why a house.\n---\n\n# A home, not a tool\n\n"
        "Intro. The picture is in the Notes section, under *How the house works*.\n\n## What we built\n\nFurniture.\n\n## Should it be built this way?\n\nYes.\n")
    (wiki / "blog" / "2026-11-10-older.md").write_text("# Older piece\n\nNo frontmatter here.\n")
    notes = [content.note(p) for p in content.files("notes", wiki)]
    a = content.article(wiki / "blog" / "2026-11-11-a-home.md", notes)
    assert a["title"] == "A home, not a tool" and a["date"] == "2026-11-11" and a["author"] == "the back end" and a["summary"] == "Why a house."
    assert not a["markdown"].startswith("#") and "Intro." in a["markdown"] and [n["slug"] for n in a["related"]] == ["architecture"]
    b = content.article(wiki / "blog" / "2026-11-10-older.md", notes)
    assert b["title"] == "Older piece" and b["date"] == "2026-11-10" and b["summary"] == "No frontmatter here." and b["related"] == []
    assert [t["key"] for t in content.tabs(wiki, tmp_path / "noteam")] == ["blog", "notes", "history"]
    out = wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki, team_dir=tmp_path / "noteam")
    priv = tmp_path / "site" / "private"
    assert {"dev/blog/index.html", "dev/blog/2026-11-11-a-home.html", "dev/blog/2026-11-10-older.html"} <= built(out, priv)
    index = (priv / "dev" / "blog" / "index.html").read_text()
    assert index.index("A home, not a tool") < index.index("Older piece") and "November 11, 2026" in index and "Why a house." in index
    page = (priv / "dev" / "blog" / "2026-11-11-a-home.html").read_text()
    assert 'class="on">Blog' in page and "<h1>A home, not a tool</h1>" in page and "By the back end" in page
    assert '<h2 id="what-we-built">What we built</h2>' in page and 'href="#what-we-built"' in page  # sections and Contents
    assert 'href="../notes/architecture.html"' in page and "Mentioned" in page  # the note the text names
    assert 'href="2026-11-10-older.html"' in page and "Older" in page
    older = (priv / "dev" / "blog" / "2026-11-10-older.html").read_text()
    assert 'href="2026-11-11-a-home.html"' in older and "Contents" not in older  # one section: no contents list


def test_history_lists_briefings_newest_first_with_listen(tmp_path):
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE briefings (day TEXT PRIMARY KEY, headline TEXT, text TEXT, model TEXT, data TEXT)")
    conn.execute("INSERT INTO briefings VALUES ('2026-11-10', 'Check your account', 'First para.\n\nSecond <b>para</b>.', 'claude-sonnet-5-5', '{\"secret\": 1}')")
    conn.execute("INSERT INTO briefings VALUES ('2026-11-11', 'Transmon day', 'Only para.', 'claude-sonnet-5-5', '')")
    briefs = content.briefings(conn)
    assert [b["day"] for b in briefs] == ["2026-11-11", "2026-11-10"] and briefs[1]["paragraphs"] == ["First para.", "Second <b>para</b>."]
    assert content.briefings(None) == []
    wiki = tmp_path / "wiki"
    (wiki / "recipes").mkdir(parents=True)
    out = wbuild.build(conn, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki, team_dir=tmp_path / "noteam")
    priv = tmp_path / "site" / "private"
    assert {"dev/history/index.html", "dev/history/briefings/index.html", "dev/history/briefings/2026-11-11.html",
            "dev/history/briefings/2026-11-10.html"} <= built(out, priv)
    assert "dev/history/briefings/index.html" in (priv / "wiki" / "history" / "briefings" / "index.html").read_text()  # old link redirects
    index = (priv / "dev" / "history" / "index.html").read_text()
    assert 'class="on">History' in index and 'href="briefings/index.html"' in index and "2 briefings" in index
    log = (priv / "dev" / "history" / "briefings" / "index.html").read_text()
    assert log.index("Transmon day") < log.index("Check your account") and 'href="2026-11-10.html"' in log and 'href="../../../app.css"' in log
    page = (priv / "dev" / "history" / "briefings" / "2026-11-10.html").read_text()
    assert "<h1>Check your account</h1>" in page and "November 10, 2026" in page and "&lt;b&gt;para&lt;/b&gt;" in page  # text is data, escaped
    assert "secret" not in page and 'id="hs-listen"' in page and "speechSynthesis" in page and 'href="2026-11-11.html"' in page
    assert not (tmp_path / "site" / "public").exists()


def test_subpages_have_a_back_link_one_level_up(tmp_path):
    wbuild.build(None, site_root=tmp_path, log=lambda *_: None)
    priv = tmp_path / "private"
    recipe = (priv / "lab" / "recipes" / "oxgen-etch.html").read_text()
    assert 'class="back" href="index.html"' in recipe and "</svg>Recipes</a>" in recipe
    assert 'class="back"' not in (priv / "lab" / "recipes" / "index.html").read_text()  # a tab's own page has nothing above it


def test_devices_pages_with_their_figures(tmp_path):
    wiki = tmp_path / "wiki"
    (wiki / "devices").mkdir(parents=True)
    (wiki / "devices" / "ats.md").write_text("# ATS\n\nThe asymmetrically threaded SQUID.\n\n<figure class=\"fig\"><img src=\"map.png\" alt=\"m\"></figure>\n")
    (wiki / "devices" / "map.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    assert [(t["key"], t["section"]) for t in content.tabs(wiki, tmp_path / "noteam") if t["section"] == "wiki"] == [("devices", "wiki")]
    out = wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=wiki, team_dir=tmp_path / "noteam")
    priv = tmp_path / "site" / "private"
    assert {"wiki/devices/index.html", "wiki/devices/ats.html"} <= built(out, priv)
    assert (priv / "wiki" / "devices" / "map.png").read_bytes().startswith(b"\x89PNG")  # the figure sits beside its page
    page = (priv / "wiki" / "devices" / "ats.html").read_text()
    assert 'class="on">Devices' in page and "<h1>ATS</h1>" in page and 'src="map.png"' in page and 'class="back" href="index.html"' in page
    assert 'data-section="wiki" aria-current="page"' in page
    assert "The asymmetrically threaded SQUID." in (priv / "wiki" / "devices" / "index.html").read_text()


def test_a_lab_site_shows_in_place_in_the_wiki(tmp_path, monkeypatch):
    """The owner's ticket (2026-12-07): the lab's Quantum Hardware course site as a Wiki tab, shown in a frame of its own
    and loaded by the browser from its home. Only https sites; the frame cannot steer this page."""
    from pathlib import Path

    from apps.wiki import content

    live = content.sites(Path(content.__file__).with_name("app.yaml"))
    assert any(s["key"] == "quantum-hardware" and s["url"].startswith("https://linqs.stanford.edu/") for s in live)
    cfg = tmp_path / "sites.yaml"
    cfg.write_text("sites:\n  - {key: quantum-hardware, label: Quantum Hardware, url: 'https://linqs.stanford.edu/qh/'}\n"
                   "  - {key: plain, label: Plain, url: 'http://example.com/'}\n")
    monkeypatch.setattr(content, "APP_YAML", cfg)
    assert [s["key"] for s in content.sites()] == ["quantum-hardware"]  # https only
    assert {"key": "quantum-hardware", "label": "Quantum Hardware", "section": "wiki",
            "href": "wiki/quantum-hardware/index.html"} in content.site_tabs()
    wbuild.build(None, site_root=tmp_path / "site", log=lambda *_: None, wiki_dir=tmp_path / "wiki", team_dir=tmp_path / "no-team")
    page = (tmp_path / "site" / "private" / "wiki" / "quantum-hardware" / "index.html").read_text()
    assert 'src="https://linqs.stanford.edu/qh/"' in page and "sandbox=" in page and "allow-top-navigation" not in page
    assert "Open in a new tab" in page


def test_a_run_sheet_is_listed_apart_from_the_tool_recipes(tmp_path):
    """The owner's run sheet is a Google Doc, not a tool recipe, so Recipes shows it under its own heading
    (owner, 2026-12-11). Read from config/gdocs.yaml; none of the gdocs piece's code is imported."""
    cfg = tmp_path / "gdocs.yaml"
    cfg.write_text(
        "docs:\n"
        "  - slug: sop\n    title: SOP\n    label: SOP\n"
        "  - slug: circuit-fab\n    kind: runsheet\n    heading: Circuit Fab Process\n"
        "    blurb: Start to finish.\n")
    out = content.runsheets(cfg)
    assert out == [{"slug": "circuit-fab", "title": "Circuit Fab Process",
                    "blurb": "Start to finish.", "href": "circuit-fab.html"}]


def test_no_config_means_no_run_sheets_rather_than_a_broken_page(tmp_path):
    assert content.runsheets(tmp_path / "nothing.yaml") == []
    bad = tmp_path / "bad.yaml"
    bad.write_text("docs: [: :\n")
    assert content.runsheets(bad) == []
