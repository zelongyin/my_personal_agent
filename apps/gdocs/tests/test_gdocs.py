"""The SOP piece. The document here is synthetic: the owner's own doc is never a fixture, and no test may make
a connector run, so `core.connector.read` is always faked."""
from __future__ import annotations

import io
import json

import pytest

from apps.gdocs import build as gb
from apps.gdocs import copy as gcopy
from apps.gdocs import gdoc
from core.connector import ConnectorError

DOC_ID = "1zYGvxVIlnCicO14t1cjwlPgEpWlPldTLMRMfBA8I"


# --- a small document, built the way the Docs API serves one -------------------------------------------------

def run(text, link=None, bold=False):
    st = {}
    if bold:
        st["bold"] = True
    if link:
        st["link"] = {"url": link}
    return {"textRun": {"content": text, "textStyle": st}}


def para(*elements, style="NORMAL_TEXT", hid=None, bullet=None, ids=None):
    p = {"elements": list(elements), "paragraphStyle": {"namedStyleType": style}}
    if hid:
        p["paragraphStyle"]["headingId"] = hid
    if bullet:
        p["bullet"] = bullet
    if ids:
        p["positionedObjectIds"] = list(ids)
    return {"paragraph": p}


def head(text, level, hid):
    return para(run(text), style=f"HEADING_{level}", hid=hid)


def doc(body, inline_objects=None, lists=None, positioned=None, title="Lab Book", doc_id=DOC_ID):
    return {"documentId": doc_id, "revisionId": "r1", "title": title,
            "tabs": [{"documentTab": {"body": {"content": body}, "inlineObjects": inline_objects or {},
                                      "positionedObjects": positioned or {}, "lists": lists or {}}}]}


def image_obj(oid, uri="https://lh3.googleusercontent.com/x", positioned=False):
    props = {"embeddedObject": {"imageProperties": {"contentUri": uri},
                                "size": {"width": {"magnitude": 200}, "height": {"magnitude": 100}}}}
    return {oid: {"objectId": oid, ("positionedObjectProperties" if positioned else "inlineObjectProperties"): props}}


SMALL = doc([
    para(run("My Lab Book"), style="TITLE"),
    head("Table of Contents", 1, "h.toc"), para(run("1. Etching")),
    head("Etching", 1, "h.etch"),
    para(run("Two tools live here.")),
    head("Ox-gen", 2, "h.oxgen"),
    para(run("Log in"), run(" first", bold=True)),
    para(run("step one"), bullet={"listId": "L1", "nestingLevel": 0}),
    para(run("step two"), bullet={"listId": "L1", "nestingLevel": 0}),
    para(run("a detail"), bullet={"listId": "L2", "nestingLevel": 1}),
    head("Ion Mill", 2, "h.ionmill"),
    para(run("See the etcher", link="#heading=h.oxgen")),
    para(run("The course", link="https://example.org/course")),
], lists={"L1": {"listProperties": {"nestingLevels": [{"glyphType": "DECIMAL"}, {"glyphSymbol": "-"}]}},
          "L2": {"listProperties": {"nestingLevels": [{"glyphSymbol": "-"}, {"glyphSymbol": "-"}]}}})


# --- the document's own structure becomes the navigation ------------------------------------------------------

def test_headings_become_sections_and_tool_pages():
    out = gdoc.convert(SMALL)
    assert [s["title"] for s in out["sections"]] == ["Etching"]      # the doc's own contents page is dropped
    assert [p["slug"] for p in out["sections"][0]["parts"]] == ["ox-gen", "ion-mill"]
    assert out["n_parts"] == 2 and out["title"] == "Lab Book"
    assert "Two tools live here" in out["sections"][0]["intro"]      # text before the first tool is the section's


def test_two_tools_with_the_same_name_get_their_own_page():
    out = gdoc.convert(doc([head("A", 1, "h.a"), head("KJL", 2, "h.1"), head("KJL", 2, "h.2")]))
    assert [p["slug"] for p in out["sections"][0]["parts"]] == ["kjl", "kjl-2"]


def test_prose_with_no_headings_is_one_page_not_none():
    """It used to convert to nothing, which lost the owner's run sheet entirely (2026-12-11)."""
    out = gdoc.convert(doc([para(run("just prose"))], title="Notes"))
    assert out["n_parts"] == 1 and "just prose" in out["sections"][0]["parts"][0]["html"]


# --- the document is data, never markup -----------------------------------------------------------------------

def test_the_documents_text_is_escaped_and_never_becomes_html():
    out = gdoc.convert(doc([head("A", 1, "h.a"), head("T", 2, "h.t"),
                            para(run("<script>alert(1)</script> & <b>no</b>"))]))
    html = out["sections"][0]["parts"][0]["html"]
    assert "<script>" not in html and "<b>no</b>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; &lt;b&gt;no&lt;/b&gt;" in html


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,<script>", "vbscript:x", "file:///etc/passwd"])
def test_only_http_links_are_written(url):
    out = gdoc.convert(doc([head("A", 1, "h.a"), head("T", 2, "h.t"), para(run("tap", link=url))]))
    html = out["sections"][0]["parts"][0]["html"]
    assert "<a" not in html and "tap" in html          # the text stays, the link does not


def test_a_link_out_opens_in_a_new_tab_and_cannot_reach_back():
    out = gdoc.convert(SMALL)
    html = out["sections"][0]["parts"][1]["html"]
    assert 'href="https://example.org/course"' in html and 'rel="noopener noreferrer"' in html


def test_a_link_to_another_part_of_the_document_goes_to_that_part_s_page():
    html = gdoc.convert(SMALL)["sections"][0]["parts"][1]["html"]
    assert 'href="sop-ox-gen.html"' in html


def test_a_heading_link_into_a_different_google_doc_stays_a_link_out():
    """Heading ids are not unique across documents: h.gjdgxs is the first heading of almost every doc."""
    other = "https://docs.google.com/document/d/SOMEONEELSE/edit#heading=h.oxgen"
    html = gdoc.convert(doc([head("A", 1, "h.a"), head("Ox-gen", 2, "h.oxgen"),
                             para(run("there", link=other))]))["sections"][0]["parts"][0]["html"]
    assert "SOMEONEELSE" in html and "sop-" not in html


# --- lists, tables and pictures ---------------------------------------------------------------------------------

def test_a_numbered_list_is_ordered_and_a_bulleted_one_is_not():
    html = gdoc.convert(SMALL)["sections"][0]["parts"][0]["html"]
    assert html.count("<ol>") == 1 and html.count("</ol>") == 1
    assert "<li>step one</li>" in html and "<ul>" in html        # the nested level uses a glyph, so it is a ul
    assert html.index("<ol>") < html.index("<ul>") < html.index("</ol>")


def test_a_table_scrolls_inside_its_own_box():
    cell = {"content": [para(run("1.2 Pa"))]}
    body = [head("A", 1, "h.a"), head("T", 2, "h.t"),
            {"table": {"rows": 1, "columns": 2, "tableRows": [{"tableCells": [cell, cell]}]}}]
    html = gdoc.convert(doc(body))["sections"][0]["parts"][0]["html"]
    assert html.startswith('<div class="sop-tw"><table>') and html.count("<td>") == 2


def test_a_picture_the_copy_kept_is_shown_and_one_it_did_not_is_left_out():
    body = [head("A", 1, "h.a"), head("T", 2, "h.t"),
            para({"inlineObjectElement": {"inlineObjectId": "kix.1"}}),
            para({"inlineObjectElement": {"inlineObjectId": "kix.2"}})]
    html = gdoc.convert(doc(body, inline_objects={**image_obj("kix.1"), **image_obj("kix.2")}),
                        images={"kix.1": "kix.1.jpg"})["sections"][0]["parts"][0]["html"]
    assert 'src="img/kix.1.jpg"' in html and "kix.2" not in html   # an expiring contentUri is never linked


def test_a_floating_picture_anchored_to_a_paragraph_is_shown_too():
    body = [head("A", 1, "h.a"), head("T", 2, "h.t"), para(run("see below"), ids=["kix.9"])]
    html = gdoc.convert(doc(body, positioned=image_obj("kix.9", positioned=True)),
                        images={"kix.9": "kix.9.png"})["sections"][0]["parts"][0]["html"]
    assert 'src="img/kix.9.png"' in html


# --- what changed, and when ---------------------------------------------------------------------------------------

def test_the_first_copy_is_a_baseline_and_dates_nothing():
    """It has nothing to compare against, so "changed today" would be true of every tool at once."""
    first = gdoc.convert(SMALL, today="2026-01-01")
    parts = [p for s in first["sections"] for p in s["parts"]]
    assert [p["changed_on"] for p in parts] == ["", ""] and not any(p["is_new"] for p in parts)


def test_a_part_keeps_its_date_until_its_text_moves():
    first = gdoc.convert(SMALL, today="2026-01-01")
    was = {p["slug"]: p for s in first["sections"] for p in s["parts"]}
    same = gdoc.convert(SMALL, was=was, today="2026-06-30")
    assert [p["changed_on"] for s in same["sections"] for p in s["parts"]] == ["", ""]   # still untouched

    edited = json.loads(json.dumps(SMALL))
    edited["tabs"][0]["documentTab"]["body"]["content"][6]["paragraph"]["elements"][0]["textRun"]["content"] = "step uno"
    after = {p["slug"]: p["changed_on"] for s in gdoc.convert(edited, was=was, today="2026-06-30")["sections"]
             for p in s["parts"]}
    assert after == {"ox-gen": "2026-06-30", "ion-mill": ""}             # only the part that moved

    was2 = {"ox-gen": {"sha": "x", "changed_on": "2026-06-30"}, "ion-mill": {"sha": "y", "changed_on": ""}}
    again = gdoc.convert(edited, was=was2, today="2026-07-01")
    assert [p["changed_on"] for s in again["sections"] for p in s["parts"]] == ["2026-07-01", "2026-07-01"]


def test_a_tool_added_after_the_baseline_is_dated_the_day_it_appears():
    was = {"ox-gen": {"sha": "x", "changed_on": ""}, "ion-mill": {"sha": "y", "changed_on": ""}}
    grown = json.loads(json.dumps(SMALL))
    grown["tabs"][0]["documentTab"]["body"]["content"].append(head("Plassys", 2, "h.plassys"))
    parts = {p["slug"]: p for s in gdoc.convert(grown, was=was, today="2026-06-30")["sections"] for p in s["parts"]}
    assert parts["plassys"]["changed_on"] == "2026-06-30" and parts["plassys"]["is_new"]


# --- the copy is checked before it is kept ---------------------------------------------------------------------------

class FakeRead:
    def __init__(self, payloads, denied=(), calls=("read_doc",)):
        self.payloads, self.denied, self.calls = payloads, list(denied), list(calls)
        self.answer, self.cost_usd, self.tokens_in, self.tokens_out = "done", 0.002, 100, 5


def reader_for(document, tool=gcopy.READ_DOC):
    def _read(question, tools):
        assert tools and all(t.startswith("mcp__claude_ai_") for t in tools)
        return FakeRead([{"tool": tool, "input": {}, "text": json.dumps({"content": document})}])
    return _read


LIMITS = {"min_bytes": 10, "max_bytes": 1_000_000, "max_image_bytes": 1000, "image_width": 100}


def cfg_for(**kw):
    return {"slug": "sop", "title": "Lab Book", "document_id": DOC_ID, **kw}


def test_the_question_names_the_stored_id_and_asks_for_one_read():
    q, tools = gcopy.question(cfg_for())
    assert DOC_ID in q and tools == [gcopy.READ_DOC]
    q2, tools2 = gcopy.question({"slug": "sop", "title": "Lab Book"})
    assert "Lab Book" in q2 and tools2 == [gcopy.SEARCH, gcopy.READ_DOC]


@pytest.mark.parametrize("bad", ["../../etc/passwd", "short", "has spaces in it ok", "a" * 200])
def test_a_document_id_that_is_not_one_never_reaches_the_question(bad):
    with pytest.raises(gcopy.CopyError):
        gcopy.question(cfg_for(document_id=bad))


def test_a_copy_of_the_wrong_document_is_refused(tmp_path):
    other = doc([head("A", 1, "h.a")], title="Someone Else's Doc")
    with pytest.raises(gcopy.CopyError, match="titled"):
        gcopy.once(cfg_for(), LIMITS, root=tmp_path, reader=reader_for(other))
    assert not (tmp_path / "sop" / "copy.json").exists()


def test_a_document_that_came_back_empty_is_refused(tmp_path):
    with pytest.raises(gcopy.CopyError):
        gcopy.once(cfg_for(), LIMITS, root=tmp_path, reader=reader_for(doc([])))


def test_a_run_that_was_refused_a_tool_is_not_treated_as_a_copy(tmp_path):
    def denied(q, t):
        return FakeRead([], denied=["mcp__claude_ai_Google_Docs__read_doc"])
    with pytest.raises(gcopy.CopyError, match="refused"):
        gcopy.once(cfg_for(), LIMITS, root=tmp_path, reader=denied)


def test_a_connector_that_could_not_run_is_a_copy_error_not_a_crash(tmp_path):
    def broke(q, t):
        raise ConnectorError("no connector folder")
    with pytest.raises(gcopy.CopyError, match="no connector folder"):
        gcopy.once(cfg_for(), LIMITS, root=tmp_path, reader=broke)


def test_a_good_copy_is_written_whole_with_its_cost_and_its_origin(tmp_path):
    meta = gcopy.once(cfg_for(), LIMITS, root=tmp_path, reader=reader_for(SMALL))
    assert meta["title"] == "Lab Book" and meta["cost_usd"] == 0.002
    assert meta["source"]["origin"] == "outside"                   # rule 8: the label travels with the content
    assert json.loads((tmp_path / "sop" / "doc.json").read_text())["content"]["documentId"] == DOC_ID


# --- pictures are what their bytes say they are ----------------------------------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


class FakeHTTP:
    def __init__(self, by_url):
        self.by_url, self.asked = by_url, []

    def get(self, url):
        self.asked.append(url)
        return self

    def raise_for_status(self):
        return None

    @property
    def content(self):
        return self.by_url[self.asked[-1]]


def test_an_svg_the_document_carries_never_reaches_the_page(tmp_path):
    http = FakeHTTP({"https://a/1": PNG, "https://a/2": SVG})
    kept, skipped = gcopy.fetch_images({"kix.1": "https://a/1", "kix.2": "https://a/2"}, tmp_path, LIMITS, client=http)
    assert kept == {"kix.1": "kix.1.png"} and "not a picture" in skipped[0]


def test_a_picture_over_the_limit_is_skipped(tmp_path):
    http = FakeHTTP({"https://a/1": PNG + b"0" * 2000})
    kept, skipped = gcopy.fetch_images({"kix.1": "https://a/1"}, tmp_path, LIMITS, client=http)
    assert kept == {} and "bytes" in skipped[0]


def test_a_picture_already_on_disk_is_not_fetched_again(tmp_path):
    (tmp_path / "kix.1.png").write_bytes(PNG)
    http = FakeHTTP({})
    kept, _ = gcopy.fetch_images({"kix.1": "https://a/1"}, tmp_path, LIMITS, have={"kix.1": "kix.1.png"}, client=http)
    assert kept == {"kix.1": "kix.1.png"} and http.asked == []     # a contentUri is only good for half an hour


def test_a_picture_served_over_plain_http_is_not_fetched(tmp_path):
    http = FakeHTTP({})
    kept, skipped = gcopy.fetch_images({"kix.1": "http://a/1"}, tmp_path, LIMITS, client=http)
    assert kept == {} and "https" in skipped[0] and http.asked == []


@pytest.mark.parametrize("blob,want", [(PNG, "png"), (b"\xff\xd8\xff\xe0z", "jpg"), (b"GIF89a!", "gif"),
                                       (b"RIFF1234WEBPVP8 ", "webp"), (SVG, ""), (b"", "")])
def test_what_a_picture_is_comes_from_its_bytes(blob, want):
    assert gcopy.kind(blob) == want


# --- the pages ---------------------------------------------------------------------------------------------------

def write_copy(tmp_path, document=SMALL, **meta):
    d = tmp_path / "sop"
    d.mkdir(parents=True, exist_ok=True)
    (d / "doc.json").write_text(json.dumps({"content": document}))
    (d / "copy.json").write_text(json.dumps({"title": document["title"], "documentId": document["documentId"],
                                             "copied_at": "2026-12-04T09:00:00-08:00", "images": {}, **meta}))
    return d


def build_site(tmp_path, cfg_text=None):
    cfg = tmp_path / "gdocs.yaml"
    cfg.write_text(cfg_text or (
        f"docs:\n  - slug: sop\n    title: Lab Book\n    document_id: {DOC_ID}\n    show: lab\n"
        f"    label: SOP\n    heading: Lab Book\nlimits: {{}}\n"))
    gb.build(None, site_root=tmp_path / "site", log=lambda *_: None, cfg_path=cfg, data_root=tmp_path)
    return tmp_path / "site" / "private"


def test_the_index_lists_every_tool_and_each_one_gets_its_own_page(tmp_path):
    write_copy(tmp_path)
    priv = build_site(tmp_path)
    index = (priv / "sop.html").read_text()
    assert "Etching" in index and 'href="sop-ox-gen.html"' in index and 'href="sop-ion-mill.html"' in index
    assert "Copied" in index and f"docs.google.com/document/d/{DOC_ID}/edit" in index
    assert (priv / "sop-ox-gen.html").is_file() and (priv / "sop-ion-mill.html").is_file()


def test_a_tool_page_has_its_section_its_neighbours_and_an_edit_link_for_that_part(tmp_path):
    write_copy(tmp_path)
    page = (build_site(tmp_path) / "sop-ox-gen.html").read_text()
    assert "Etching" in page and "Ion Mill" in page                       # the crumb and the next tool
    assert f"{DOC_ID}/edit#heading=h.oxgen" in page                       # this part, not the top of the doc
    assert 'href="sop.html"' in page


def test_the_recipes_for_a_tool_are_listed_on_its_page(tmp_path):
    write_copy(tmp_path)
    rdir = tmp_path / "recipes"
    rdir.mkdir()
    (rdir / "oxgen-etch.yaml").write_text("title: Ox-gen etch\nsummary: O2 descum\nsop: Ox-gen\ntool: ICP300 #1\n")
    (rdir / "other.yaml").write_text("title: Something else\ntool: A different machine\n")
    rs = gb.recipes(rdir)
    assert len(rs) == 2
    parts = {"ox gen": {}}
    gb.match(parts, rs)
    assert [r["title"] for r in parts["ox gen"]["recipes"]] == ["Ox-gen etch"]


def test_a_page_built_before_the_first_copy_says_so_rather_than_failing(tmp_path):
    priv = build_site(tmp_path)
    assert "No copy of the document yet" in (priv / "sop.html").read_text()


def test_a_failed_copy_leaves_the_last_one_up_and_says_why(tmp_path):
    write_copy(tmp_path, failed="the document is titled 'Draft', not 'Lab Book'",
               failed_at="2026-12-04T10:00:00-08:00")
    index = (build_site(tmp_path) / "sop.html").read_text()
    assert "The last copy failed" in index and "not &#39;Lab Book&#39;" in index
    assert 'href="sop-ox-gen.html"' in index          # yesterday's SOP beats half of today's


def test_the_search_index_in_the_page_cannot_close_the_script_tag(tmp_path):
    nasty = json.loads(json.dumps(SMALL))
    nasty["tabs"][0]["documentTab"]["body"]["content"].append(
        para(run("</script><script>alert(1)</script>"), style="HEADING_2", hid="h.x"))
    write_copy(tmp_path, document=nasty)
    index = (build_site(tmp_path) / "sop.html").read_text()
    block = index.split('id="sop-index"')[1]
    # the parser ends a script element at the first "</script", wherever it sits, so none may survive the escape
    assert "</script" not in block.split(">", 1)[1].split("</script>")[0]
    assert "<\\/script>" in block and json.loads(block.split(">", 1)[1].split("</script>")[0])


def test_no_dots_and_no_changed_date_on_the_first_copy(tmp_path):
    """The live first copy marked all 28 tools as changed; a baseline must mark none (architect, 2026-12-04)."""
    write_copy(tmp_path)
    priv = build_site(tmp_path)
    assert 'class="chg"' not in (priv / "sop.html").read_text()
    assert "Changed" not in (priv / "sop-ox-gen.html").read_text()
    # once a baseline exists, a part whose hash differs is dated and wears a dot
    write_copy(tmp_path, parts={"ox-gen": {"sha": "old", "changed_on": ""},
                                "ion-mill": {"sha": "old", "changed_on": ""}})
    priv = build_site(tmp_path)
    assert priv.joinpath("sop.html").read_text().count('class="chg"') == 2
    assert "Changed" in (priv / "sop-ox-gen.html").read_text()


def test_text_inside_a_table_is_hashed_and_searchable():
    """Three of the SOP's tools keep their whole procedure in a table; paragraphs alone did not see them."""
    cell = {"content": [para(run("ICP 500 W"))]}
    body = [head("A", 1, "h.a"), head("T", 2, "h.t"),
            {"table": {"rows": 1, "columns": 1, "tableRows": [{"tableCells": [cell]}]}}]
    part = gdoc.convert(doc(body))["sections"][0]["parts"][0]
    assert "ICP 500 W" in part["text"] and part["sha"] != gdoc.digest("")


def test_a_part_that_is_only_a_photograph_changes_when_the_photograph_does():
    def with_image(oid):
        body = [head("A", 1, "h.a"), head("T", 2, "h.t"),
                para({"inlineObjectElement": {"inlineObjectId": oid}})]
        return gdoc.convert(doc(body, inline_objects=image_obj(oid)))["sections"][0]["parts"][0]["sha"]
    assert with_image("kix.1") != with_image("kix.2") != gdoc.digest("")


def test_a_tool_with_nothing_under_it_yet_hashes_to_nothing():
    part = gdoc.convert(doc([head("A", 1, "h.a"), head("Beamer", 2, "h.b")]))["sections"][0]["parts"][0]
    assert part["html"] == "" and part["sha"] == gdoc.digest("")


# --- the symbols ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name,want", [
    ("Raith EBPG", "e-beam"), ("Beamer", "monitor"), ("Heidelberg MLA", "laser"),
    ("KOH", "beaker-hazard"), ("Piranha (not polished)", "beaker-hazard"), ("Wbflexcorr2", "beaker"),
    ("SNSF Spinning", "spinner"), ("Liftoff & Strip Resist", "peel"), ("Sonication", "waves"),
    ("Lesker 03", "evaporator"), ("KJL2 (not polished)", "evaporator"), ("Plassys", "evaporator-tilt"),
    ("Ox-gen", "plasma"), ("Oxford RIE", "plasma"), ("FCR Asher", "plasma"), ("Ion Mill", "ion-beam"),
    ("Nova SEM", "sem"), ("Micromanipulator 6000", "probe"), ("Filmetrics", "thin-film"),
    ("Dektak", "stylus"), ("Samco UV Ozone", "uv-lamp"), ("DISCO Wafer Saw", "saw"),
    ("Wire Bonder", "bond"), ("PCB", "pcb"),
])
def test_a_tool_gets_its_own_symbol_from_its_name(name, want):
    from apps.gdocs import icons
    assert icons.for_tool(name, "Etching") == want


def test_a_tool_we_do_not_know_falls_back_to_its_section():
    """So a tool the owner adds to the document next month needs no config."""
    from apps.gdocs import icons
    assert icons.for_tool("Some New Furnace", "Deposition") == "layers-down"
    assert icons.for_tool("Anything", "Wet Benches") == "beaker"
    assert icons.for_tool("Anything", "A Section Nobody Has Taught Us") == "book"


def test_the_hyphen_in_ox_gen_does_not_hide_it():
    from apps.gdocs import icons
    assert icons.for_tool("Ox-gen", "") == icons.for_tool("ox gen", "") == icons.for_tool("OX_GEN", "") == "plasma"


def test_every_symbol_is_inline_svg_with_nothing_loaded_from_outside():
    from apps.gdocs import icons
    for key in icons.PATHS:
        out = icons.svg(key)
        assert out.startswith("<svg") and 'viewBox="0 0 24 24"' in out
        assert "http" not in out and "<image" not in out and "url(" not in out
    assert icons.svg("not-an-icon") == ""         # an unknown key draws nothing, not a broken box


def test_a_ninth_section_gets_no_hue_rather_than_reusing_the_first():
    from apps.gdocs import icons
    assert icons.hue(0) and icons.hue(7) and icons.hue(8) == "" and icons.hue(-1) == ""


@pytest.mark.parametrize("look,marker", [("off", None), ("line", "<svg"), ("colour", "<svg")])
def test_the_contents_look_is_one_config_key(tmp_path, look, marker):
    write_copy(tmp_path)
    cfg = (f"docs:\n  - slug: sop\n    title: Lab Book\n    document_id: {DOC_ID}\n    show: lab\n"
           f"    label: SOP\n    heading: Lab Book\n    index_icons: {look}\nlimits: {{}}\n")
    page = (build_site(tmp_path, cfg) / "sop.html").read_text()
    assert f'data-icons="{look}"' in page
    assert ('class="sy"' in page) == (look != "off")
    if marker:
        assert marker in page


# --- code blocks ----------------------------------------------------------------------------------------------

MARK = gdoc.CODE_MARK


def mono(text):
    return {"textRun": {"content": text, "textStyle": {"weightedFontFamily": {"fontFamily": "Roboto Mono"}}}}


def code_doc(*paras):
    return doc([head("A", 1, "h.a"), head("T", 2, "h.t"), *paras])


def part_of(document):
    return gdoc.convert(document)["sections"][0]["parts"][0]


def test_a_code_block_is_one_block_with_its_line_breaks_and_tabs():
    part = part_of(code_doc(
        para(mono(MARK + "Settings\n")),
        para(mono("Key\t= 7\n")),
        para(mono("Other\t= 8\n")),
        para(mono(MARK + "\n")),
    ))
    assert part["html"] == '<pre class="sop-code">Settings\nKey\t= 7\nOther\t= 8</pre>'


def test_the_marker_never_reaches_the_page_the_text_or_the_search_index():
    """It drew as a stacked-lines glyph on the owner's phone, before the first line and alone at the end."""
    part = part_of(code_doc(para(mono(MARK + "Settings\n")), para(mono("Key\t= 7\n")), para(mono(MARK + "\n"))))
    assert MARK not in part["html"] and MARK not in part["text"] and MARK not in part["title"]


def test_an_indented_line_keeps_its_indent():
    part = part_of(code_doc(
        para(mono(MARK + "A\n")),
        {"paragraph": {"elements": [mono("JOB setting\n")],
                       "paragraphStyle": {"namedStyleType": "NORMAL_TEXT",
                                          "indentStart": {"magnitude": 36, "unit": "PT"}}}},
        para(mono(MARK + "\n")),
    ))
    assert 'padding-inline-start:3.00em">JOB setting</span>' in part["html"]


def test_an_opener_with_no_closer_still_renders_as_a_block():
    part = part_of(code_doc(para(mono(MARK + "Settings\n")), para(mono("Key\t= 7\n"))))
    assert part["html"].startswith('<pre class="sop-code">Settings') and part["html"].endswith("</pre>")
    assert MARK not in part["html"]


def test_a_block_that_opens_with_the_marker_alone_starts_on_the_next_line():
    part = part_of(code_doc(para(mono(MARK + "\n")), para(mono("Key\t= 7\n")), para(mono(MARK + "\n"))))
    assert part["html"] == '<pre class="sop-code">Key\t= 7</pre>'


def test_a_code_block_inside_a_table_cell_is_a_block_there_too():
    cell = {"content": [para(mono(MARK + "Settings\n")), para(mono("Key\t= 7\n")), para(mono(MARK + "\n"))]}
    body = [head("A", 1, "h.a"), head("T", 2, "h.t"),
            {"table": {"rows": 1, "columns": 1, "tableRows": [{"tableCells": [cell]}]}}]
    html = gdoc.convert(doc(body))["sections"][0]["parts"][0]["html"]
    assert '<td><pre class="sop-code">Settings\nKey\t= 7</pre></td>' in html


def test_code_is_escaped_and_never_becomes_markup_or_a_link():
    part = part_of(code_doc(
        para(mono(MARK + "<script>alert(1)</script>\n")),
        {"textRun": None} if False else para({"textRun": {"content": "http://example.org\n",
                                                          "textStyle": {"link": {"url": "http://example.org"}}}}),
        para(mono(MARK + "\n")),
    ))
    assert "&lt;script&gt;" in part["html"] and "<script>" not in part["html"] and "<a " not in part["html"]


def test_ordinary_paragraphs_around_a_block_are_untouched():
    part = part_of(code_doc(
        para(run("before")),
        para(mono(MARK + "Key\t= 7\n")), para(mono(MARK + "\n")),
        para(run("after")),
    ))
    assert part["html"] == '<p>before</p><pre class="sop-code">Key\t= 7</pre><p>after</p>'


def test_the_block_reaches_the_page(tmp_path):
    write_copy(tmp_path, document=code_doc(para(mono(MARK + "Key\t= 7\n")), para(mono(MARK + "\n"))))
    page = (build_site(tmp_path) / "sop-t.html").read_text()
    assert '<pre class="sop-code">' in page and MARK not in page


def test_the_edit_link_is_an_icon_in_the_corner_not_a_sentence_on_every_page(tmp_path):
    """It read the same on all 28 pages and pushed the procedure a line down (owner, 2026-12-07)."""
    write_copy(tmp_path)
    page = (build_site(tmp_path) / "sop-ox-gen.html").read_text()
    at = page.index('class="sop-crumb"')
    bar = page[at:page.index("</nav>", at)]
    assert 'class="sop-edit"' in bar and "<svg" in bar          # in the top bar, as a symbol
    assert f"{DOC_ID}/edit#heading=h.oxgen" in bar              # still this part, not the top of the doc
    assert page.count("Edit this part in Google Docs") == 2     # the title and the screen-reader label only
    assert "<p class=\"sub\">" not in page                      # nothing is dated, so no empty line


# --- shrinking what is already on disk -------------------------------------------------------------------------

def photo_bytes(w, h, fmt="PNG", mode="RGB", seed=1):
    """A picture with more distinct colours than any screenshot has, so it reads as a photograph."""
    import random

    from PIL import Image
    rnd = random.Random(seed)
    bands = 4 if mode == "RGBA" else 3
    im = Image.frombytes(mode, (w, h), bytes(rnd.randrange(256) for _ in range(w * h * bands)))
    buf = io.BytesIO()
    im.save(buf, fmt)
    return buf.getvalue()


def test_a_wide_picture_already_on_disk_is_resized(tmp_path):
    f = tmp_path / "kix.1.jpg"
    f.write_bytes(photo_bytes(2048, 1536, "JPEG"))
    was = f.stat().st_size
    n, before, after, renamed = gcopy.shrink_on_disk(tmp_path, {"image_width": 400})
    from PIL import Image
    assert n == 1 and renamed == {} and after < before == was
    assert Image.open(f).width == 400


def test_running_the_shrink_again_does_nothing(tmp_path):
    (tmp_path / "kix.1.jpg").write_bytes(photo_bytes(2048, 1536, "JPEG"))
    gcopy.shrink_on_disk(tmp_path, {"image_width": 400})
    stable = {p.name: p.stat().st_size for p in tmp_path.iterdir()}
    n, before, after, renamed = gcopy.shrink_on_disk(tmp_path, {"image_width": 400})
    assert n == 0 and renamed == {} and before == after
    assert {p.name: p.stat().st_size for p in tmp_path.iterdir()} == stable


def test_a_photograph_saved_as_png_becomes_a_jpeg(tmp_path):
    """Three of the SOP's pictures were photographs in a PNG, which cost about ten times what JPEG does."""
    f = tmp_path / "kix.1.png"
    f.write_bytes(photo_bytes(900, 1200, "PNG"))
    n, before, after, renamed = gcopy.shrink_on_disk(tmp_path, {"image_width": 1400})
    assert renamed == {"kix.1.png": "kix.1.jpg"} and not f.exists()
    assert (tmp_path / "kix.1.jpg").is_file() and after < before and n == 1


def test_a_picture_with_transparency_stays_a_png(tmp_path):
    f = tmp_path / "kix.1.png"
    f.write_bytes(photo_bytes(900, 1200, "PNG", mode="RGBA"))
    gcopy.shrink_on_disk(tmp_path, {"image_width": 1400})
    assert f.is_file() and not (tmp_path / "kix.1.jpg").exists()   # JPEG would paint the clear parts black


def test_a_screenshot_with_few_colours_stays_a_png(tmp_path):
    from PIL import Image
    im = Image.new("RGB", (900, 1200), (255, 255, 255))
    for y in range(0, 1200, 3):
        for x in range(900):
            im.putpixel((x, y), (0, 0, 0))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    (tmp_path / "kix.1.png").write_bytes(buf.getvalue())
    gcopy.shrink_on_disk(tmp_path, {"image_width": 1400})
    assert (tmp_path / "kix.1.png").is_file() and not (tmp_path / "kix.1.jpg").exists()


def test_a_renamed_picture_keeps_its_object_id_so_no_tool_is_marked_changed(tmp_path):
    from apps.gdocs import run as grun
    write_copy(tmp_path, images={"kix.1": "kix.1.png"})
    grun.rename_images("sop", {"kix.1.png": "kix.1.jpg"}, root=tmp_path)
    assert gcopy.last("sop", tmp_path)["images"] == {"kix.1": "kix.1.jpg"}


def test_the_site_follows_a_picture_that_changed_and_drops_one_that_went(tmp_path):
    body = [head("A", 1, "h.a"), head("T", 2, "h.t"), para({"inlineObjectElement": {"inlineObjectId": "kix.1"}})]
    write_copy(tmp_path, document=doc(body, inline_objects=image_obj("kix.1")), images={"kix.1": "kix.1.jpg"})
    pics = tmp_path / "sop" / "img"
    pics.mkdir(parents=True)
    (pics / "kix.1.jpg").write_bytes(b"\xff\xd8\xff" + b"a" * 2000)
    (pics / "gone.jpg").write_bytes(b"\xff\xd8\xff" + b"b" * 50)
    priv = build_site(tmp_path)
    assert (priv / "img" / "gone.jpg").is_file()
    (pics / "gone.jpg").unlink()                         # renamed by the shrink, or dropped from the document
    (pics / "kix.1.jpg").write_bytes(b"\xff\xd8\xff" + b"c" * 40)   # rewritten in place, under the same name
    priv = build_site(tmp_path)
    assert priv.joinpath("img", "kix.1.jpg").stat().st_size == 43   # the site followed it, not just filled a gap
    assert not (priv / "img" / "gone.jpg").exists()


def test_the_copy_records_which_suggestion_view_google_returned(tmp_path):
    """read_doc takes no view-mode parameter, so this is Google's default. Only SUGGESTIONS_INLINE returns
    indexes valid for a later batchUpdate, which suggesting an edit would need, so a change must be visible."""
    doc_with = {**SMALL, "suggestionsViewMode": "SUGGESTIONS_INLINE"}
    meta = gcopy.once(cfg_for(), LIMITS, root=tmp_path, reader=reader_for(doc_with))
    assert meta["suggestions_view"] == "SUGGESTIONS_INLINE"
    plain = gcopy.once(cfg_for(), LIMITS, root=tmp_path, reader=reader_for(SMALL))
    assert plain["suggestions_view"] == ""          # absent is recorded as absent, never guessed


def test_a_document_with_no_headings_becomes_one_page(tmp_path):
    """The owner's run sheet is a title, some paragraphs and two tables, without a single heading, and used
    to convert to nothing at all (2026-12-11)."""
    cell = {"content": [para(run("1.2 Pa"))]}
    body = [para(run("Circuit Fab Process"), style="TITLE"), para(run("Start with a clean wafer.")),
            {"table": {"rows": 1, "columns": 1, "tableRows": [{"tableCells": [cell]}]}}]
    out = gdoc.convert(doc(body, title="Circuit Fab Process"))
    assert out["n_parts"] == 1
    part = out["sections"][0]["parts"][0]
    assert part["title"] == "Circuit Fab Process" and part["slug"] == "circuit-fab-process"
    assert "Start with a clean wafer." in part["html"] and "1.2 Pa" in part["html"]
    assert "Circuit Fab Process" not in part["html"]        # the title is the page's, not its content


def test_a_part_keeps_the_clean_slug_when_its_section_shares_the_name():
    """Parts are the pages, so they take the plain name and the section takes the suffixed one."""
    out = gdoc.convert(doc([head("Etching", 1, "h.a"), head("Etching", 2, "h.b")]))
    assert out["sections"][0]["parts"][0]["slug"] == "etching"
    assert out["sections"][0]["slug"] == "etching-2"


def test_an_empty_document_still_makes_no_page():
    assert gdoc.convert(doc([]))["n_parts"] == 0


def test_one_document_does_not_delete_another_s_pictures(tmp_path):
    """They share one img folder, and pruning inside the per-document loop emptied it: every picture of every
    document but the last was deleted, and the site served 39 broken links (2026-12-11)."""
    body = [head("A", 1, "h.a"), head("T", 2, "h.t"), para({"inlineObjectElement": {"inlineObjectId": "kix.1"}})]
    for slug, oid in (("one", "kix.1"), ("two", "kix.2")):
        d = tmp_path / slug
        d.mkdir(parents=True)
        (d / "doc.json").write_text(json.dumps({"content": doc(body, inline_objects=image_obj(oid))}))
        (d / "copy.json").write_text(json.dumps({"title": "T", "documentId": DOC_ID, "images": {oid: f"{oid}.jpg"}}))
        (d / "img").mkdir()
        (d / "img" / f"{oid}.jpg").write_bytes(b"\xff\xd8\xff" + b"x" * 40)
    cfg = tmp_path / "gdocs.yaml"
    cfg.write_text("".join("docs:\n" if i == 0 else "" for i in range(1)) +
                   "".join(f"  - slug: {s}\n    title: T\n    document_id: {DOC_ID}\n" for s in ("one", "two")) +
                   "limits: {}\n")
    gb.build(None, site_root=tmp_path / "site", log=lambda *_: None, cfg_path=cfg, data_root=tmp_path)
    img = tmp_path / "site" / "private" / "img"
    assert sorted(p.name for p in img.iterdir()) == ["kix.1.jpg", "kix.2.jpg"]

    (tmp_path / "two" / "img" / "kix.2.jpg").unlink()          # the second document drops its picture
    gb.build(None, site_root=tmp_path / "site", log=lambda *_: None, cfg_path=cfg, data_root=tmp_path)
    assert sorted(p.name for p in img.iterdir()) == ["kix.1.jpg"]   # only that one goes


def test_a_one_page_document_carries_no_numbering(tmp_path):
    """1.1 in front of the only page, under a section of the same name, is noise (owner's run sheet)."""
    write_copy(tmp_path, document=doc([para(run("Start with a clean wafer."))], title="Circuit Fab Process"))
    priv = build_site(tmp_path)
    page = (priv / "sop-lab-book.html")
    page = page if page.is_file() else next(p for p in priv.glob("sop-*.html"))
    assert '<span class="num">' not in page.read_text()
    assert "Start with a clean wafer." in page.read_text()


def test_the_config_heading_names_a_heading_less_document(tmp_path):
    """Its own title carries a "(Zelong)" prefix the owner does not want shown twice."""
    out = gdoc.convert(doc([para(run("prose"))], title="(Zelong) Circuit Fab Process"),
                       one_name="Circuit Fab Process")
    assert out["sections"][0]["parts"][0]["title"] == "Circuit Fab Process"
