"""Read the owner's wiki pages from wiki/<kind>/. No rendering here, so core/web/build can ask for the tabs."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from core.config import ROOT

WIKI_DIR = ROOT / "wiki"
# (folder, tab label, file glob) — a tab exists once its folder holds a matching file; order = tab order
KINDS = (("recipes", "Recipes", "*.yaml"), ("notes", "Notes", "*.md"), ("diary", "Diary", "*.md"))  # diary: apps/diary writes <day>.md


def files(kind: str, wiki_dir: Path = WIKI_DIR) -> list[Path]:
    pattern = next(g for k, _, g in KINDS if k == kind)
    return sorted(p for p in (wiki_dir / kind).glob(pattern) if not p.name.startswith((".", "_")))


def tabs(wiki_dir: Path = WIKI_DIR) -> list[dict]:
    """[{key, label, href}] for every kind that has at least one page; hrefs are site-relative."""
    return [{"key": k, "label": label, "href": f"wiki/{k}/index.html"} for k, label, _ in KINDS if files(k, wiki_dir)]


def recipe(path: Path) -> dict:
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    d.setdefault("title", path.stem)
    d["slug"] = path.stem
    d.setdefault("parameters", [])
    d.setdefault("steps", [])
    d.setdefault("extras", [])
    for n, step in enumerate(d["steps"], 1):
        step["n"] = n
        step["set"] = {k: pairs(v) for k, v in (step.get("set") or {}).items()}
    for x in d["extras"]:
        x["set"] = pairs(x.get("set") or {})
    names = {p["key"]: p["name"] for p in d["parameters"]}
    for step in d["steps"]:  # a parameter the file forgot to list still gets a row (and a readable name)
        for k in step["set"]:
            if k not in names:
                names[k] = k.replace("_", " ")
                d["parameters"].append({"key": k, "name": names[k], "alarm": ""})
    d["names"] = names
    return d


def pairs(v) -> list[tuple[str, str]]:
    """A set value as (label, value) pairs: "Off" → [("Off", "")]; {Pressure: 20.0 mTorr} → [("Pressure", "20.0 mTorr")]."""
    if v is None:
        return []
    if isinstance(v, dict):
        return [(str(k), "" if val is None else str(val)) for k, val in v.items()]
    if isinstance(v, list):
        return [(str(x), "") for x in v]
    return [(str(v), "")]


def note(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^#\s+(.+?)\s*$", text, re.M)
    title = m.group(1) if m else path.stem.replace("-", " ")
    body = text[: m.start()] + text[m.end():] if m else text
    return {"slug": path.stem, "title": title, "markdown": body.strip(), "summary": first_paragraph(body)}


def first_paragraph(md: str) -> str:
    for para in re.split(r"\n\s*\n", md.strip()):
        line = " ".join(para.split())
        if line and not line.startswith(("#", "```", "|", "-", "*", ">")):
            return (line[:157].rsplit(" ", 1)[0] + "…") if len(line) > 160 else line
    return ""
