import datetime as dt

from apps.digest.sources.github import GithubReleasesFetcher, GithubSearchFetcher
from apps.digest.sources.hn import HNFetcher
from apps.digest.sources.rss import RssFetcher
from apps.digest.sources.rules import Rules
from core.items import Item

from .conftest import LONG_AGO, NOW

quiet = lambda *_: None  # noqa: E731


def test_rss_items_and_dead_feed_is_non_fatal(fixture_transport):
    f = RssFetcher([{"name": "Quanta", "url": "https://www.quantamagazine.org/physics/feed/"},
                    {"name": "Dead", "url": "https://dead.example/feed"}], log=quiet)
    f.transport = fixture_transport
    res = f.fetch(LONG_AGO, NOW)
    assert len(res.items) == 5
    it = res.items[0]
    assert it.source == "rss" and it.url.startswith("https://www.quantamagazine.org/") and it.published_at
    assert "<" not in it.abstract and it.extra["feed"] == "Quanta"
    assert res.error and "Dead" in res.error and res.complete_until == NOW


def test_rss_cold_start_filters_old_entries(fixture_transport):
    f = RssFetcher([{"name": "Quanta", "url": "https://www.quantamagazine.org/physics/feed/"}], log=quiet)
    f.transport = fixture_transport
    assert f.fetch(None, NOW).items == [] or all(i.published_at >= NOW.replace(day=6) for i in f.fetch(None, NOW).items)


def test_rss_accepts_wordpress_com_api(fixture_transport):
    url = "https://public-api.wordpress.com/rest/v1.1/sites/scottaaronson.blog/posts/?number=3"
    f = RssFetcher([{"name": "Shtetl", "url": url}], log=quiet)
    f.transport = fixture_transport
    res = f.fetch(LONG_AGO, dt.datetime(2026, 11, 12, tzinfo=dt.UTC))
    assert len(res.items) == 3 and res.error is None
    it = res.items[0]
    assert it.source == "rss" and it.external_id.startswith("https://scottaaronson.blog/?p=") and it.url == it.external_id
    assert "&#8217;" not in it.title and "<" not in it.abstract and it.authors == ["Scott"]
    assert it.published_at.tzinfo and it.extra["feed"] == "Shtetl" and it.extra["kind"] == "news"
    assert f.fetch(dt.datetime(2030, 1, 1, tzinfo=dt.UTC), dt.datetime(2030, 1, 2, tzinfo=dt.UTC)).items == []


def test_github_releases(fixture_transport):
    f = GithubReleasesFetcher(["qutip/qutip"], log=quiet)
    f.transport = fixture_transport
    res = f.fetch(LONG_AGO, NOW)
    assert len(res.items) == 3
    assert all(i.title.startswith("qutip/qutip · ") and i.external_id.startswith("qutip/qutip#") for i in res.items)
    assert res.items[0].extra["repo"] == "qutip/qutip"


def test_github_search(fixture_transport):
    f = GithubSearchFetcher([{"name": "q", "query": "quantum created:>{since}"}], log=quiet)
    f.transport = fixture_transport
    res = f.fetch(LONG_AGO, NOW)
    assert len(res.items) == 3
    assert all(i.source == "github_search" and "stars" in i.extra and i.url.startswith("https://github.com/") for i in res.items)


def test_hn_keyword_filter(fixture_transport):
    f = HNFetcher(min_points=100, keywords=None, log=quiet)
    f.transport = fixture_transport
    allres = f.fetch(LONG_AGO, NOW)
    assert len(allres.items) == 5 and all(i.extra["points"] > 100 for i in allres.items)
    f2 = HNFetcher(min_points=100, keywords=["zzz-no-such-word"], log=quiet)
    f2.transport = fixture_transport
    assert f2.fetch(LONG_AGO, NOW).items == []


def test_rules_force_and_exclude():
    r = Rules({"always_include_authors": ["Jane Q. Doe"], "always_include_keywords": ["fluxonium"],
               "exclude_keywords": ["metamaterial"]})
    mk = lambda t, a=(): Item(source="x", external_id=t, url="u", title=t, authors=list(a))  # noqa: E731
    assert r.forced(mk("A Fluxonium readout"))
    assert r.forced(mk("anything", ["Jane Q. Doe"])) and not r.forced(mk("anything", ["Jane Q. Doering"]))
    assert r.excluded(mk("Classical metamaterial lens"))
    assert not r.excluded(mk("fluxonium metamaterial"))  # forced wins


# --- preview images from a site's own WordPress API (feeds that publish none) ---------------------

WP_POSTS = [
    {"link": "https://qcr.test/a-post/", "content": {"rendered": "<p>Lead</p><img src='https://qcr.test/hero.png'/> more"}},
    {"link": "https://qcr.test/no-picture/", "content": {"rendered": "<p>words only</p>"}},
]
RSS_NO_IMAGES = """<?xml version="1.0"?><rss version="2.0"><channel><title>QCR</title>
<item><title>A post</title><link>https://qcr.test/a-post/</link><guid>a</guid>
 <pubDate>Fri, 13 Nov 2026 10:00:00 GMT</pubDate><description>no picture here</description></item>
<item><title>No picture</title><link>https://qcr.test/no-picture/</link><guid>b</guid>
 <pubDate>Fri, 13 Nov 2026 11:00:00 GMT</pubDate><description>nor here</description></item>
</channel></rss>"""


def wp_transport(api_status=200, seen=None):
    import httpx

    def handler(req: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(str(req.url))
        if "wp-json" in req.url.path:
            return httpx.Response(api_status, json=WP_POSTS if api_status == 200 else {"error": "nope"})
        return httpx.Response(200, content=RSS_NO_IMAGES.encode(), headers={"content-type": "application/rss+xml"})

    return httpx.MockTransport(handler)


def _fetch(feed, transport):
    import datetime as dt

    from apps.digest.sources.rss import RssFetcher

    f = RssFetcher([feed], log=lambda *_: None)
    f.transport = transport
    now = dt.datetime(2026, 11, 14, tzinfo=dt.UTC)
    return f.fetch(now - dt.timedelta(days=3), now)


def test_wordpress_api_fills_an_image_the_feed_does_not_carry():
    seen = []
    feed = {"name": "QCR", "url": "https://qcr.test/feed/", "kind": "news", "image_api": "wordpress"}
    res = _fetch(feed, wp_transport(seen=seen))
    by = {i.title: i.extra.get("image") for i in res.items}
    assert by["A post"] == "https://qcr.test/hero.png"
    assert by["No picture"] is None                      # the API has no picture for it either
    assert any("wp-json/wp/v2/posts" in u for u in seen)
    assert res.error is None


def test_the_api_is_only_called_when_the_feed_opts_in():
    seen = []
    feed = {"name": "QCR", "url": "https://qcr.test/feed/", "kind": "news"}   # no image_api
    res = _fetch(feed, wp_transport(seen=seen))
    assert all(i.extra.get("image") is None for i in res.items)
    assert not any("wp-json" in u for u in seen)


def test_a_broken_image_api_never_costs_the_items():
    feed = {"name": "QCR", "url": "https://qcr.test/feed/", "kind": "news", "image_api": "wordpress"}
    res = _fetch(feed, wp_transport(api_status=500))
    assert [i.title for i in res.items] == ["A post", "No picture"]           # items survive
    assert "QCR images" in (res.error or "")                                  # and the failure is recorded
