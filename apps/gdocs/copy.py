"""Make one copy of a Google Doc: ask the frame's connector read for the document, check it, keep its pictures.

Nothing here trusts the run. The document id is checked against a pattern before it goes into the question,
the payload must be JSON of the shape the Docs API returns, the title must be the one the owner wrote in
`config/gdocs.yaml`, and the size must be in range. A copy that fails any of those is refused and the last
copy stays on the page, because a half-read SOP is worse than yesterday's.

Pictures are fetched straight after the read and never later: a `contentUri` from the Docs API stops working
after about half an hour. Only real PNG, JPEG, GIF and WebP bytes are kept, decided by the bytes themselves
and not by the URL or by any content type the server claims. SVG is never kept: it can carry script.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import re
from pathlib import Path

import httpx

from core.config import ROOT
from core.connector import ConnectorError, read

DATA = ROOT / "data" / "gdocs"
READ_DOC = "mcp__claude_ai_Google_Docs__read_doc"
SEARCH = "mcp__claude_ai_Google_Drive__search_files"
DOC_ID = re.compile(r"^[A-Za-z0-9_-]{20,80}$")      # a Docs file id, checked before it is put in a question
USER_AGENT = "pa-gdocs/0.1 (personal lab notebook; self-hosted)"
# A picture is what its first bytes say it is. The Docs API serves these four; anything else is left behind.
MAGIC = ((b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF87a", "gif"), (b"GIF89a", "gif"))


class CopyError(RuntimeError):
    """The copy was refused. The last one stays on the page and the page says why this one failed."""


def folder(slug: str, root: Path | None = None) -> Path:
    return (root or DATA) / slug


def kind(blob: bytes) -> str:
    """The picture's real type from its first bytes, or "" for anything the page will not show."""
    for magic, name in MAGIC:
        if blob.startswith(magic):
            return name
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        return "webp"
    return ""


def question(doc: dict) -> tuple[str, list[str]]:
    """What to ask the connector run, built by code from the owner's own config. Never from fetched text."""
    did = str(doc.get("document_id") or "").strip()
    title = str(doc.get("title") or "").strip()
    if did:
        if not DOC_ID.fullmatch(did):
            raise CopyError(f"document_id {did!r} is not a Google Docs file id")
        return (f"Call read_doc once for the Google Doc whose documentId is {did}, with no other work, "
                f"and reply with the single word done."), [READ_DOC]
    if not title:
        raise CopyError("the document needs a title or a document_id in config/gdocs.yaml")
    if len(title) > 200 or "\n" in title:
        raise CopyError("the title in config/gdocs.yaml is not a title")
    return (f"Find the Google Doc titled exactly {title!r} with search_files, then call read_doc once on it, "
            f"with no other work, and reply with the single word done."), [SEARCH, READ_DOC]


def payload(got, tool: str = READ_DOC) -> dict:
    """The document out of the run's payloads: the last result of `tool` that parses as a document."""
    for p in reversed(got.payloads or []):
        if p.get("tool") != tool:
            continue
        try:
            body = json.loads(p.get("text") or "")
        except ValueError:
            continue
        doc = body.get("content") if isinstance(body, dict) and "content" in body else body
        if isinstance(doc, dict) and doc.get("documentId"):
            return doc
    raise CopyError(f"the run called {', '.join(got.calls) or 'nothing'} but returned no document")


def check(doc: dict, want_title: str, limits: dict, raw_bytes: int) -> None:
    """Refuse a copy that is not the document the owner named, or that is the wrong size or shape."""
    title = str(doc.get("title") or "")
    if want_title and title.strip() != want_title.strip():
        raise CopyError(f"the document is titled {title!r}, not {want_title!r}")
    lo, hi = int(limits.get("min_bytes", 2000)), int(limits.get("max_bytes", 8_000_000))
    if not lo <= raw_bytes <= hi:
        raise CopyError(f"the document is {raw_bytes} bytes, outside {lo} to {hi}")
    from . import gdoc
    body = (gdoc.tab(doc).get("body") or {}).get("content")
    if not isinstance(body, list) or not body:
        raise CopyError("the document has no body content")


def image_urls(doc: dict) -> dict[str, str]:
    """{objectId: contentUri} for every picture in the document, inline and floating."""
    from . import gdoc
    t = gdoc.tab(doc)
    out = {}
    for oid, o in {**(t.get("inlineObjects") or {}), **(t.get("positionedObjects") or {})}.items():
        props = o.get("inlineObjectProperties") or o.get("positionedObjectProperties") or {}
        uri = ((props.get("embeddedObject") or {}).get("imageProperties") or {}).get("contentUri")
        if uri:
            out[str(oid)] = str(uri)
    return out


def shrink(blob: bytes, ext: str, width: int) -> bytes:
    """A picture no wider than `width`, when Pillow is installed. The SOP's photos are 2048 px wide and the
    owner reads on a phone; without Pillow the full picture is kept rather than nothing."""
    try:
        from PIL import Image
    except ImportError:
        return blob
    try:
        im = Image.open(io.BytesIO(blob))
        if im.width <= width and ext not in ("jpg", "jpeg"):
            return blob
        if im.width <= width and ext in ("jpg", "jpeg") and im.format == "JPEG":
            return blob                               # already a JPEG at or under the width: never re-encode
        im = im.convert("RGB") if ext in ("jpg", "jpeg") and im.mode not in ("RGB", "L") else im
        im.thumbnail((width, width * 8), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format={"jpg": "JPEG", "png": "PNG", "gif": "GIF", "webp": "WEBP"}.get(ext, "JPEG"),
                quality=82, optimize=True)
        return buf.getvalue() if buf.tell() < len(blob) else blob
    except Exception:  # noqa: BLE001 - a picture Pillow cannot read is kept as it came
        return blob


PHOTO_COLOURS = 4096      # above this a PNG is a photograph, not a screenshot or line art


def is_photo(im) -> bool:
    """True when a PNG holds a photograph: no transparency to lose, and more colours than any screenshot has.
    Three of the SOP's pictures are photographs saved as PNG, which costs about ten times what JPEG would."""
    if im.mode in ("RGBA", "LA", "P") and "transparency" in getattr(im, "info", {}):
        return False
    if im.mode in ("RGBA", "LA"):
        return False
    return (im.convert("RGB").getcolors(maxcolors=PHOTO_COLOURS) or []) == []


def shrink_on_disk(folder: Path, limits: dict) -> tuple[int, int, int, dict[str, str]]:
    """Resize pictures already copied, which were kept full size before Pillow was a dependency.

    Local work: no network and no connector read. Returns (how many changed, bytes before, bytes after,
    {old name: new name}) — a photograph saved as PNG is rewritten as JPEG, which changes its name but never
    its object id, so no tool is marked as changed. Running it again does nothing: a picture already at or
    under the width is left alone, the rewrite is kept only when it is smaller, and a JPEG is never re-encoded.
    """
    width = int(limits.get("image_width", 1400))
    done = before = after = 0
    renamed: dict[str, str] = {}
    if not folder.is_dir():
        return 0, 0, 0, {}
    try:
        from PIL import Image
    except ImportError:
        return 0, 0, 0, {}
    for f in sorted(folder.iterdir()):
        if not f.is_file():
            continue
        was = f.stat().st_size
        before += was
        blob = f.read_bytes()
        ext = kind(blob)
        if not ext:
            after += was
            continue
        small, out = shrink(blob, ext, width), f
        if ext == "png":
            try:
                im = Image.open(io.BytesIO(blob))
                if is_photo(im):                      # the wrong container for it; JPEG is right, not a compromise
                    small, out = shrink(blob, "jpg", width), f.with_suffix(".jpg")
            except Exception:  # noqa: BLE001 - a picture Pillow cannot read is left exactly as it came
                small, out = blob, f
        if len(small) < was:
            out.write_bytes(small)
            if out != f:
                f.unlink()
                renamed[f.name] = out.name
            done += 1
            after += out.stat().st_size
        else:
            after += was
    return done, before, after, renamed


def fetch_images(urls: dict[str, str], into: Path, limits: dict, have: dict[str, str] | None = None,
                 client: httpx.Client | None = None) -> tuple[dict[str, str], list[str]]:
    """Download the pictures whose objectId is new; returns ({objectId: filename}, skipped). Straight after the
    read, because a contentUri expires. A picture already on disk is not fetched again."""
    have = dict(have or {})
    into.mkdir(parents=True, exist_ok=True)
    kept, skipped = {}, []
    cap = int(limits.get("max_image_bytes", 10_000_000))
    width = int(limits.get("image_width", 1400))
    own = client is None
    http = client or httpx.Client(timeout=60.0, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    try:
        for oid, uri in urls.items():
            old = have.get(oid)
            if old and (into / old).is_file():
                kept[oid] = old
                continue
            if not uri.lower().startswith("https://"):
                skipped.append(f"{oid}: not https")
                continue
            try:
                r = http.get(uri)
                r.raise_for_status()
                blob = r.content
            except Exception as e:  # noqa: BLE001 - one lost picture must not lose the copy
                skipped.append(f"{oid}: {type(e).__name__}")
                continue
            if len(blob) > cap:
                skipped.append(f"{oid}: {len(blob)} bytes")
                continue
            ext = kind(blob)
            if not ext:
                skipped.append(f"{oid}: not a picture")       # SVG and anything else never reaches the page
                continue
            blob = shrink(blob, ext, width)
            name = f"{re.sub(r'[^A-Za-z0-9._-]', '_', oid)}.{ext}"
            (into / name).write_bytes(blob)
            kept[oid] = name
        for oid, name in have.items():                        # a picture the document dropped goes with it
            if oid not in kept and (into / name).is_file():
                (into / name).unlink()
    finally:
        if own:
            http.close()
    return kept, skipped


def last(slug: str, root: Path | None = None) -> dict:
    """The copy on disk, or {} when there is none."""
    f = folder(slug, root) / "copy.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write(slug: str, doc: dict, raw: str, images: dict[str, str], skipped: list[str], got,
          root: Path | None = None, now: dt.datetime | None = None) -> dict:
    """Keep the raw document and the copy's own record, each written whole and then moved into place."""
    d = folder(slug, root)
    d.mkdir(parents=True, exist_ok=True)
    meta = {
        "title": str(doc.get("title") or ""), "documentId": str(doc.get("documentId") or ""),
        "revisionId": str(doc.get("revisionId") or ""),
        "copied_at": (now or dt.datetime.now().astimezone()).isoformat(timespec="seconds"),
        "tool": READ_DOC, "cost_usd": round(float(getattr(got, "cost_usd", 0.0)), 6),
        "tokens_in": int(getattr(got, "tokens_in", 0)), "tokens_out": int(getattr(got, "tokens_out", 0)),
        "images": images, "skipped": skipped,
        # Which suggestion view Google returned. `read_doc` has no view-mode parameter, so this is Google's
        # own default and not something the piece asks for. It matters because only SUGGESTIONS_INLINE gives
        # indexes valid for a later batchUpdate, which a write of suggested edits would need. Recorded so a
        # change in that default is visible here rather than silently wrong later.
        "suggestions_view": str(doc.get("suggestionsViewMode") or ""),
        "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        # rule 8: what is written because of a read keeps the label of where the read came from
        "source": {"origin": "outside", "via": "claude.ai Google Docs connector, core/connector.py"},
    }
    for name, text in (("doc.json", raw), ("copy.json", json.dumps(meta, ensure_ascii=False, indent=1))):
        tmp = d / (name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(d / name)
    return meta


def raw_doc(slug: str, root: Path | None = None) -> dict:
    """The document as it was read, from the copy on disk."""
    try:
        body = json.loads((folder(slug, root) / "doc.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return body.get("content") if isinstance(body, dict) and "content" in body else body


def once(doc_cfg: dict, limits: dict, root: Path | None = None, reader=read, client: httpx.Client | None = None,
         now: dt.datetime | None = None) -> dict:
    """One copy, end to end. Raises CopyError when the copy is refused; the caller keeps the last one."""
    slug = str(doc_cfg.get("slug") or "")
    if not re.fullmatch(r"[a-z0-9-]{1,40}", slug):
        raise CopyError(f"slug {slug!r} is not a folder name")
    q, tools = question(doc_cfg)
    try:
        got = reader(q, tools)
    except ConnectorError as e:
        raise CopyError(str(e)) from e
    if got.denied:
        raise CopyError("the run was refused " + ", ".join(got.denied))
    doc = payload(got)
    raw = json.dumps({"content": doc}, ensure_ascii=False)
    check(doc, str(doc_cfg.get("title") or ""), limits, len(raw.encode("utf-8")))
    prev = last(slug, root)
    images, skipped = fetch_images(image_urls(doc), folder(slug, root) / "img", limits,
                                   have=prev.get("images") or {}, client=client)
    return write(slug, doc, raw, images, skipped, got, root=root, now=now)
