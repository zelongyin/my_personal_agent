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


def tabs(wiki_dir: Path = WIKI_DIR, team_dir: Path | None = None) -> list[dict]:
    """[{key, label, href}] for every kind that has at least one page, then Team when agent/team/ has roles; site-relative hrefs."""
    out = [{"key": k, "label": label, "href": f"wiki/{k}/index.html"} for k, label, _ in KINDS if files(k, wiki_dir)]
    if team_roles(TEAM_DIR if team_dir is None else team_dir):
        out.append({"key": "team", "label": "Team", "href": "wiki/team/index.html"})
    return out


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


# --- the team's memory (agent/team/), shown on the Wiki's Team tab; written by agents, read by the owner ---
TEAM_DIR = ROOT / "agent" / "team"
TEAM_FILES = (("charter", "Charter", "charter.md"), ("memory", "Memory", "memory.md"))


def team_roles(team_dir: Path = TEAM_DIR) -> list[dict]:
    """Each role folder (not shared/): {slug, title, charter, memory, handoffs:[{head, body}], notes:[{title, markdown}]}."""
    roles = []
    if not team_dir.is_dir():
        return roles
    for d in sorted(p for p in team_dir.iterdir() if p.is_dir() and p.name != "shared" and (p / "charter.md").exists()):
        role = {"slug": d.name, "title": d.name.replace("-", " ").capitalize(), "notes": _notes(d / "notes")}
        for key, _, fname in TEAM_FILES:
            role[key] = _body(d / fname)
        role["handoffs"] = handoffs(d / "log.md")
        role["last"] = role["handoffs"][0]["head"] if role["handoffs"] else ""
        roles.append(role)
    return roles


def team_shared(team_dir: Path = TEAM_DIR) -> dict:
    d = team_dir / "shared"
    return {"memory": _body(d / "memory.md"), "notes": _notes(d / "notes")}


def handoffs(log: Path) -> list[dict]:
    """Entries of a log.md split at its '## ' headings, newest first (the file appends newest last)."""
    if not log.exists():
        return []
    out, head, buf = [], None, []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if head is not None:
                out.append({"head": head, "body": "\n".join(buf).strip()})
            head, buf = line[3:].strip(), []
        elif head is not None:
            buf.append(line)
    if head is not None:
        out.append({"head": head, "body": "\n".join(buf).strip()})
    return out[::-1]


def _body(path: Path) -> str:
    """A memory file's Markdown without its first '# heading' (the page supplies one)."""
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^#\s+.+?\s*\n", text)
    return (text[m.end():] if m else text).strip()


def _notes(folder: Path) -> list[dict]:
    if not folder.is_dir():
        return []
    out = []
    for p in sorted(folder.glob("*.md")):
        text = p.read_text(encoding="utf-8")
        fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)  # frontmatter: name, description, type
        meta = dict(re.findall(r"^(\w+):\s*(.+?)\s*$", fm.group(1), re.M)) if fm else {}
        out.append({"slug": p.stem, "title": meta.get("name", p.stem), "description": meta.get("description", ""),
                    "markdown": text[fm.end():].strip() if fm else text.strip()})
    return out
