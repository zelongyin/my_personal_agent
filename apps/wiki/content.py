"""Read the owner's wiki pages from wiki/<kind>/. No rendering here, so core/web/build can ask for the tabs."""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
import subprocess
from pathlib import Path

import yaml

from core.config import ROOT

WIKI_DIR = ROOT / "wiki"
# (folder, tab label, file glob, section) — a tab exists once its folder holds a matching file; order = tab order.
# Sections are the bottom bar's buttons: "wiki" holds knowledge documents (recipes, more later); "dev" holds the house's own
# writing and records (blog, notes, diary, history, team). The database-backed History and the Team directory are in dev too.
KINDS = (("recipes", "Recipes", "*.yaml", "lab"), ("devices", "Devices", "*.md", "wiki"),  # recipes: Lab (owner, 2026-12-04)
         ("blog", "Blog", "*.md", "dev"), ("notes", "Notes", "*.md", "dev"),
         ("diary", "Diary", "*.md", "dev"))  # diary: apps/diary writes <day>.md
SECTION = {k: sec for k, _, _, sec in KINDS} | {"history": "dev", "team": "dev", "furniture": "dev"}


APP_YAML = Path(__file__).with_name("app.yaml")


def site_tabs(path: Path | None = None) -> list[dict]:
    """The Wiki section's tabs for the lab sites, after the wiki's own kinds."""
    return [{"key": s["key"], "label": s["label"], "section": "wiki", "href": f"wiki/{s['key']}/index.html"} for s in sites(path)]


RESOURCES = WIKI_DIR / "resources.yaml"
RESOURCES_TAB = {"key": "resources", "label": "Resources", "section": "wiki", "href": "wiki/resources/index.html"}


def resources(path: Path | None = None) -> list[dict]:
    """The owner's resource links (Wiki, Resources; owner, 2026-12-15): title, url, about, added. Only https
    addresses; each opens at its home, the house fetches and copies nothing."""
    try:
        raw = (yaml.safe_load((path or RESOURCES).read_text(encoding="utf-8")) or {}).get("links") or []
    except (OSError, yaml.YAMLError):
        return []
    return [{"title": str(x.get("title") or x["url"]), "url": str(x["url"]), "about": str(x.get("about") or ""),
             "added": str(x.get("added") or "")}
            for x in raw if isinstance(x, dict) and str(x.get("url") or "").startswith("https://")]


def resource_tabs(path: Path | None = None) -> list[dict]:
    return [RESOURCES_TAB] if resources(path) else []


def sites(path: Path | None = None) -> list[dict]:
    """The owner's lab's own sites shown in place in the Wiki section (apps/wiki/app.yaml `sites`): key, label, title,
    about, url. Only https addresses; the browser loads them, the house fetches nothing."""
    import re

    import yaml

    try:
        raw = (yaml.safe_load((path or APP_YAML).read_text(encoding="utf-8")) or {}).get("sites") or []
    except (OSError, yaml.YAMLError):
        return []
    out = []
    for s in raw:
        if isinstance(s, dict) and re.fullmatch(r"[a-z0-9-]{1,40}", str(s.get("key") or "")) and str(s.get("url") or "").startswith("https://"):
            out.append({"key": s["key"], "label": str(s.get("label") or s["key"]), "title": str(s.get("title") or s.get("label") or s["key"]),
                        "about": str(s.get("about") or ""), "url": str(s["url"])})
    return out
SECTIONS = {"lab": "Lab", "wiki": "Wiki", "dev": "Dev"}


def files(kind: str, wiki_dir: Path = WIKI_DIR) -> list[Path]:
    pattern = next(g for k, _, g, _ in KINDS if k == kind)
    return sorted(p for p in (wiki_dir / kind).glob(pattern) if not p.name.startswith((".", "_")))


def tabs(wiki_dir: Path = WIKI_DIR, team_dir: Path | None = None) -> list[dict]:
    """[{key, label, section, href}] for every kind that has at least one page, then History (always) and Team when
    agent/team/ has roles; site-relative hrefs under <section>/<kind>/. Filter by section for one bottom-bar button's tab row."""
    out = [{"key": k, "label": label, "section": sec, "href": f"{sec}/{k}/index.html"} for k, label, _, sec in KINDS if files(k, wiki_dir)]
    out.append({"key": "history", "label": "History", "section": "dev", "href": "dev/history/index.html"})  # the house's records, always there
    if team_roles(TEAM_DIR if team_dir is None else team_dir):
        out.append({"key": "team", "label": "Team", "section": "dev", "href": "dev/team/index.html"})
    return out


FEEDBACK_TAB = {"key": "feedback", "label": "Feedback", "section": "dev", "href": "feedback.html"}  # apps/digest's page
BOARD_TAB = {"key": "board", "label": "Board", "section": "dev", "href": "board.html"}  # apps/board: the board and Ideas
FURNITURE_TAB = {"key": "furniture", "label": "Furniture", "section": "dev", "href": "dev/furniture/index.html"}  # every piece, checked (core/furniture.py)
OVERVIEW_TAB = {"key": "overview", "label": "Overview", "section": "lab", "href": "lab/index.html"}  # Lab's front panel (owner, 2026-12-07)
FRIDGES_TAB = {"key": "fridges", "label": "Fridges", "section": "lab", "href": "fridges.html"}  # apps/fridges: the lab's cryostats
SOP_TAB = {"key": "sop", "label": "SOP", "section": "lab", "href": "sop.html"}  # apps/gdocs: the owner's nanofab SOP
CHIPS_TAB = {"key": "chips", "label": "CDB", "section": "lab", "href": "chips.html"}  # apps/cdb: the lab's chip database, read only



def runsheets(path: Path | None = None) -> list[dict]:
    """The run sheets on Lab, Recipes: Google Docs the owner marked `kind: runsheet` in `config/gdocs.yaml`.

    A run sheet is the whole order of a fab, which is a different thing from a tool recipe, so Recipes shows
    them under their own heading (owner, 2026-12-11). This reads that config file and nothing of the gdocs
    piece's code; the pages themselves are the gdocs piece's and live at the site root.
    """
    f = path or (WIKI_DIR.parent / "config" / "gdocs.yaml")
    try:
        cfg = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return []
    out = []
    for d in cfg.get("docs") or []:
        if str(d.get("kind") or "") != "runsheet":
            continue
        slug = str(d.get("slug") or "")
        if slug:
            out.append({"slug": slug, "title": str(d.get("heading") or d.get("label") or slug),
                        "blurb": str(d.get("blurb") or ""), "href": f"{slug}.html"})
    return out


def lab_row(tabs: list[dict]) -> list[dict]:
    """The Lab section's tab row: the cryostat fleet first (it is the live one), then the Lab kinds, then the SOP."""
    return [OVERVIEW_TAB, FRIDGES_TAB, *[t for t in tabs if t["section"] == "lab"], SOP_TAB, CHIPS_TAB]


def dev_row(tabs: list[dict]) -> list[dict]:
    """The Dev section's tab row: Feedback first (the owner's votes, notes and build rounds), Furniture (every piece
    drawn from its module file and checked), then the Dev kinds. The Board tab left on 2026-12-07 (owner): the Board
    and Ideas open from the lab's Board button on Home."""
    return [FEEDBACK_TAB, FURNITURE_TAB, *[t for t in tabs if t["section"] == "dev"]]


def section_tabs(section: str, wiki_dir: Path = WIKI_DIR, team_dir: Path | None = None) -> list[dict]:
    return [t for t in tabs(wiki_dir, team_dir) if t["section"] == section]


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
    meta: dict = {}
    fm = re.match(r"\A---\n(.*?)\n---\n", text, re.S)  # optional frontmatter, e.g. `group: Prompts`
    if fm:
        try:
            meta = yaml.safe_load(fm.group(1)) or {}
        except yaml.YAMLError:
            meta = {}
        text = text[fm.end():]
    m = re.match(r"^#\s+(.+?)\s*$", text, re.M)
    title = m.group(1) if m else path.stem.replace("-", " ")
    body = text[: m.start()] + text[m.end():] if m else text
    written_at, updated_at = note_dates(path)
    return {"slug": path.stem, "title": title, "markdown": body.strip(), "summary": first_paragraph(body),
            "group": str(meta.get("group") or "") if isinstance(meta, dict) else "",
            "written_at": written_at, "updated_at": updated_at, "written": _day(written_at), "updated": _day(updated_at)}


def note_groups(notes: list[dict], wiki_dir: Path = WIKI_DIR) -> list[dict]:
    """The Notes tab's sub tabs: [{key, name, about, n}] in wiki/notes/groups.yaml's order, then any group a note names
    that the file does not, then Other. Sets each note's `group` (its name) and `gkey` (the slug used in the page's #g=)."""
    try:
        cfg = yaml.safe_load((wiki_dir / "notes" / "groups.yaml").read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        cfg = {}
    groups = [{"name": str(g.get("name")), "about": str(g.get("about") or ""), "notes": [str(s) for s in g.get("notes") or []]}
              for g in cfg.get("groups") or [] if isinstance(g, dict) and g.get("name")]
    listed = {s: g["name"] for g in groups for s in g["notes"]}
    names = [g["name"] for g in groups]
    for n in notes:
        n["group"] = n.get("group") or listed.get(n["slug"]) or "Other"
        if n["group"] not in names:
            names.append(n["group"])
            groups.append({"name": n["group"], "about": "", "notes": []})
    if "Other" in names:  # Other last
        groups.append(groups.pop(names.index("Other")))
    slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "other"  # noqa: E731
    for n in notes:
        n["gkey"] = slug(n["group"])
    return [{"key": slug(g["name"]), "name": g["name"], "about": g["about"], "n": sum(1 for n in notes if n["group"] == g["name"])} for g in groups]


def change_roles(changes: list[dict]) -> dict[str, dict]:
    """Display name and hue for every role that appears in the house's changes (History, Changes)."""
    out = {}
    for c in changes:
        r = c.get("role") or "house"
        if r not in out:
            t = TEAM_TITLES.get(r, r.replace("-", " ").replace("_", " ").capitalize())
            out[r] = {"title": t, "hue": TEAM_HUES.get(r, sum(map(ord, r)) * 37 % 360)}
    return out


def diary_weeks(entries: list[dict]) -> list[dict]:
    """Diary entries grouped by week (Monday to Sunday), newest week first: [{start, end, review, days}]. A Sunday entry
    is the week in review (the diary writes once a week since 2026-11-24); the other entries are the old nightly ones."""
    weeks: dict[str, dict] = {}
    for n in entries:
        try:
            d = dt.date.fromisoformat(n["slug"])
        except ValueError:
            continue
        mon = d - dt.timedelta(days=d.weekday())
        w = weeks.setdefault(mon.isoformat(), {"start": mon.isoformat(), "end": (mon + dt.timedelta(days=6)).isoformat(), "review": None, "days": []})
        if d.weekday() == 6:
            w["review"] = n
        else:
            w["days"].append(n)
    for w in weeks.values():
        w["days"].sort(key=lambda n: n["slug"], reverse=True)
    return sorted(weeks.values(), key=lambda w: w["start"], reverse=True)


def note_dates(path: Path) -> tuple[str, str]:
    """(written, updated) as UTC times, YYYY-MM-DDTHH:MM:SSZ: the note's first and last commit in git, so the order survives
    a fresh clone. A note git does not know yet, or one changed since its last commit, takes its file's own time instead."""
    def utc(t: dt.datetime) -> str:
        return t.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    mtime = utc(dt.datetime.fromtimestamp(path.stat().st_mtime, dt.UTC))
    try:
        log = subprocess.run(["git", "log", "--follow", "--format=%cI", "--", path.name], cwd=path.parent,
                             capture_output=True, text=True, timeout=10)
        times = [utc(dt.datetime.fromisoformat(t)) for t in log.stdout.split()] if log.returncode == 0 else []
        dirty = bool(times) and bool(subprocess.run(["git", "status", "--porcelain", "--", path.name], cwd=path.parent,
                                                    capture_output=True, text=True, timeout=10).stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        times, dirty = [], False
    if not times:
        return mtime, mtime
    return times[-1], (max(times[0], mtime) if dirty else times[0])


def _day(ts: str) -> str:
    """The owner's local day (YYYY-MM-DD) of a UTC time."""
    from zoneinfo import ZoneInfo

    from core.config import settings
    return dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC).astimezone(ZoneInfo(settings().tz)).date().isoformat()


PIN_KEY = "wiki.pinned_notes"  # kv: the slugs of the notes the owner pinned, newest pin first


def pinned(conn: sqlite3.Connection | None) -> list[str]:
    if conn is None:
        return []
    from core.db import kv_get

    try:
        v = json.loads(kv_get(conn, PIN_KEY) or "[]")
    except (sqlite3.OperationalError, ValueError, TypeError):
        return []
    return [str(x) for x in v if isinstance(x, str)] if isinstance(v, list) else []


def ordered(notes: list[dict], pins: list[str]) -> list[dict]:
    """Pinned notes first, newest pin first; then every other note newest first (by the day it was written)."""
    rank = {s: i for i, s in enumerate(pins)}
    for n in notes:
        n["pinned"] = n["slug"] in rank
    rest = sorted((n for n in notes if not n["pinned"]), key=lambda n: n.get("written_at") or n.get("written") or "", reverse=True)
    return sorted((n for n in notes if n["pinned"]), key=lambda n: rank[n["slug"]]) + rest


def article(path: Path, notes: list[dict] | None = None) -> dict:
    """A blog article: YAML frontmatter (title, date, author, summary) and a Markdown body whose single H1 is dropped
    (the page sets it). `date` falls back to a YYYY-MM-DD prefix of the file name. `related` = notes the body mentions by title."""
    text = path.read_text(encoding="utf-8")
    meta: dict = {}
    fm = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
    if fm:
        meta = yaml.safe_load(fm.group(1)) or {}
        text = text[fm.end():]
    m = re.match(r"\s*#\s+(.+?)\s*\n", text)
    body = (text[m.end():] if m else text).strip()
    dm = re.match(r"(\d{4}-\d{2}-\d{2})", path.stem)
    date = str(meta.get("date") or (dm.group(1) if dm else ""))
    title = str(meta.get("title") or (m.group(1) if m else path.stem))
    related = [n for n in (notes or []) if n["title"] and n["title"].lower() in body.lower()]
    return {"slug": path.stem, "title": title, "date": date, "author": str(meta.get("author") or ""),
            "summary": str(meta.get("summary") or first_paragraph(body)), "markdown": body,
            "words": len(body.split()), "related": related}


def briefings(conn: sqlite3.Connection | None) -> list[dict]:
    """Every morning briefing, newest first: [{day, headline, text, model, paragraphs, excerpt}]. Only headline and text are
    shown; the briefing's raw material (`data`, `context`) stays in the database. Briefings mention mail: private pages only."""
    if conn is None:
        return []
    try:
        rows = conn.execute("SELECT day, headline, text, model FROM briefings ORDER BY day DESC").fetchall()
    except sqlite3.OperationalError:  # no briefings table yet
        return []
    out = []
    for r in rows:
        text = (r["text"] or "").strip()
        out.append({"day": r["day"], "headline": r["headline"] or "", "text": text, "model": r["model"] or "",
                    "paragraphs": [" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if p.strip()],
                    "excerpt": (text[:157].rsplit(" ", 1)[0] + "…") if len(text) > 160 else text, "words": len(text.split())})
    return out


def first_paragraph(md: str) -> str:
    for para in re.split(r"\n\s*\n", md.strip()):
        line = " ".join(para.split())
        if line and not line.startswith(("#", "```", "|", "-", "*", ">")):
            return (line[:157].rsplit(" ", 1)[0] + "…") if len(line) > 160 else line
    return ""


# --- the team's memory (agent/team/), shown on the Wiki's Team tab; written by agents, read by the owner ---
TEAM_DIR = ROOT / "agent" / "team"
TEAM_FILES = (("charter", "Charter", "charter.md"), ("memory", "Memory", "memory.md"))
TEAM_TITLES = {"backend": "Back end", "frontend": "Front end", "shared": "Shared"}  # others: folder name, capitalised
TEAM_HUES = {"shared": 215, "backend": 28, "frontend": 280, "wiki": 160, "construction": 45, "resource": 345}  # avatar tints


def team_roles(team_dir: Path = TEAM_DIR) -> list[dict]:
    """Each role folder (not shared/): {slug, title, charter, memory, handoffs:[{head, body}], notes:[{title, markdown}]}."""
    roles = []
    if not team_dir.is_dir():
        return roles
    for d in sorted(p for p in team_dir.iterdir() if p.is_dir() and p.name != "shared" and (p / "charter.md").exists()):
        role = _member(d)
        role["notes"] = _notes(d / "notes")
        for key, _, fname in TEAM_FILES:
            role[key] = _body(d / fname)
        role["owns"], role["invoked"] = _charter_line(role["charter"], "Owns"), _charter_line(role["charter"], "Usually invoked as")
        role["handoffs"] = handoffs(d / "log.md")
        role["last"] = role["handoffs"][0]["head"] if role["handoffs"] else ""
        role["last_date"] = role["handoffs"][0]["date"] if role["handoffs"] else ""
        role["memory_lines"] = sum(1 for ln in role["memory"].splitlines() if ln.lstrip().startswith(("-", "*")))
        roles.append(role)
    return roles


def team_shared(team_dir: Path = TEAM_DIR) -> dict:
    d = team_dir / "shared"
    m = _body(d / "memory.md")
    return {**_member(d), "memory": m, "notes": _notes(d / "notes"), "charter": "", "owns": "Facts every role reads first.",
            "invoked": "", "handoffs": [], "last": "", "last_date": "",
            "memory_lines": sum(1 for ln in m.splitlines() if ln.lstrip().startswith(("-", "*")))}


def _member(d: Path) -> dict:
    slug = d.name
    title = TEAM_TITLES.get(slug, slug.replace("-", " ").replace("_", " ").capitalize())
    return {"slug": slug, "title": title, "initial": title[0].upper(), "hue": TEAM_HUES.get(slug, sum(map(ord, slug)) % 360)}


def _charter_line(charter: str, label: str) -> str:
    """The paragraph after `**Label:**` in a charter, as one line of Markdown (empty when the charter lacks it)."""
    m = re.search(r"\*\*" + re.escape(label) + r":\*\*\s*(.+?)(?:\n\s*\n|\Z)", charter, re.S)
    return " ".join(m.group(1).split()) if m else ""


def team_feed(roles: list[dict], n: int = 6) -> list[dict]:
    """The newest handoffs across roles: [{role, slug, head, date, summary}], newest first (ties keep role order)."""
    feed = [{"role": r["title"], "slug": r["slug"], **h} for r in roles for h in r["handoffs"]]
    feed.sort(key=lambda h: h["date"], reverse=True)
    return feed[:n]


def handoffs(log: Path) -> list[dict]:
    """Entries of a log.md split at its '## ' headings, newest first (the file appends newest last)."""
    if not log.exists():
        return []
    out, head, buf = [], None, []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if head is not None:
                out.append({"head": head, "body": _paras("\n".join(buf))})
            head, buf = line[3:].strip(), []
        elif head is not None:
            buf.append(line)
    if head is not None:
        out.append({"head": head, "body": _paras("\n".join(buf))})
    for i, h in enumerate(out):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", h["head"])
        h["date"] = m.group(1) if m else ""
        h["who"] = re.sub(r"^\d{4}-\d{2}-\d{2}\s*[·\-–]?\s*", "", h["head"]).strip()  # the head without its date
        h["id"] = f"h{i + 1}"  # stable anchor: first entry in the file is h1
        did = re.search(r"\*\*Did:\*\*\s*(.+?)(?:\n|\Z)", h["body"], re.S)
        text = " ".join((did.group(1) if did else h["body"]).split())
        text = re.sub(r"`([^`]*)`", r"\1", re.sub(r"\*\*(.+?)\*\*", r"\1", text))
        h["summary"] = (text[:157].rsplit(" ", 1)[0] + "…") if len(text) > 160 else text
    return out[::-1]


def _paras(body: str) -> str:
    """A handoff's **Did:** / **Why:** / **Open:** lines are written one per line; give each its own paragraph."""
    return re.sub(r"\n(?=\*\*[^*\n]+:\*\*)", "\n\n", body.strip())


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
