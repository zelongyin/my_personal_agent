"""Render the private Wiki and Dev sections: a tab per kind, an index per tab, a page per file (wiki/), per briefing (database)
and per team role (agent/team/). Which section a kind belongs to is content.SECTION; pages live under <section>/<kind>/.

Called from core/web/build.build_all on every site build. No data, no LLM.
"""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

import markdown
from markupsafe import Markup, escape

from core import history
from core.config import settings
from core.web import build as web_build

from . import content
from . import furniture as fur

PAGES_DIR = Path(__file__).with_name("pages")
FIGURES = ("png", "jpg", "jpeg", "webp", "gif", "svg")  # picture files a Markdown page may sit beside
MD = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "smarty", "toc"], output_format="html",
                       extension_configs={"toc": {"toc_depth": "2-3"}})


def md(text: str) -> str:
    MD.reset()
    return MD.convert(text or "")


def ticks(text: str) -> Markup:
    """Plain words with `code` spans, as the furniture check writes them: escaped, the spans as <code>."""
    return Markup(re.sub(r"`([^`]+)`", r"<code>\1</code>", str(escape(text or ""))))


def md_toc(text: str) -> tuple[str, list[dict]]:
    """Markdown to HTML plus its H2 outline [{id, name}] (the article page lists it as Contents)."""
    html = md(text)
    return html, [{"id": t["id"], "name": t["name"]} for t in MD.toc_tokens]


def build(conn: sqlite3.Connection | None = None, site_root: Path | None = None, log=print,
          wiki_dir: Path = content.WIKI_DIR, team_dir: Path = content.TEAM_DIR, furniture_paths: dict | None = None) -> list[Path]:
    s = settings()
    priv = (site_root / "private") if site_root else Path(s.paths.site_private)
    e = web_build.env()
    e.loader.searchpath.insert(0, str(PAGES_DIR))
    e.filters["md"] = md
    e.filters["ticks"] = ticks  # `name` in a check's words becomes <code>name</code>
    e.filters["mdate"] = lambda d: dt.date.fromisoformat(d).strftime("%b %-d")  # 2026-11-11 -> Nov 11
    e.filters["ldate"] = lambda d: dt.date.fromisoformat(d).strftime("%B %-d, %Y")  # 2026-11-11 -> November 11, 2026
    tabs = content.tabs(wiki_dir, team_dir)
    e.globals["wiki_tabs"] = [t for t in tabs if t["section"] == "wiki"] + content.resource_tabs(wiki_dir / "resources.yaml") + content.site_tabs()
    e.globals["lab_tabs"] = content.lab_row(tabs)  # Lab: the fleet, then the Lab kinds
    e.globals["dev_tabs"] = content.dev_row(tabs)  # Feedback first, as on every other page
    now = dt.datetime.now(ZoneInfo(s.tz))
    base0 = {"public": False, "archived": False, "sections": None, "day": None,
             "build_id": now.strftime("%Y%m%d%H%M%S"), "built_at": now.strftime("%H:%M")}
    sec = content.SECTION
    base = {**base0, "section": sec["recipes"]}
    out = []
    recipes = [content.recipe(p) for p in content.files("recipes", wiki_dir)]
    notes = content.ordered([content.note(p) for p in content.files("notes", wiki_dir)], content.pinned(conn))  # pinned, then newest
    if recipes:
        base = {**base0, "section": sec["recipes"]}
        out.append(web_build.write(priv / sec["recipes"] / "recipes" / "index.html",
                                   e.get_template("wiki_recipes.html").render(**base, tab="recipes", root="../../",
                                                                               recipes=recipes, runsheets=content.runsheets())))
        for r in recipes:
            out.append(web_build.write(priv / sec["recipes"] / "recipes" / f"{r['slug']}.html",
                                       e.get_template("wiki_recipe.html").render(**base, tab="recipes", root="../../", r=r)))
    links = content.resources(wiki_dir / "resources.yaml")  # Wiki, Resources: the owner's links, each opened at its home (owner, 2026-12-15)
    if links:
        base = {**base0, "section": "wiki"}
        out.append(web_build.write(priv / "wiki" / "resources" / "index.html",
                                   e.get_template("wiki_resources.html").render(**base, tab="resources", root="../../", links=links)))
    for site in content.sites():  # Wiki, <site>: the lab's own site shown in place, loaded by the browser from its home
        base = {**base0, "section": "wiki"}
        out.append(web_build.write(priv / "wiki" / site["key"] / "index.html",
                                   e.get_template("wiki_site.html").render(**base, tab=site["key"], root="../../", s=site)))
    devices = [content.note(p) for p in content.files("devices", wiki_dir)]  # Wiki, Devices: a page per device, with its figures
    if devices:
        base = {**base0, "section": sec["devices"]}
        dd = priv / sec["devices"] / "devices"
        out.append(web_build.write(dd / "index.html", e.get_template("wiki_devices.html").render(**base, tab="devices", root="../../", devices=devices)))
        for d in devices:
            out.append(web_build.write(dd / f"{d['slug']}.html", e.get_template("wiki_device.html").render(**base, tab="devices", root="../../", n=d)))
    for kind in ("devices", "notes", "blog"):  # pictures a page links beside it (wiki/<kind>/*.png …) are copied next to the pages
        for f in sorted(p for ext in FIGURES for p in (wiki_dir / kind).glob(f"*.{ext}")):
            dst = priv / sec[kind] / kind / f.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(f.read_bytes())
            out.append(dst)
    posts = sorted((content.article(p, notes) for p in content.files("blog", wiki_dir)), key=lambda a: (a["date"], a["slug"]), reverse=True)
    if posts:
        base = {**base0, "section": sec["blog"]}
        out.append(web_build.write(priv / sec["blog"] / "blog" / "index.html",
                                   e.get_template("wiki_blog.html").render(**base, tab="blog", root="../../", posts=posts)))
        for i, a in enumerate(posts):
            html, toc = md_toc(a["markdown"])
            out.append(web_build.write(priv / sec["blog"] / "blog" / f"{a['slug']}.html",
                                       e.get_template("wiki_article.html").render(**base, tab="blog", root="../../", a=a, html=html, toc=toc,
                                                                                  newer=posts[i - 1] if i > 0 else None,
                                                                                  older=posts[i + 1] if i + 1 < len(posts) else None)))
    if notes:
        base = {**base0, "section": sec["notes"]}
        out.append(web_build.write(priv / sec["notes"] / "notes" / "index.html",
                                   e.get_template("wiki_notes.html").render(**base, tab="notes", root="../../", notes=notes,
                                                                            groups=content.note_groups(notes, wiki_dir))))
        for n in notes:
            out.append(web_build.write(priv / sec["notes"] / "notes" / f"{n['slug']}.html",
                                       e.get_template("wiki_note.html").render(**base, tab="notes", root="../../", n=n)))
    diary = [content.note(p) for p in reversed(content.files("diary", wiki_dir))]  # newest day first
    if diary:
        base = {**base0, "section": sec["diary"]}
        out.append(web_build.write(priv / sec["diary"] / "diary" / "index.html",
                                   e.get_template("wiki_diary.html").render(**base, tab="diary", root="../../", weeks=content.diary_weeks(diary))))
        for d in diary:
            out.append(web_build.write(priv / sec["diary"] / "diary" / f"{d['slug']}.html",
                                       e.get_template("wiki_diary_entry.html").render(**base, tab="diary", root="../../", n=d)))
    briefs = content.briefings(conn)  # History: the house's own records; first selection is the briefing log
    base = {**base0, "section": sec["history"]}
    hist = priv / sec["history"] / "history"
    real = furniture_paths is not None or wiki_dir == content.WIKI_DIR  # git history exists for the house itself, not a test's folder
    chg = [{k: c[k] for k in ("sha", "short", "at", "kind", "text", "role", "round")} for c in history.changes(400)] if real else None
    out.append(web_build.write(hist / "index.html", e.get_template("wiki_history.html").render(
        **base, tab="history", root="../../", n_briefs=len(briefs), latest=briefs[0] if briefs else None,
        changes=chg, roles=content.change_roles(chg or []))))
    if briefs:
        out.append(web_build.write(hist / "briefings" / "index.html", e.get_template("wiki_briefings.html").render(
            **base, tab="history", root="../../../", briefs=briefs, n_briefs=len(briefs), has_changes=real)))
        for i, b in enumerate(briefs):
            out.append(web_build.write(hist / "briefings" / f"{b['day']}.html", e.get_template("wiki_briefing.html").render(
                **base, tab="history", root="../../../", b=b, newer=briefs[i - 1] if i > 0 else None,
                older=briefs[i + 1] if i + 1 < len(briefs) else None)))
    # Dev, Furniture: every piece drawn from its module file and checked against its code (core/furniture.py). Built for
    # the house itself, or for the folders a test hands in; a test with only its own wiki/ gets no Furniture pages.
    n_fur = 0
    if furniture_paths is not None or wiki_dir == content.WIKI_DIR:
        h = fur.view(conn, **(furniture_paths or {}))
        fb = {**base0, "section": sec["furniture"], "tab": "furniture"}
        fdir = priv / sec["furniture"] / "furniture"
        out.append(web_build.write(fdir / "index.html", e.get_template("wiki_furniture.html").render(**fb, root="../../", h=h)))
        for p in h["pieces"]:
            out.append(web_build.write(fdir / f"{p['name']}.html", e.get_template("wiki_furniture_piece.html").render(
                **fb, root="../../", p=p, h=h)))
        n_fur = len(h["pieces"])
        # Changes moved into History (owner, 2026-11-24); the old address lands there
        out.append(_redirect(priv / "dev" / "changes" / "index.html", "../history/index.html"))
    roles = content.team_roles(team_dir)  # the team's memory (agent/team/), private: written by agents, read by the owner
    if roles:
        shared = content.team_shared(team_dir)
        team = priv / sec["team"] / "team"
        tm = {**base0, "section": sec["team"], "tab": "team"}
        out.append(web_build.write(team / "index.html", e.get_template("wiki_team.html").render(
            **tm, root="../../", roles=roles, shared=shared, feed=content.team_feed(roles))))
        # one folder per member: index (overview), memory, handoffs, notes/<slug>; the shared folder has no charter or handoffs
        for m in [shared, *roles]:
            d = team / m["slug"]
            r3 = "../../../"
            out.append(web_build.write(d / "index.html", e.get_template("wiki_team_role.html").render(**tm, root=r3, m=m, page="overview")))
            out.append(web_build.write(d / "memory.html", e.get_template("wiki_team_memory.html").render(**tm, root=r3, m=m, page="memory")))
            if m["handoffs"]:
                out.append(web_build.write(d / "handoffs.html", e.get_template("wiki_team_handoffs.html").render(**tm, root=r3, m=m, page="handoffs")))
            for n in m["notes"]:
                out.append(web_build.write(d / "notes" / f"{n['slug']}.html",
                                           e.get_template("wiki_team_note.html").render(**tm, root="../../../../", m=m, n=n, page="notes")))
    # <section>/index.html: where a bottom-bar button lands when its section has no tab yet (otherwise it goes to the first tab)
    for key, title in content.SECTIONS.items():
        if key == "lab":  # Lab › Overview (owner, 2026-12-07): panels read from the Lab's own pages, in the browser
            out.append(web_build.write(priv / "lab" / "index.html", e.get_template("lab_overview.html").render(
                **base0, section="lab", tab="overview", root="../")))
            continue
        out.append(web_build.write(priv / key / "index.html", e.get_template("wiki_empty.html").render(
            **base0, section=key, tab=key, root="../", title=title, tabs=[t for t in tabs if t["section"] == key])))
    # the dev kinds used to live under wiki/ (before the Dev button, 2026-11-11): every moved page keeps a redirect at its
    # old address, so bookmarks, the Agent card's links and a phone's remembered section page still land somewhere
    for page in [p for p in out if p.is_relative_to(priv / "dev") and p.suffix == ".html" and p.parent != priv / "dev"
                 and not p.is_relative_to(priv / "dev" / "furniture")]:  # Furniture never lived under wiki/
        rel = page.relative_to(priv / "dev")
        out.append(_redirect(priv / "wiki" / rel, "../" * len(rel.parts) + "dev/" + rel.as_posix()))
    # recipes moved from wiki/ to lab/ on 2026-12-04 (the owner's Lab button): same courtesy
    for page in [p for p in out if p.is_relative_to(priv / "lab") and p.suffix == ".html"
                 and p.parent != priv / "lab"]:   # not lab/index.html: that would overwrite the Wiki section's own index
        rel = page.relative_to(priv / "lab")
        out.append(_redirect(priv / "wiki" / rel, "../" * len(rel.parts) + "lab/" + rel.as_posix()))
    log(f"  wiki: {len(recipes)} recipes, {len(posts)} posts, {len(notes)} notes, {len(diary)} diary days, {len(briefs)} briefings, {len(roles)} team roles, {n_fur} pieces of furniture")
    return out


def _redirect(path: Path, to: str) -> Path:
    return web_build.write(path, f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={to}"><a href="{to}">{to}</a>')


if __name__ == "__main__":
    for p in build():
        print(p)
