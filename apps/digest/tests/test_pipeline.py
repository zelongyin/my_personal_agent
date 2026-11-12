"""End-to-end dry run against a temp DB with fixture-backed fetchers. Twice: no duplicates, no second email."""
import datetime as dt
import sqlite3
import xml.etree.ElementTree as ET

from apps.digest import run as digest_run
from apps.digest.sources.arxiv import _parse_feed
from apps.digest.sources.base import Fetcher, FetchResult
from core.notify import email as notify_email

from .conftest import FIX


class FixtureArxiv(Fetcher):
    name = "arxiv"

    def fetch(self, since, until):
        items, _ = _parse_feed(ET.parse(FIX / "arxiv.atom").getroot())
        return FetchResult(source="arxiv", items=items, complete_until=until)


class Failing(Fetcher):
    name = "hn"

    def fetch(self, since, until):
        raise RuntimeError("boom")


def test_dry_run_twice_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(digest_run, "build_fetchers", lambda *a, **k: [FixtureArxiv(), Failing()])
    monkeypatch.setattr(notify_email, "OUTBOX", tmp_path / "outbox")
    db_path, site = tmp_path / "t.sqlite", tmp_path / "site"
    args = ["--dry", "--db", str(db_path), "--site", str(site)]

    assert digest_run.main(args) == 0
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert conn.execute("SELECT count(*) FROM items").fetchone()[0] == 3
    assert conn.execute("SELECT count(*) FROM scores WHERE run_id = 1").fetchone()[0] == 3
    run1 = conn.execute("SELECT * FROM runs WHERE id = 1").fetchone()
    assert run1["status"] == "partial" and "hn: RuntimeError: boom" in run1["error"]  # one failing fetcher ≠ failed run
    assert run1["n_new"] == 3 and run1["cost_usd"] == 0
    assert (site / "private" / "index.html").exists() and (site / "public" / "index.html").exists()
    assert len(list((site / "private" / "days").glob("*/*.html"))) == 3
    assert (site / "private" / "sw.js").exists() and not (site / "public" / "index.html").read_text().count('data-verdict')
    assert len(list((tmp_path / "outbox").glob("*digest-1.html"))) == 1
    wm = conn.execute("SELECT watermark, last_error FROM source_state WHERE source='arxiv'").fetchone()
    assert wm["watermark"] and wm["last_error"] is None
    assert conn.execute("SELECT last_error FROM source_state WHERE source='hn'").fetchone()[0]

    assert digest_run.main(args) == 0
    assert conn.execute("SELECT count(*) FROM items").fetchone()[0] == 3          # no duplicates
    assert conn.execute("SELECT count(*) FROM scores").fetchone()[0] == 3         # nothing re-scored
    assert conn.execute("SELECT n_new FROM runs WHERE id = 2").fetchone()[0] == 0
    assert len(list((tmp_path / "outbox").glob("*digest-*.html"))) == 1           # no second email


def test_private_page_has_feedback_controls_and_relative_urls(tmp_path, monkeypatch):
    monkeypatch.setattr(digest_run, "build_fetchers", lambda *a, **k: [FixtureArxiv()])
    monkeypatch.setattr(notify_email, "OUTBOX", tmp_path / "outbox")
    site = tmp_path / "site"
    assert digest_run.main(["--dry", "--db", str(tmp_path / "t.sqlite"), "--site", str(site)]) == 0
    html = (site / "private" / "research.html").read_text()
    assert 'data-verdict="1"' in html and 'href="app.css"' in html and 'href="/' not in html
    archived = (site / "private" / "days").glob("*/research.html").__next__().read_text()
    assert 'href="../../app.css"' in archived
    assert "profile" not in (site / "public" / "index.html").read_text().lower()
    assert isinstance(dt.datetime.now(), dt.datetime)


def test_unscored_backlog_is_picked_up(tmp_path, monkeypatch):
    """A run that failed after fetching leaves unscored items; the next run scores them."""
    monkeypatch.setattr(digest_run, "build_fetchers", lambda *a, **k: [FixtureArxiv()])
    monkeypatch.setattr(notify_email, "OUTBOX", tmp_path / "outbox")
    db_path, site = tmp_path / "t.sqlite", tmp_path / "site"
    args = ["--dry", "--db", str(db_path), "--site", str(site)]
    assert digest_run.main(args) == 0
    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM scores")  # simulate: fetched, never scored
    conn.commit()
    assert digest_run.main(args) == 0
    assert conn.execute("SELECT count(*) FROM scores WHERE run_id = 2").fetchone()[0] == 3
    assert conn.execute("SELECT n_new FROM runs WHERE id = 2").fetchone()[0] == 0


def test_settings_tab_styles_and_fonts_are_built(tmp_path, monkeypatch):
    monkeypatch.setattr(digest_run, "build_fetchers", lambda *a, **k: [FixtureArxiv()])
    monkeypatch.setattr(notify_email, "OUTBOX", tmp_path / "outbox")
    site = tmp_path / "site"
    assert digest_run.main(["--dry", "--db", str(tmp_path / "t.sqlite"), "--site", str(site)]) == 0
    priv, pub = site / "private", site / "public"
    settings_html = (priv / "settings.html").read_text()
    assert 'name="style" value="triage"' in settings_html and 'id="appearance"' in settings_html
    assert not (pub / "settings.html").exists() and 'settings.html' not in (pub / "index.html").read_text()
    for root in (priv, pub):
        assert all((root / f"style-{s}.css").exists() for s in ("triage", "contents", "classic", "instrument", "swiss", "focus", "pixel-tech"))
        assert (root / "icons" / "apple-touch-icon-pixel.png").exists() and (root / "icons" / "icon-pixel.svg").exists()
        assert all((root / "logos" / "pixel-tech" / f"{n}.webp").exists() for n in ("home", "research", "news", "markets", "games", "feedback"))
        assert not (root / "logos" / "pixel-tech" / "sheet.webp").exists()
        assert all((root / "scenes" / "gallery-v1" / n).exists() for n in ("scene.css", "scene.js", "room.png"))
        assert not (root / "scenes" / "gallery-v1" / "make_room.py").exists()
        lab = root / "scenes" / "cryolab-v1"  # the current scene: plates, a sprite per object (dawn and night), its CSS and JS
        assert all((lab / n).exists() for n in ("scene.css", "sprites.css", "scene.js", "plate.webp", "plate-night.webp", "owl-talk-night.webp", "door.webp"))
        assert not (lab / "make_scene.py").exists() and not (lab / "src").exists()  # the cutting script and the owner's source art stay in the repo
        assert (root / "fonts" / "literata.woff2").stat().st_size > 10_000
        assert (root / "icons" / "apple-touch-icon.png").read_bytes()[:4] == b"\x89PNG" and (root / "icons" / "icon.svg").exists()
    home = (priv / "index.html").read_text()
    assert 'class="hist"' in home and 'aria-current="page"' in home and 'data-style="' in home
    assert 'class="c1"' in home and 'scenes/cryolab-v1/scene.js' in home and 'name="scene"' in settings_html
    assert 'data-k="notebook"' in home and 'data-title="Research" data-sum="' in home  # a room's object carries its card's summary
    assert '<template id="scene-gallery-v1"><section class="g1"' in home and 'name="scene" value="gallery-v1"' in settings_html  # archived, restorable
    pub_home = (pub / "index.html").read_text()
    assert 'data-k="notebook" href="research.html"' in pub_home and 'href="markets.html"' not in pub_home.split('class="c1"')[1].split("</section>")[0]
    assert all(f'value="{s}"' in settings_html for s in ("triage", "contents", "classic", "instrument", "swiss", "focus", "pixel-tech"))
    assert 'name="icon" value="pixel"' in settings_html and 'name="font" value="grotesk"' in settings_html and "make_pixel_icon" not in " ".join(p.name for p in (priv / "icons").iterdir())


def test_votes_become_reader_examples(tmp_path):
    from apps.digest.rank import score
    from core import db
    from core.llm.prompts import load_prompt

    conn = db.connect(tmp_path / "v.sqlite")
    db.init(conn)
    assert score.vote_examples(conn) == "(no votes yet)" and score.vote_examples(None) == "(no votes yet)"
    conn.execute("INSERT INTO items(app, source, external_id, url, title, content_hash) VALUES ('digest','arxiv','a','u1','Fluxonium readout at 99.9%','h1'),"
                 " ('digest','hn','b','u2','A new JS framework','h2'), ('digest','rss','c','u3','Skipped quietly','h3'), ('mailbox','gmail','d','u4','Mail vote','h4')")
    conn.execute("INSERT INTO feedback(item_id, verdict, note, created_at) VALUES (1, 1, 'more of this', '2026-01-01T00:00:00Z'), (2, -1, NULL, '2026-01-02T00:00:00Z'),"
                 " (3, 0, NULL, '2026-01-03T00:00:00Z'), (4, 1, NULL, '2026-01-04T00:00:00Z')")
    conn.commit()
    ex = score.vote_examples(conn)
    assert ex.splitlines() == ["- not useful: A new JS framework (hn)", "- useful: Fluxonium readout at 99.9% (arxiv) — they wrote: \"more of this\""]
    assert score.vote_examples(conn, limit=1) == "- not useful: A new JS framework (hn)"
    (tmp_path / "p.md").write_text("taste")
    prompt = load_prompt(score.PROMPT_FILE)
    system = score.system_prompt(prompt, tmp_path / "p.md", ["qc"], conn)
    assert prompt.version == "2" and "<votes>\n" + ex + "\n</votes>" in system and "{{" not in system
