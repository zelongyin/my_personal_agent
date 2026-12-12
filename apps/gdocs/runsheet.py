"""A run sheet laid out like a tool recipe (owner, 2026-12-12): the document's tables read as sections and numbered
steps, each step's recipe cell as settings (label = value, label: value) and plain lines, its notes cell beside it.
The text is the owner's document, copied by this piece: data, shown as written, never followed. Pure: no I/O."""
from __future__ import annotations

import re

from . import gdoc

# "Deposition pressure = 1.3 mTorr", "Post Exposure Bake: 4b_PEB … 90s": a short label, then its value
PAIR = re.compile(r"^(?P<l>[A-Za-z][^:=]{0,38}?)\s*(?:=|(?<!\d):(?!\d|//))\s*(?P<v>\S.*)$")  # not a ratio (45:15, 3:1) or a URL
# "Dose:\t 60      Defocus: 0    Laser: 375 nm": several settings on one line, each label then its value
MULTI = re.compile(r"([A-Z][A-Za-z ]{0,20}?):\s*(.+?)(?=\s{2,}[A-Z][A-Za-z ]{0,20}?:|$)")
NOTEISH = ("zy note", "note", "risk", "todo")  # a recipe line that is really a remark
NOTE_BY = re.compile(r"^(?P<who>[A-Z][\w.]{0,15}(?: [a-z]{3} \d{1,2})?):\s*(?P<v>.*)$")  # "Sunada:", "ZY sep 21: …"


def _line(text: str) -> list[dict]:
    """One paragraph of a recipe cell as items: a group heading ("Develop on svgdev 1/2:"), settings, or a plain line."""
    t = text.replace("\t", "   ").strip()
    if not t:
        return []
    if t.endswith(":") and len(t) <= 80:
        return [{"group": " ".join(t[:-1].split())}]
    multi = MULTI.findall(t)
    if len(multi) > 1 and sum(len(a) + len(b) for a, b in multi) >= 0.7 * len(t.replace(" ", "")):
        return [{"label": a.strip(), "value": " ".join(b.split())} for a, b in multi]
    t = " ".join(t.split())
    m = PAIR.match(t)
    if m and len(m["l"].split()) <= 5 and not m["l"].lower().startswith(("http", *NOTEISH)):
        return [{"label": m["l"].strip(), "value": " ".join(m["v"].split())}]
    return [{"text": " ".join(t.split())}]


def runs(items: list[dict]) -> list[dict]:
    """Items as the page draws them: a group heading, a run of settings (one table), a run of plain lines (one list)."""
    out: list[dict] = []
    for it in items:
        kind = "group" if "group" in it else "pairs" if "label" in it else "lines"
        if kind == "group":
            out.append({"kind": "group", "text": it["group"]})
        elif out and out[-1]["kind"] == kind:
            out[-1]["rows"].append(it)
        else:
            out.append({"kind": kind, "rows": [it]})
    return out


def _notes(paras: list) -> list[dict]:
    """A notes cell as lines, each with who wrote it when the cell says ("Sunada:" heads the lines under it)."""
    out, who = [], ""
    for p in paras:
        t = " ".join(gdoc.plain(p["paragraph"]).split())
        if not t:
            continue
        m = NOTE_BY.match(t)
        if m and not m["v"]:
            who = m["who"]
            continue
        if m and len(m["who"]) <= 12:
            out.append({"who": m["who"], "text": m["v"]})
            continue
        out.append({"who": who, "text": t})
    return out


def _paras_text(content: list) -> list[str]:
    return [gdoc.plain(e["paragraph"]) for e in content if "paragraph" in e and gdoc.plain(e["paragraph"])]


def parse(doc: dict) -> dict:
    """{title, intro: [lines], blocks: [...], steps: n, sections: n} from a copied document. A block is a section
    ({kind: section, title, id}), a step ({kind: step, n, id, title, items, notes}) or a note between or after the
    tables ({kind: note, title, lines}). Empty when the document has no tables."""
    body = (gdoc.tab(doc).get("body") or {}).get("content") or []
    tables = [i for i, el in enumerate(body) if "table" in el]
    if not tables:
        return {"title": "", "intro": [], "blocks": [], "steps": 0, "sections": 0}
    title, intro, blocks, n, nsec = "", [], [], 0, 0
    first, last = tables[0], tables[-1]
    for i, el in enumerate(body):
        if "paragraph" in el:
            t = gdoc.plain(el["paragraph"])
            if not t:
                continue
            if i < first:
                if (el["paragraph"].get("paragraphStyle") or {}).get("namedStyleType") == "TITLE" and not title:
                    title = t
                else:
                    intro.append(" ".join(t.split()))
            else:  # between tables or after the last: the doc's own asides ("Switch to Dolan process for ATS")
                if blocks and blocks[-1]["kind"] == "note" and blocks[-1]["after"] == (i > last):
                    blocks[-1]["lines"].append(" ".join(t.split()))
                else:
                    blocks.append({"kind": "note", "after": i > last, "lines": [" ".join(t.split())]})
            continue
        if "table" not in el:
            continue
        for row in el["table"].get("tableRows") or []:
            cells = row.get("tableCells") or []
            if not cells:
                continue
            rec = gdoc.cell_paras(cells[0])
            notes = gdoc.cell_paras(cells[1]) if len(cells) > 1 else []
            a, b = gdoc.cell_text(cells[0]), gdoc.cell_text(cells[1]) if len(cells) > 1 else ""
            if not a and not b:
                continue
            if a.lower() in ("recipe", "step", "process") and b.lower() in ("notes", "note", ""):
                continue  # the table's own column headings
            if gdoc.looks_like_a_stage(a, b):
                nsec += 1
                blocks.append({"kind": "section", "title": a, "id": f"s{nsec}"})
                continue
            lines = [gdoc.plain(p["paragraph"]) for p in rec]
            lines = [x for x in lines if x]
            if not lines and not b:
                continue
            n += 1
            head, rest, lead = (lines[0] if lines else "Step"), lines[1:], []
            if head.lower().startswith(NOTEISH):  # the cell opens with a remark: it joins the notes, the title comes from its groups
                lead = [{"who": "", "text": " ".join(head.split())}]
                head = ""
            items = [it for x in rest for it in _line(x)]
            if not head:
                head = " · ".join([it["group"] for it in items if "group" in it][:2]) or "Step"
            blocks.append({"kind": "step", "n": n, "id": f"step-{n}", "title": " ".join(head.rstrip(":").split()), "items": items,
                           "runs": runs(items), "notes": lead + _notes(notes)})
    for bl in blocks:
        if bl["kind"] == "note":
            bl["title"], bl["lines"] = bl["lines"][0], bl["lines"][1:]
    return {"title": title, "intro": intro, "blocks": blocks, "steps": n, "sections": nsec}


def link_recipes(sheet: dict, recipes: list[dict]) -> None:
    """Hang the owner's tool recipes on the steps that use that tool: a step whose title begins with a recipe's SOP
    tool name (`sop: Ox-gen` on the "Ox-gen" step) lists those recipes, so the run sheet leads to the full recipe."""
    for bl in sheet["blocks"]:
        if bl["kind"] != "step":
            continue
        t = gdoc.norm(bl["title"])
        bl["recipes"] = [r for r in recipes if any(k and (t == k or t.startswith(k)) for k in r["keys"])]
