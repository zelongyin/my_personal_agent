from core import sources_cfg


def test_add_toggle_remove_roundtrip(tmp_path):
    p = tmp_path / "feeds.yaml"
    sources_cfg.save_feeds([{"name": "A", "url": "https://a.example/feed/"}], p)
    feeds = sources_cfg.add_feed("B", "https://b.example/rss", path=p)
    assert [f["name"] for f in feeds] == ["A", "B"]
    feeds = sources_cfg.set_enabled("https://a.example/feed", False, path=p)      # trailing slash tolerant
    assert feeds[0]["enabled"] is False and "enabled" not in feeds[1]
    feeds = sources_cfg.set_enabled("https://a.example/feed/", True, path=p)
    assert "enabled" not in feeds[0]
    feeds = sources_cfg.add_feed("dup", "https://b.example/rss/", path=p)           # duplicate url → no new row
    assert len(feeds) == 2
    feeds = sources_cfg.set_enabled("https://b.example/rss", kind="research", path=p)  # always pass path= in tests
    assert feeds[1]["kind"] == "research" and sources_cfg.feed_kinds(p) == {"A": "news", "B": "research"}
    feeds = sources_cfg.remove_feed("https://b.example/rss", p)
    assert [f["name"] for f in feeds] == ["A"]
    assert p.read_text().startswith("# RSS/Atom feeds")
