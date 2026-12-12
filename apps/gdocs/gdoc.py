"""Turn a Google Docs API document into sections, parts and safe HTML.

The document's own structure is the navigation: HEADING_1 starts a section, HEADING_2 starts a part, and the
part is the page the owner opens. Nothing here reaches the network and nothing here trusts the document: every
piece of text is escaped and the only HTML on the page is the HTML this file writes. A document is other
people's text even when the owner wrote it (CLAUDE.md), so it is data all the way through.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import re
import unicodedata

# Google Docs marks a code block with a private-use character: it opens a paragraph, and a paragraph holding
# nothing else closes the block. It is a marker, never content, so it is stripped everywhere — the page, the
# hash, the search index — and the glyph the owner saw on their phone never appears again.
CODE_MARK = "\ue907"

HEADINGS = {"HEADING_1": 1, "HEADING_2": 2, "HEADING_3": 3, "HEADING_4": 4, "HEADING_5": 5, "HEADING_6": 6}
TITLE = "TITLE"
DROP_SECTIONS = {"table of contents", "contents"}   # the doc's own index; the page has its own
ORDERED = {"DECIMAL": "1", "ALPHA": "a", "UPPER_ALPHA": "A", "ROMAN": "i", "UPPER_ROMAN": "I"}
# A link out of the document. Only these two schemes are written; anything else is dropped and its text kept.
SAFE_LINK = re.compile(r"^https?://", re.I)
HEADING_LINK = re.compile(r"#heading=(h[.\w-]+)")
_SLUG_STRIP = re.compile(r"[^a-z0-9]+")


def slug(text: str, used: set[str] | None = None) -> str:
    """A short name for a URL, from a heading. "Liftoff & Strip Resist" -> "liftoff-strip-resist"."""
    base = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    out = _SLUG_STRIP.sub("-", base.lower()).strip("-")[:60] or "part"
    if used is None:
        return out
    name, n = out, 2
    while name in used:
        name, n = f"{out}-{n}", n + 1
    used.add(name)
    return name


def norm(name: str) -> str:
    """A tool name reduced to what two spellings of it have in common, for matching recipes to parts."""
    base = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return _SLUG_STRIP.sub(" ", base).strip()


def tab(doc: dict) -> dict:
    """The first tab's documentTab. A document with no tabs is an old-shaped one and its body is at the top."""
    tabs = doc.get("tabs") or []
    if tabs:
        return tabs[0].get("documentTab") or {}
    return doc


def runs(para: dict) -> list[dict]:
    return [e for e in (para.get("elements") or []) if isinstance(e, dict)]


def raw_text(para: dict) -> str:
    """A paragraph's literal text, markers removed but tabs, spaces and indentation kept, for a code block."""
    joined = "".join((e.get("textRun") or {}).get("content", "") for e in runs(para))
    return joined.replace(CODE_MARK, "").rstrip("\n")


def plain(para: dict) -> str:
    """A paragraph's text with no markup, for headings, search and the hash."""
    return raw_text(para).strip()


def indent_of(para: dict) -> float:
    return float(((para.get("paragraphStyle") or {}).get("indentStart") or {}).get("magnitude") or 0)


def code_html(lines: list[tuple[str, float]]) -> str:
    """One code block, as the document draws it: monospace on a shaded box, line breaks and tabs kept.

    `pre-wrap` with a tab size, so a long line wraps on a phone rather than scrolling the page sideways. An
    indented line keeps its indent, in the same units the document used."""
    while lines and not lines[-1][0].strip():
        lines.pop()
    if not lines:
        return ""
    out = []
    for text, indent in lines:
        body = html.escape(text)
        out.append(f'<span class="in" style="padding-inline-start:{indent / 12:.2f}em">{body}</span>'
                   if indent else body)
    return '<pre class="sop-code">' + "\n".join(out) + "</pre>"


def all_text(content: list) -> str:
    """Every word in a run of body elements, tables included. Three of the SOP's tools keep their whole
    procedure in a table, so a hash or a search index built from paragraphs alone would not see them at all."""
    out = []
    for el in content or []:
        if "paragraph" in el:
            line = plain(el["paragraph"])
            if line:
                out.append(line)
            # a part that is only a photograph still changes when the photograph does
            for e in runs(el["paragraph"]):
                oid = (e.get("inlineObjectElement") or {}).get("inlineObjectId")
                if oid:
                    out.append(f"[image {oid}]")
            for oid in el["paragraph"].get("positionedObjectIds") or []:
                out.append(f"[image {oid}]")
        for r in (el.get("table") or {}).get("tableRows") or []:
            for c in r.get("tableCells") or []:
                inner = all_text(c.get("content") or [])
                if inner:
                    out.append(inner)
    return "\n".join(out)


def heading_of(el: dict) -> tuple[int, str, str]:
    """(level, headingId, text) for a heading paragraph, or (0, "", "") for anything else."""
    p = el.get("paragraph")
    if not p:
        return 0, "", ""
    st = p.get("paragraphStyle") or {}
    lvl = HEADINGS.get(st.get("namedStyleType") or "")
    if not lvl:
        return 0, "", ""
    return lvl, str(st.get("headingId") or ""), plain(p)


def _href(url: str, heads: dict[str, str], document_id: str = "") -> str:
    """Where a link in the document should point. A link to one of this document's own headings becomes that
    part's page; a link into a different Google Doc stays a link out, even when the two share a heading id."""
    url = url or ""
    m = HEADING_LINK.search(url)
    if m and m.group(1) in heads and (not SAFE_LINK.match(url) or (document_id and document_id in url)):
        return heads[m.group(1)]
    return url if SAFE_LINK.match(url) else ""


def inline(para: dict, heads: dict[str, str], images: dict[str, str], objects: dict, document_id: str = "") -> str:
    """One paragraph's runs as HTML. Everything is escaped; the document's own markup never passes through."""
    out = []
    for e in runs(para):
        if "inlineObjectElement" in e:
            out.append(picture(e["inlineObjectElement"].get("inlineObjectId") or "", images, objects))
            continue
        if "richLink" in e:
            props = (e["richLink"].get("richLinkProperties") or {})
            url, title = _href(str(props.get("uri") or ""), heads, document_id), str(props.get("title") or props.get("uri") or "link")
            out.append(f'<a href="{html.escape(url, quote=True)}" rel="noopener noreferrer" target="_blank">{html.escape(title)}</a>'
                       if url else html.escape(title))
            continue
        tr = e.get("textRun")
        if not tr:
            continue
        text = tr.get("content") or ""
        if not text.strip("\n"):
            continue
        st = tr.get("textStyle") or {}
        body = html.escape(text).replace("\n", "")
        for flag, tag in (("bold", "strong"), ("italic", "em"), ("underline", "u")):
            if st.get(flag):
                body = f"<{tag}>{body}</{tag}>"
        url = _href(str((st.get("link") or {}).get("url") or ""), heads, document_id) if st.get("link") else ""
        if url:
            ext = ' rel="noopener noreferrer" target="_blank"' if SAFE_LINK.match(url) else ""
            body = f'<a href="{html.escape(url, quote=True)}"{ext}>{body}</a>'
        out.append(body)
    return "".join(out)


def picture(object_id: str, images: dict[str, str], objects: dict) -> str:
    """A picture the copy kept, as a thumbnail that opens full size. A picture that was not kept is left out
    rather than linked to Google: a contentUri expires in about half an hour and would break the page."""
    name = images.get(object_id)
    if not name:
        return ""
    o = objects.get(object_id) or {}
    emb = ((o.get("inlineObjectProperties") or o.get("positionedObjectProperties") or {}).get("embeddedObject")) or {}
    size = emb.get("size") or {}
    w = (size.get("width") or {}).get("magnitude")
    h = (size.get("height") or {}).get("magnitude")
    alt = str(emb.get("title") or emb.get("description") or "").strip()
    dims = f' width="{int(w)}" height="{int(h)}"' if w and h else ""
    src = html.escape(f"img/{name}", quote=True)
    return (f'<a class="sop-img" href="{src}" target="_blank" rel="noopener">'
            f'<img src="{src}" alt="{html.escape(alt)}" loading="lazy" decoding="async"{dims}></a>')


def _bullet(para: dict, lists: dict) -> tuple[str, int] | None:
    """(list tag, nesting level) for a list paragraph, or None. The glyph decides ordered or unordered."""
    b = para.get("bullet")
    if not b:
        return None
    level = int(b.get("nestingLevel") or 0)
    levels = ((lists.get(str(b.get("listId"))) or {}).get("listProperties") or {}).get("nestingLevels") or []
    glyph = (levels[level] if level < len(levels) else {}).get("glyphType") or ""
    return ("ol" if glyph in ORDERED else "ul"), level


def table_html(el: dict, heads: dict, images: dict, objects: dict, lists: dict, document_id: str = "") -> str:
    """A table in a scroll wrapper, because a six-column table does not fit a phone and must not stretch the page."""
    rows = []
    for r in el.get("tableRows") or []:
        cells = []
        for c in r.get("tableCells") or []:
            cells.append("<td>" + blocks(c.get("content") or [], heads, images, objects, lists, document_id) + "</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return '<div class="sop-tw"><table>' + "".join(rows) + "</table></div>" if rows else ""


def blocks(content: list, heads: dict, images: dict, objects: dict, lists: dict, document_id: str = "") -> str:
    """A run of body elements as HTML: paragraphs, lists (two levels), tables and pictures."""
    out: list[str] = []
    stack: list[tuple[str, int]] = []          # the lists currently open, outermost first

    def close(to: int) -> None:
        while len(stack) > to:
            out.append(f"</{stack.pop()[0]}>")

    code: list[tuple[str, float]] | None = None     # the code block being collected, if any

    for el in content or []:
        if code is not None and "paragraph" in el:
            para = el["paragraph"]
            joined = "".join((e.get("textRun") or {}).get("content", "") for e in runs(para))
            if CODE_MARK in joined and not joined.replace(CODE_MARK, "").strip():
                out.append(code_html(code))            # the marker alone closes the block
                code = None
                continue
            code.append((raw_text(para), indent_of(para)))
            continue
        if "table" in el:
            close(0)
            out.append(table_html(el["table"], heads, images, objects, lists, document_id))
            continue
        if "tableOfContents" in el:
            continue
        p = el.get("paragraph")
        if not p:
            continue
        if CODE_MARK in "".join((e.get("textRun") or {}).get("content", "") for e in runs(p)):
            close(0)                                   # a marker opens a block, and may carry its first line
            first = raw_text(p)
            code = [(first, indent_of(p))] if first.strip() else []
            continue
        body = inline(p, heads, images, objects, document_id)
        anchored = p.get("positionedObjectIds") or (p.get("paragraphStyle") or {}).get("positionedObjectIds") or []
        for oid in anchored:
            body += picture(str(oid), images, objects)   # a floating picture is anchored to this paragraph
        bul = _bullet(p, lists)
        if bul is None:
            close(0)
            if body:
                out.append(f"<p>{body}</p>")
            continue
        tag, level = bul
        close(level + 1)
        while len(stack) <= level:
            stack.append((tag, len(stack)))
            out.append(f"<{tag}>")
        if stack[level][0] != tag:             # the glyph changed at this level: start the other kind of list
            out.append(f"</{stack[level][0]}><{tag}>")
            stack[level] = (tag, level)
        out.append(f"<li>{body}</li>" if body else "")
    if code is not None:
        out.append(code_html(code))                    # an opener with no closer still renders as a block
    close(0)
    return "".join(x for x in out if x)


def split(body: list) -> list[dict]:
    """The body as sections of parts: [{title, heading_id, intro:[el], parts:[{title, heading_id, content:[el]}]}].

    HEADING_1 starts a section and HEADING_2 starts a part. Anything before the first heading, and the
    document's own table of contents, is left out: the page has its own index.
    """
    sections: list[dict] = []
    for el in body or []:
        lvl, hid, text = heading_of(el)
        if lvl == 1:
            sections.append({"title": text, "heading_id": hid, "intro": [], "parts": []})
            continue
        if lvl == 2 and sections:
            sections[-1]["parts"].append({"title": text, "heading_id": hid, "content": []})
            continue
        if not sections:
            continue
        here = sections[-1]
        (here["parts"][-1]["content"] if here["parts"] else here["intro"]).append(el)
    return [s for s in sections if s["title"].strip().lower() not in DROP_SECTIONS]


# A run sheet written as one big table, which is how the owner's Circuit Fab Process is written: no headings
# anywhere, each row a step, and a few bare rows acting as the stage names. Splitting it gives the same shape
# as a document with real headings, one page per step. The rule for "this row is a stage name" is a guess from
# how the document is written, so it is kept narrow: one line, nothing in the second column, and no digit,
# which is what separates "Optical Litho" from "Rinse using SRD (Recipe 1) at SNF". Real Heading 2 styles in
# the document are exact and always win; this only runs when there are none.
_DIGIT = re.compile(r"\d")


def cell_paras(cell: dict) -> list:
    return [e for e in (cell.get("content") or []) if "paragraph" in e]


def cell_text(cell: dict) -> str:
    return "\n".join(plain(e["paragraph"]) for e in cell_paras(cell)).strip()


def looks_like_a_stage(first: str, second: str) -> bool:
    return bool(first) and not second and "\n" not in first and len(first) <= 60 and not _DIGIT.search(first)


def split_table_rows(body: list) -> list[dict]:
    """A heading-less document of tables as sections and parts, one part per row. [] when it does not fit."""
    tables = [el["table"] for el in body or [] if "table" in el]
    if not tables or not any((t.get("columns") or 0) >= 2 for t in tables):
        return []
    sections: list[dict] = []
    seen_header = False
    for t in tables:
        for row in t.get("tableRows") or []:
            cells = row.get("tableCells") or []
            if len(cells) < 2:
                continue
            first, second = cell_text(cells[0]), cell_text(cells[1])
            if not seen_header and first.lower() in ("recipe", "step", "process"):
                seen_header = True                      # the table's own column headings
                continue
            if looks_like_a_stage(first, second):
                sections.append({"title": first, "heading_id": "", "intro": [], "parts": []})
                continue
            if not first and not second:
                continue
            if not sections:
                sections.append({"title": "Steps", "heading_id": "", "intro": [], "parts": []})
            title = first.splitlines()[0].strip() if first else "Step"
            rest = cell_paras(cells[0])[1:] if first.count("\n") else []
            note = cell_paras(cells[1])
            sections[-1]["parts"].append({"title": title[:80], "heading_id": "",
                                          "content": rest + ([NOTES_HEAD] + note if note else [])})
    return [s for s in sections if s["parts"]]


NOTES_HEAD = {"paragraph": {"elements": [{"textRun": {"content": "Notes", "textStyle": {"bold": True}}}],
                            "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}}}


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def convert(doc: dict, images: dict[str, str] | None = None, was: dict | None = None,
            today: str | None = None, one_name: str = "") -> dict:
    """The whole document as the pages need it, with a hash and a changed-on date for every part.

    `was` is the last copy's {slug: {sha, changed_on}}; a part whose hash is unchanged keeps its old date, so
    "changed" means the text moved, not that the copy ran.

    The first copy is a baseline and dates nothing: with nothing to compare against, "changed today" would be
    true of all 28 tools at once and would mean nothing. A part is dated the day its hash first differs, or the
    day it appears in a document that already had a baseline.
    """
    t = tab(doc)
    body = (t.get("body") or {}).get("content") or []
    objects = {**(t.get("inlineObjects") or {}), **(t.get("positionedObjects") or {})}
    lists = t.get("lists") or {}
    images = images or {}
    today = today or dt.date.today().isoformat()
    old = {k: v for k, v in (was or {}).items() if isinstance(v, dict)}

    doc_id = str(doc.get("documentId") or "")
    raw = split(body) or split_table_rows(body)
    if not raw and body:
        # A document with no headings at all: one run sheet in a couple of tables, say. Its text is still
        # worth reading, so it becomes a single part under the document's own name rather than nothing
        # (owner's Circuit Fab Process, 2026-12-11: 16 paragraphs, 2 tables, not one heading).
        keep = [el for el in body if "tableOfContents" not in el
                and not (("paragraph" in el) and (el["paragraph"].get("paragraphStyle") or {}).get("namedStyleType") == TITLE)]
        name = one_name or str(doc.get("title") or "The document")
        raw = [{"title": name, "heading_id": "", "intro": [],
                "parts": [{"title": name, "heading_id": "", "content": keep}]}]
    used: set[str] = set()
    for s in raw:                      # parts first: they are the pages, so they take the clean names
        for p in s["parts"]:
            p["slug"] = slug(p["title"], used)
    for s in raw:
        s["slug"] = slug(s["title"], used)
    # every heading the document links to, resolved to the page that heading now lives on
    heads: dict[str, str] = {}
    for s in raw:
        for p in s["parts"]:
            if p["heading_id"]:
                heads[p["heading_id"]] = f"sop-{p['slug']}.html"
        if s["heading_id"]:
            heads[s["heading_id"]] = f"sop.html#s-{s['slug']}"

    sections = []
    for s in raw:
        parts = []
        for p in s["parts"]:
            text = all_text(p["content"])
            sha = digest(text)
            prev = old.get(p["slug"])
            parts.append({
                "title": p["title"], "slug": p["slug"], "heading_id": p["heading_id"],
                "html": blocks(p["content"], heads, images, objects, lists, doc_id),
                "text": text, "sha": sha, "match": norm(p["title"]),
                "changed_on": "" if not old else (prev["changed_on"] if prev and prev.get("sha") == sha else today),
                "is_new": bool(old) and prev is None,
            })
        sections.append({"title": s["title"], "slug": s["slug"], "heading_id": s["heading_id"],
                         "intro": blocks(s["intro"], heads, images, objects, lists, doc_id), "parts": parts})
    title = str(doc.get("title") or "")
    return {"title": title, "document_id": doc_id,
            "revision_id": str(doc.get("revisionId") or ""), "sections": sections,
            "n_parts": sum(len(s["parts"]) for s in sections)}
