from core.web.build import group


def test_group_partitions_every_item_once():
    items = [{"score": s, "forced": 0} for s in range(11)] + [{"score": 1, "forced": 1}]
    bands = group(items)
    assert sum(len(b["entries"]) for b in bands) == len(items)
    by = {b["key"]: [i["score"] for i in b["entries"]] for b in bands}
    assert by["must"] == [8, 9, 10, 1] and by["relevant"] == [6, 7] and by["glance"] == [4, 5] and by["rest"] == [0, 1, 2, 3]


def test_tex_turns_arxiv_math_into_text():
    from core.web.filters import tex
    assert str(tex("$\\mathbb{Z}_2$ gauge and the $\\pm J$ model", "arxiv")) == "ℤ<sub>2</sub> gauge and the ±J model"
    assert str(tex("Parametric $\\mathrm{CZ}$ Gates", "arxiv")) == "Parametric CZ Gates"
    assert str(tex("Cl$_{4-x}$ and T$_1$ > 1 ms", "arxiv")) == "Cl<sub>4−x</sub> and T<sub>1</sub> &gt; 1 ms"
    assert str(tex('Schr\\"odinger cats', "arxiv")) == "Schrödinger cats"
    assert str(tex("<script>$x$", "arxiv")).startswith("&lt;script&gt;")            # escaped before any tags are added
    assert tex("Valued at $1.1T and $2B", "rss") == "Valued at $1.1T and $2B"       # dollars outside arXiv stay money


def test_hist_counts_items_per_score():
    from core.web.filters import hist
    h = hist([{"score": 1}, {"score": 1}, {"score": 9}, {"score": 12}])
    assert [b["n"] for b in h] == [0, 2] + [0] * 7 + [1, 1] and h[1]["h"] == 100 and h[9]["h"] == 50


def test_appearance_defaults_and_validation():
    from core.web.filters import appearance
    assert appearance(None) == {"style": "triage", "accent": "", "size": "m", "density": "regular", "theme": "auto", "icon": "", "font": "", "scene": "", "bubble": ""}
    assert appearance({"style": "triage", "accent": "teal", "size": "xl", "theme": "dark"})["style"] == "triage"
    assert appearance({"style": "neon", "accent": "pink", "size": 3})["style"] == "triage"
    assert appearance({"style": "swiss"})["style"] == "swiss"
    assert appearance({"accent": "pink"})["accent"] == ""
    assert appearance({"scene": "gallery-v1"})["scene"] == "gallery-v1" and appearance({"scene": "nope"})["scene"] == ""  # archived scenes stay choosable
    assert appearance({"bubble": "paper"})["bubble"] == "paper" and appearance({"bubble": "neon"})["bubble"] == ""  # the owl's bubble colour


def test_shorttags_fit_beside_the_authors():
    from core.web.filters import shorttags

    def short(tags):
        return [t["short"] for t in shorttags(tags)]
    assert short(["Readout, control & packaging", "Qubits & devices"]) == ["Readout", "Qubits"]
    assert short(["Other"]) == [] and short(["Other", "Error correction"]) == ["QEC"]
    assert short(["Quantum science", "Algorithms & applications", "AI & agents"]) == ["Quantum", "Algorithms", "AI"]
    assert sum(len(t) for t in short(["Architecture & tools", "Algorithms & applications", "Phononics & photonics"])) <= 24
    assert shorttags(["Materials & loss"])[0]["full"] == "Materials & loss"


def _rss(feed, kind=None, score=7, n=1):
    it = {"id": n, "source": "rss", "score": score, "forced": 0, "title": f"t{n}", "extra": {"feed": feed}}
    if kind:
        it["extra"]["kind"] = kind
    return it


def test_tab_of_routes_research_news_and_markets():
    from core.web.build import tab_of

    kinds = {"PRX Quantum": "research", "WSJ Markets": "markets", "Simon Willison": "news"}
    assert tab_of({"source": "arxiv", "extra": {}}, kinds) == "research"
    assert tab_of(_rss("PRX Quantum"), kinds) == "research"
    assert tab_of(_rss("WSJ Markets"), kinds) == "markets"
    assert tab_of(_rss("Simon Willison"), kinds) == "news"
    assert tab_of({"source": "hn", "extra": {}}, kinds) == "news"
    assert tab_of(_rss("Never heard of it"), kinds) == "news"       # unknown feed falls back to news


def test_live_config_beats_the_kind_stamped_at_fetch_time():
    """Re-kinding a feed moves the items it already fetched; a removed feed keeps its stamp."""
    from core.web.build import tab_of

    assert tab_of(_rss("WSJ Markets", kind="news"), {"WSJ Markets": "markets"}) == "markets"
    assert tab_of(_rss("Deleted Feed", kind="research"), {}) == "research"


def test_sections_carry_their_own_picks_and_glance_so_nothing_is_pooled(tmp_path, monkeypatch):
    """Home's top list and the email read per section; an item belongs to exactly one."""
    import sqlite3

    from core import db, sources_cfg
    from core.web.build import context, days

    feeds = tmp_path / "feeds.yaml"
    feeds.write_text("rss:\n- {name: WSJ Markets, url: 'https://w.test/f', kind: markets}\n"
                     "- {name: Simon Willison, url: 'https://s.test/f', kind: news}\n")
    monkeypatch.setattr(sources_cfg, "FEEDS", feeds)
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    db.init(conn)
    conn.execute("INSERT INTO runs(id, app, kind, status) VALUES (1, 'digest', 'daily', 'ok')")
    rows = [("arxiv", "a1", "A paper on fluxonium coherence", 9),
            ("rss", "m1", "Consumer prices rose 0.4% in October", 8),
            ("rss", "n1", "Some unrelated technology blog post", 5)]
    for n, (src, ext, title, score) in enumerate(rows, start=1):
        raw = '{"extra": {"feed": "WSJ Markets"}}' if ext.startswith("m") else '{"extra": {"feed": "Simon Willison"}}'
        conn.execute("INSERT INTO items(id, app, source, external_id, url, title, content_hash, raw, published_at)"
                     " VALUES (?,'digest',?,?,?,?,?,?, '2026-11-12T00:00:00Z')",
                     (n, src, ext, f"https://e.test/{ext}", title, ext, raw))
        conn.execute("INSERT INTO scores(item_id, run_id, score, model, prompt_version) VALUES (?,1,?,'m','v')", (n, score))
    conn.commit()
    ctx = context(conn, days(conn)[0], days(conn))
    secs = ctx["sections"]
    assert [i["title"] for i in secs["research"]["picks"]] == ["A paper on fluxonium coherence"]
    assert [i["title"] for i in secs["markets"]["picks"]] == ["Consumer prices rose 0.4% in October"]
    assert secs["news"]["picks"] == [] and [i["id"] for i in secs["news"]["glance"]] == [3]
    ids = [i["id"] for k in ctx["section_order"] for i in secs[k]["entries"]]
    assert sorted(ids) == [1, 2, 3] and len(ids) == len(set(ids))   # every item in exactly one section
