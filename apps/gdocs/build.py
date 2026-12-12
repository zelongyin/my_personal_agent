"""Render the SOP pages from the copy on disk: one index and one page per tool. Never built into the public site.

The copy is made by `apps.gdocs.run` on its timer, so a site build does no network work and no connector run:
this only reads `data/gdocs/<slug>/`. A build before the first copy shows an empty page rather than failing.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import sqlite3
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import yaml

from core.config import ROOT, settings
from core.web import build as web_build

from . import copy as gcopy
from . import gdoc, icons, runsheet

PAGES_DIR = Path(__file__).with_name("pages")
STATIC_DIR = Path(__file__).with_name("static")
ASSETS = ("sop.css", "sop.js", "pdfview.js", "sheet.js")
VENDOR = STATIC_DIR / "vendor"  # PDF.js, pinned (vendor/pdfjs-*/README.md), for pdfview.js
CFG = ROOT / "config" / "gdocs.yaml"
RECIPES = ROOT / "wiki" / "recipes"
EDIT = "https://docs.google.com/document/d/{doc}/edit"


def cfg(path: Path | None = None) -> dict:
    path = path or CFG
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}


def recipes(folder: Path | None = None) -> list[dict]:
    """The owner's recipe pages, each with what it says it is for. A recipe names its SOP tool with an explicit
    `sop:` key; without one its `tool:` is matched by name, which catches "Nova SEM" but not "ICP300 #1"."""
    out = []
    for f in sorted((folder or RECIPES).glob("*.yaml")):
        try:
            r = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        if not isinstance(r, dict):
            continue
        out.append({"title": str(r.get("title") or f.stem), "summary": str(r.get("summary") or ""),
                    "href": f"lab/recipes/{f.stem}.html",
                    "keys": {gdoc.norm(x) for x in (r.get("sop"), r.get("tool")) if x}})
    return out


def match(parts_by_key: dict, rs: list[dict]) -> None:
    """Hang each recipe on the tool page it belongs to. A recipe matching nothing simply stays on Recipes."""
    for r in rs:
        for key in r["keys"]:
            if key in parts_by_key:
                parts_by_key[key].setdefault("recipes", []).append(r)
                break


def read_copy(doc_cfg: dict, root: Path | None = None, today: str | None = None) -> dict | None:
    """The document as the pages need it, or None before the first copy."""
    raw = gcopy.raw_doc(doc_cfg["slug"], root)
    if not raw:
        return None
    meta = gcopy.last(doc_cfg["slug"], root)
    was = meta.get("parts") if isinstance(meta.get("parts"), dict) else {}
    out = gdoc.convert(raw, images=meta.get("images") or {}, was=was, today=today,
                       one_name=str(doc_cfg.get("heading") or doc_cfg.get("label") or ""))
    out["meta"] = meta
    return out


_IMG = re.compile(r'<img src="([^"]+)"')


DRIVE_LINK = re.compile(r'(<a href="https://drive\.google\.com/file/d/([\w-]+)[^"]*"[^>]*>.*?</a>)', re.S)
KINDS = {".pdf": "PDF", ".png": "Image", ".jpg": "Image", ".jpeg": "Image", ".txt": "Text", ".docx": "Word", ".xlsx": "Excel", ".pptx": "Slides"}


def _fkey(name: str) -> str:
    """A file name as a link names it: "Apreo SEM instructions.pdf - Google Drive" and "Apreo_SEM_instructions.pdf" agree."""
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\s*-\s*google drive\s*$", "", name.strip().lower()))


def local_files(slug: str, data_root: Path | None = None) -> dict[str, Path]:
    """The owner's own copies of files the document links on Google Drive (owner, 2026-12-05: open the Apreo PDF without
    signing in to Drive), in data/gdocs/<slug>/files/. A file is matched to a link by its name, so a re-upload to Drive
    (a new file id) still finds it; a folder named by a Drive file id holding one file matches that id only."""
    root = gcopy.folder(slug, data_root) / "files"
    out: dict[str, Path] = {}
    if root.is_dir():
        for x in sorted(root.iterdir()):
            if x.name.startswith("."):
                continue
            if x.is_file():
                out["name:" + _fkey(x.name)] = x
            elif x.is_dir():
                f = next((y for y in sorted(x.iterdir()) if y.is_file() and not y.name.startswith(".")), None)
                if f:
                    out["id:" + x.name] = f
    return out


def _size(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} KB"


def attach(html: str, files: dict[str, Path]) -> tuple[str, list[dict]]:
    """A Drive link with a copy in the house is marked with the copy's address (a tap then offers both); returns the html
    and the copies the part links, in order, for the files menu at the title."""
    found: list[dict] = []

    def one(m: re.Match) -> str:
        key = "id:" + m.group(2)
        f = files.get(key)
        if not f:
            key = "name:" + _fkey(re.sub(r"<[^>]+>", "", m.group(1)))
            f = files.get(key)
        if not f:
            return m.group(1)
        href = "files/" + (m.group(2) + "/" if key.startswith("id:") else "") + quote(f.name)
        if all(x["href"] != href for x in found):
            name = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", f.stem.replace("_", " "))  # ApreoSEMStartup: Apreo SEM Startup
            found.append({"href": href, "name": name, "kind": KINDS.get(f.suffix.lower(), f.suffix[1:].upper() or "File"),
                          "size": _size(f.stat().st_size)})
        # the link itself asks, on a tap, whether to open Drive or the copy kept here (pdfview.js, owner 2026-12-06)
        return m.group(1).replace("<a ", f'<a data-local="{href}" ', 1)
    return DRIVE_LINK.sub(one, html), found


def _first_image(html: str) -> str:
    """The first picture in a part, for the thumbnail look. Empty when the part has none."""
    m = _IMG.search(html or "")
    return m.group(1) if m else ""


def _changed(day: str | None, tz: ZoneInfo) -> str:
    """A changed date as a contents page would print it: "5 Dec", or "today". Empty when nothing is dated."""
    if not day:
        return ""
    try:
        d = dt.date.fromisoformat(day)
    except (TypeError, ValueError):
        return ""
    today = dt.datetime.now(tz).date()
    if d == today:
        return "today"
    if d == today - dt.timedelta(days=1):
        return "yesterday"
    return d.strftime("%-d %b") if d.year == today.year else d.strftime("%b %Y")


def _when(ts: str, tz: ZoneInfo) -> str:
    try:
        t = dt.datetime.fromisoformat(ts).astimezone(tz)
    except (TypeError, ValueError):
        return ""
    today = dt.datetime.now(tz).date()
    return t.strftime("%H:%M") if t.date() == today else t.strftime("%a %-d %b, %H:%M")


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print,
          cfg_path: Path | None = None, data_root: Path | None = None) -> list[Path]:
    s = settings()
    c = cfg(cfg_path)
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    tz = ZoneInfo(s.tz)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    out: list[Path] = []
    keep: set[str] = set()          # every document's pictures share priv/img, so gather, then prune once
    rs = recipes()
    for doc_cfg in c.get("docs") or []:
        slug = str(doc_cfg.get("slug") or "")
        if not slug:
            continue
        got = read_copy(doc_cfg, data_root, today=dt.datetime.now(tz).date().isoformat())
        meta = (got or {}).get("meta") or gcopy.last(slug, data_root)
        # the contents numbering and symbols, worked out once here so the index, search, the sheet and
        # the tool pages all agree about what a tool is called, what it looks like and which section owns it
        groups = (got or {}).get("sections", [])
        # a document that is one page needs no 1.1 in front of it, and no section above it
        plain = len(groups) == 1 and len(groups[0]["parts"]) == 1
        for i, sec in enumerate(groups, start=1):
            sec["num"] = "" if plain else str(i)
            sec["icon"] = icons.svg(icons.for_section(sec["title"]))
            sec["hue"] = icons.hue(i - 1)
            for j, part in enumerate(sec["parts"], start=1):
                part["num"] = "" if plain else f"{i}.{j}"
                part["when"] = _changed(part.get("changed_on"), tz)
                # a heading the owner has not written under yet: worth knowing before walking to the bench
                part["empty"] = not part.get("html")
                part["icon"] = icons.svg(icons.for_tool(part["title"], sec["title"]))
                part["hue"] = sec["hue"]
                part["thumb"] = _first_image(part.get("html") or "")
        parts = [p for sec in (got or {}).get("sections", []) for p in sec["parts"]]
        match({p["match"]: p for p in parts}, rs)
        local = local_files(slug, data_root)
        for p in parts:
            p["html"], p["files"] = attach(p.get("html") or "", local)
            # what the open page compares to know its own content changed (app.js, meta pa-keep): reload then, not on every build
            p["sig"] = hashlib.sha1((p["html"] + json.dumps(p["files"]) + str(p.get("changed_on"))).encode()).hexdigest()[:12]
        doc_id = (got or {}).get("document_id") or str(meta.get("documentId") or "")
        # the search index goes in the page: 28 tools of plain text is a few tens of KB and needs no request
        index = [{"s": p["slug"], "t": p["title"], "g": sec["title"], "n": p["num"], "w": p["when"],
                  "c": p["changed_on"], "x": p["text"][:4000].lower()}
                 for sec in (got or {}).get("sections", []) for p in sec["parts"]]
        base = {
            "slug": slug, "label": str(doc_cfg.get("label") or slug.upper()),
            "heading": str(doc_cfg.get("heading") or doc_cfg.get("title") or slug),
            "blurb": str(doc_cfg.get("blurb") or ""),
            # where the doc's pages lead back to (config `back: {label, href}`), e.g. the fab logs back to CDB (owner, 2026-12-12)
            "back": {"label": str((doc_cfg.get("back") or {}).get("label") or ""), "href": str((doc_cfg.get("back") or {}).get("href") or "")}
                    if isinstance(doc_cfg.get("back"), dict) and re.fullmatch(r"[a-z0-9/_-]+\.html", str(doc_cfg["back"].get("href") or "")) else None,
            "groups": (got or {}).get("sections", []), "parts": parts,
            "doc_id": doc_id, "edit": EDIT.format(doc=doc_id) if doc_id else "",
            "copied": _when(str(meta.get("copied_at") or ""), tz),
            "failed": str(meta.get("failed") or ""), "failed_at": _when(str(meta.get("failed_at") or ""), tz),
            "public": False, "tab": slug, "section": str(doc_cfg.get("show") or "lab"),
            "root": "", "archived": False, "sections": None, "day": None,
            "build_id": dt.datetime.now(tz).strftime("%Y%m%d%H%M%S"),
            "search_index": json.dumps(index, ensure_ascii=False).replace("</", "<\\/"),
            "look": str(doc_cfg.get("index_icons") or c.get("index_icons") or "off"),
        }
        base["sig"] = hashlib.sha1(("".join(p["sig"] for p in parts) + base["copied"] + base["failed"]).encode()).hexdigest()[:12]
        sheet = runsheet.parse(gcopy.raw_doc(slug, data_root)) if doc_cfg.get("kind") == "runsheet" else None
        if sheet and sheet["blocks"]:  # a run sheet reads like a tool recipe (owner, 2026-12-12); its step pages stay for old links
            runsheet.link_recipes(sheet, rs)
            out.append(web_build.write(priv / f"{slug}.html", e.get_template("runsheet.html").render(
                **{**base, "tab": "recipes"}, sheet=sheet)))
        else:
            out.append(web_build.write(priv / f"{slug}.html", e.get_template("sop.html").render(**base)))
        for i, p in enumerate(parts):
            out.append(web_build.write(priv / f"{slug}-{p['slug']}.html", e.get_template("sop-tool.html").render(
                **base, part=p, prev=parts[i - 1] if i else None, next=parts[i + 1] if i + 1 < len(parts) else None,
                section_of=next(sec for sec in base["groups"] if p in sec["parts"]))))
        pics = gcopy.folder(slug, data_root) / "img"
        if pics.is_dir():
            dest = priv / "img"
            dest.mkdir(parents=True, exist_ok=True)
            for f in pics.iterdir():                 # the page loads them from the private site, not from Google
                if not f.is_file():
                    continue
                # follow the source rather than only filling a gap: a picture that was resized in place has the
                # same name, and the site kept serving the old full-size one until this compared them
                here = dest / f.name
                src = f.stat()
                keep.add(f.name)
                if not here.exists() or here.stat().st_size != src.st_size or here.stat().st_mtime < src.st_mtime:
                    shutil.copy2(f, here)
        for key, f in local.items():  # the owner's copies of linked Drive files, served beside the pages
            dest = priv / "files" / (key[3:] + "/" if key.startswith("id:") else "") / f.name
            if not dest.exists() or dest.stat().st_size != f.stat().st_size:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)
        log(f"  {slug}: {len(parts)} tool pages" + (f", {len(local)} local files" if local else ""))
    pics_dir = priv / "img"
    if keep and pics_dir.is_dir():   # only once a document was actually read: never empty the folder on a bad run
        for stale in pics_dir.iterdir():
            if stale.is_file() and stale.name not in keep:
                stale.unlink()
    # the Read-a-sheet page (sheet.py, routes.py): the owner's tap starts one sheet read
    out.append(web_build.write(priv / "sheet.html", e.get_template("sheet.html").render(
        public=False, tab="sheet", section="lab", root="", archived=False, sections=None, day=None,
        build_id=dt.datetime.now(tz).strftime("%Y%m%d%H%M%S"))))
    for name in ASSETS:
        out.append(web_build.write(priv / name, (STATIC_DIR / name).read_text(encoding="utf-8")))
    for f in VENDOR.rglob("*.mjs"):
        dest = priv / "vendor" / f.relative_to(VENDOR)
        if not dest.exists() or dest.stat().st_size != f.stat().st_size:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
    return out
