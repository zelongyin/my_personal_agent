"""Preview pictures read from an article's own head (apps/digest/images.py). No model, no key, no network."""
import json

import httpx

from apps.digest import images
from core import db

HEAD = """<html><head><title>t</title>
<meta property="og:image" content="{img}">
<meta name="twitter:image" content="https://x.test/twitter.png">
</head><body><img src="https://x.test/body.png"></body></html>"""


def page(img="https://x.test/hero.png"):
    return HEAD.format(img=img).encode()


def transport(routes, seen=None):
    def handler(req: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(str(req.url))
        status, body = routes.get(str(req.url), (404, b""))
        return httpx.Response(status, content=body, headers={"content-type": "text/html"})
    return httpx.MockTransport(handler)


def house(tmp_path, items):
    conn = db.connect(str(tmp_path / "t.sqlite"))
    db.init(conn)
    conn.execute("INSERT INTO runs(id, app, kind, status) VALUES (1,'digest','daily','ok')")
    for n, (url, score, extra) in enumerate(items, start=1):
        conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash, raw)"
                     " VALUES (?,'digest','rss',?,?,?,?,?)",
                     (n, f"e{n}", url, f"title {n}", f"h{n}", json.dumps({"extra": extra})))
        conn.execute("INSERT INTO scores(item_id, run_id, score, model, prompt_version) VALUES (?,1,?,'m','v')", (n, score))
    conn.commit()
    return conn


def img_of(conn, n):
    raw = json.loads(conn.execute("SELECT raw FROM items WHERE id=?", (n,)).fetchone()["raw"])
    return raw["extra"].get("image"), raw["extra"].get("image_tried")


# --- reading the tag ---------------------------------------------------------------------------

def test_head_image_prefers_og_then_twitter_then_link():
    assert images.head_image(HEAD.format(img="https://x.test/hero.png")) == "https://x.test/hero.png"
    only_tw = '<head><meta name="twitter:image" content="https://x.test/t.png"></head>'
    assert images.head_image(only_tw) == "https://x.test/t.png"
    only_link = '<head><link rel="image_src" href="/rel.png"></head>'
    assert images.head_image(only_link, "https://x.test/a/b") == "https://x.test/rel.png"
    assert images.head_image("<head><title>nothing</title></head>") is None


def test_a_picture_in_the_body_is_not_a_preview():
    """Only the head counts: a picture inside the article is not the publisher's declared preview."""
    body_only = "<head><title>t</title></head><body><meta property='og:image' content='https://x.test/no.png'></body>"
    assert images.head_image(body_only) is None


def test_single_quotes_odd_spacing_and_a_bad_scheme():
    assert images.head_image("<head><meta  property = 'og:image'   content='https://x.test/q.png' /></head>") == "https://x.test/q.png"
    assert images.head_image('<head><meta property="og:image" content="data:image/png;base64,AAA"></head>') is None


# --- filling items -----------------------------------------------------------------------------

def test_fill_writes_the_picture_and_records_the_outcome(tmp_path):
    conn = house(tmp_path, [("https://x.test/a", 7, {"feed": "F"}), ("https://x.test/none", 6, {"feed": "F"})])
    client = httpx.Client(transport=transport({"https://x.test/a": (200, page()), "https://x.test/none": (200, b"<head></head>")}))
    got = images.fill(conn, client=client, log=lambda *_: None)
    assert got == {"looked": 2, "found": 1, "skipped": 0}
    assert img_of(conn, 1) == ("https://x.test/hero.png", "found")
    assert img_of(conn, 2) == (None, "none")


def test_an_item_is_only_looked_up_once(tmp_path):
    conn = house(tmp_path, [("https://x.test/none", 6, {"feed": "F"})])
    t = transport({"https://x.test/none": (200, b"<head></head>")})
    images.fill(conn, client=httpx.Client(transport=t), log=lambda *_: None)
    seen = []
    again = images.fill(conn, client=httpx.Client(transport=transport({}, seen)), log=lambda *_: None)
    assert again == {"looked": 0, "found": 0, "skipped": 0} and seen == []     # nothing re-read


def test_low_scores_and_items_that_already_have_one_are_left_alone(tmp_path):
    conn = house(tmp_path, [("https://x.test/a", 2, {"feed": "F"}),
                            ("https://x.test/a", 9, {"feed": "F", "image": "https://x.test/already.png"})])
    seen = []
    got = images.fill(conn, client=httpx.Client(transport=transport({}, seen)), log=lambda *_: None)
    assert got == {"looked": 0, "found": 0, "skipped": 0} and seen == []
    assert img_of(conn, 2)[0] == "https://x.test/already.png"


def test_a_refused_page_is_marked_blocked_and_its_host_is_then_skipped(tmp_path):
    rows = [(f"https://wall.test/{n}", 7, {"feed": "F"}) for n in range(4)]
    conn = house(tmp_path, rows)
    t = transport({f"https://wall.test/{n}": (403, b"") for n in range(4)})
    images.fill(conn, client=httpx.Client(transport=t), log=lambda *_: None)
    assert all(img_of(conn, n)[1] == "blocked" for n in (1, 2, 3, 4))
    assert images.blocked_hosts(conn) == {"wall.test"}
    # a new item on that host costs no request at all
    conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash, raw)"
                 " VALUES (99,'digest','rss','e99','https://wall.test/new','t','h99','{\"extra\":{}}')")
    conn.execute("INSERT INTO scores(item_id, run_id, score, model, prompt_version) VALUES (99,1,8,'m','v')")
    conn.commit()
    seen = []
    got = images.fill(conn, client=httpx.Client(transport=transport({}, seen)), log=lambda *_: None)
    assert got == {"looked": 0, "found": 0, "skipped": 1} and seen == []
    assert img_of(conn, 99)[1] == "blocked"


def test_a_broken_page_never_raises(tmp_path):
    conn = house(tmp_path, [("https://x.test/boom", 7, {"feed": "F"})])

    def explode(req):
        raise httpx.ConnectError("no route")

    got = images.fill(conn, client=httpx.Client(transport=httpx.MockTransport(explode)), log=lambda *_: None)
    assert got["found"] == 0 and img_of(conn, 1)[1] == "error"


def test_coverage_reports_per_source(tmp_path):
    conn = house(tmp_path, [("https://x.test/a", 7, {"feed": "Has", "image": "https://x.test/i.png"}),
                            ("https://x.test/b", 7, {"feed": "Without"})])
    cov = {c["source"]: (c["with_image"], c["items"]) for c in images.coverage(conn)}
    assert cov["Has"] == (1, 1) and cov["Without"] == (0, 1)


def test_the_counts_always_have_the_same_shape(tmp_path):
    """The caller prints every count; an early return that drops one used to raise KeyError."""
    conn = house(tmp_path, [])
    assert set(images.fill(conn, log=lambda *_: None)) == {"looked", "found", "skipped"}


def test_reading_stops_at_the_preview_tag(tmp_path):
    """The tag is usually near the top; reading the whole head of a script-heavy page is wasted bytes."""
    read = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = (b'<html><head><meta property="og:image" content="https://x.test/early.png">'
                + b"<!--" + b"x" * 400_000 + b"-->")          # a huge head after the tag
        read.append(len(body))
        return httpx.Response(200, content=body, headers={"content-type": "text/html"})

    conn = house(tmp_path, [("https://x.test/big", 7, {"feed": "F"})])
    images.fill(conn, client=httpx.Client(transport=httpx.MockTransport(handler)), log=lambda *_: None)
    assert img_of(conn, 1) == ("https://x.test/early.png", "found")


def test_og_image_width_does_not_stop_the_read_early():
    html = ('<head><meta property="og:image:width" content="1200">'
            '<meta property="og:image" content="https://x.test/real.png"></head>')
    assert images.head_image(html) == "https://x.test/real.png"
    assert images._OG_IMAGE.search('<meta property="og:image:width" content="1200">') is None
