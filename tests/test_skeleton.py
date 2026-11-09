"""Skeleton smoke tests: schema applies, config loads, app.yaml is well-formed."""

import yaml

from core import db
from core.config import ROOT, settings


def test_schema_applies_in_memory():
    conn = db.connect(":memory:")
    db.init(conn)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("items", "scores", "feedback", "runs", "jobs", "inbox", "conversation", "profile_versions", "apps"):
        assert t in tables
    # FTS5 is available and wired by trigger
    conn.execute(
        "INSERT INTO items(app, source, external_id, url, title, abstract, content_hash) "
        "VALUES ('digest','arxiv','x1','u','Fluxonium readout','a qubit paper','h')"
    )
    assert conn.execute("SELECT count(*) FROM items_fts WHERE items_fts MATCH 'fluxonium'").fetchone()[0] == 1


def test_schema_is_idempotent():
    conn = db.connect(":memory:")
    db.init(conn)
    db.init(conn)
    assert conn.execute("SELECT count(*) FROM schema_version").fetchone()[0] == 1


def test_settings_load():
    s = settings()
    assert s.tz == "America/Los_Angeles"
    assert s.paths.db.endswith("data/pa.sqlite")
    assert s.rank.embeddings is False
    assert s.llm.reader_model == "claude-haiku-5-5"


def test_digest_app_yaml():
    app = yaml.safe_load((ROOT / "apps/digest/app.yaml").read_text())
    assert app["name"] == "digest"
    assert app["schedule"] == "06:00"
    assert {p["route"] for p in app["pages"]} >= {"/index.html", "/research.html", "/news.html"}
    assert "Other" in app["tags"]


def test_sources_yaml_matches_prior_art():
    src = yaml.safe_load((ROOT / "config/sources.yaml").read_text())
    assert src["arxiv"]["categories"] == [
        "quant-ph", "cond-mat.supr-con", "cond-mat.mes-hall", "physics.app-ph", "physics.optics"
    ]
    feeds = yaml.safe_load((ROOT / "config/feeds.yaml").read_text())["rss"]
    assert all("url" in f and "name" in f for f in feeds)
    sugg = yaml.safe_load((ROOT / "config/feeds_suggested.yaml").read_text())["suggested"]
    assert all("url" in f and "name" in f for g in sugg for f in g["feeds"])
