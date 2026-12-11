"""Private API, 127.0.0.1:8081, exposed only via `tailscale serve /api`. Every request passes core/auth.py.

  POST /api/feedback   {item_id, verdict (-1|0|1), note?}
  POST /api/jobs       {kind, item_id?, payload?}          -> queued job (worker arrives in Phase 3)
  POST /api/inbox      {text}                               -> inbox row (resident reads it)
  GET  /api/health     last run time + status (no auth: tailnet-only anyway, nothing sensitive)
  GET  /api/me         who Tailscale says you are
  GET/POST/DELETE /api/brief/chat   follow-up thread under the morning briefing (apps/briefing/chat.py)
  /api/construction/*  the feedback inbox and build rounds (core/construction.py)
  GET /api/board, POST /api/board/{id}   the bulletin board and the owner's replies (apps/board/board.py)
  GET /api/todo, POST /api/todo          the owner's to-do list file, read and edited line by line (apps/todo/todo.py)
"""
from __future__ import annotations

import datetime as dt
import json
import re
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from core import gitsave, sources_cfg
from core import inbox as inbox_mod
from core.auth import entrance, owner_login
from core.config import scrub, settings
from core.web.deps import conn  # one per request, for the frame's routes and the pieces' own

app = FastAPI(title="pa", docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, e: Exception):
    """What no route expected still answers in JSON with the reason, so a page can show it: a plain-text 500 reaches
    the owner as Safari's "The string did not match the expected pattern" (round #5's Deploy, 2026-11-16)."""
    from fastapi.responses import JSONResponse

    return JSONResponse({"detail": f"{type(e).__name__}: {scrub(str(e))}"[:400]}, status_code=500)


@app.middleware("http")
async def accept_stripped_prefix(request: Request, call_next):
    """`tailscale serve --set-path /api` strips the prefix before proxying, so /api/feedback arrives as
    /feedback. Accept both so local (127.0.0.1:8081/api/...) and tailnet (/api/... → /...) agree."""
    path = request.scope["path"]
    if not path.startswith("/api/"):
        request.scope["path"] = "/api" + path
        request.scope["raw_path"] = request.scope["path"].encode()
    return await call_next(request)


class Feedback(BaseModel):
    item_id: int
    verdict: int = Field(ge=-1, le=1)
    note: str | None = None  # None = leave the stored note alone; "" with verdict 0 = clear everything


class JobIn(BaseModel):
    kind: str = Field(pattern=r"^(repo-change|explain-html|explain-video|rerank|query)$")
    item_id: int | None = None
    payload: dict = Field(default_factory=dict)
    public: bool = True


class InboxIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class NoteIn(BaseModel):
    text: str = Field(default="", max_length=20000)
    url: str = Field(default="", max_length=2000)


URL_RE = re.compile(r"^https?://\S+$")
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif", "image/webp": ".webp", "image/heic": ".heic"}
MAX_UPLOAD = 15 * 1024 * 1024


@app.get("/api/health")
def health(c=Depends(conn)):
    row = c.execute("SELECT id, started_at, finished_at, status, n_new, cost_usd FROM runs WHERE app='digest'"
                    " ORDER BY started_at DESC LIMIT 1").fetchone()
    return {"ok": True, "last_run": dict(row) if row else None}


@app.get("/api/me")
def me(login: str = Depends(owner_login)):
    return {"login": login}


@app.get("/api/entrance")
def entrance_info(login: str = Depends(owner_login), via: str = Depends(entrance)):
    """Which entrance this page came through, so the front end can hide what the public one refuses: "tailnet" (full
    use) or "public" (pages, reads, and only the writes listed). Every public answer also carries X-PA-Entrance: public."""
    from core.web import public

    return {"entrance": via, "writes": [f"{m} {t}" for m, t in public.WRITES] if via == "public" else None}


@app.get("/api/feedback")
def feedback_state(login: str = Depends(owner_login), c=Depends(conn)):
    """Current feedback as {item_id: {verdict, note, at}}; the static page applies these on load."""
    return {str(r["item_id"]): {"verdict": r["verdict"], "note": r["note"] or "", "at": r["created_at"]}
            for r in c.execute("SELECT item_id, verdict, note, created_at FROM feedback")}


@app.post("/api/feedback")
def feedback(fb: Feedback, login: str = Depends(owner_login), c=Depends(conn)):
    if not c.execute("SELECT 1 FROM items WHERE id=?", (fb.item_id,)).fetchone():
        raise HTTPException(404, "no such item")
    # One row per item holds the owner's current vote AND note. An empty note in the request keeps the
    # stored note (a vote tap must not wipe a comment); a row with no vote and no note is deleted.
    row = c.execute("SELECT verdict, note FROM feedback WHERE item_id = ?", (fb.item_id,)).fetchone()
    note = fb.note.strip()[:500] if fb.note is not None else ""
    if fb.note is not None and fb.note == "" and fb.verdict == 0:
        note = ""  # explicit clear of the note
    elif not note and row:
        note = row["note"] or ""
    if fb.verdict == 0 and not note:
        c.execute("DELETE FROM feedback WHERE item_id = ?", (fb.item_id,))
    else:
        c.execute("INSERT INTO feedback(item_id, verdict, note) VALUES (?,?,?)"
                  " ON CONFLICT(item_id) DO UPDATE SET verdict = excluded.verdict, note = excluded.note,"
                  " created_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')", (fb.item_id, fb.verdict, note))
    c.commit()
    return {"ok": True, "verdict": fb.verdict, "note": note}


@app.post("/api/jobs")
def jobs(j: JobIn, login: str = Depends(owner_login), c=Depends(conn)):
    s = settings()
    payload = dict(j.payload, public=j.public)
    cur = c.execute(
        "INSERT INTO jobs(kind, app, item_id, payload, budget_tokens, budget_seconds) VALUES (?,?,?,?,?,?)",
        (j.kind, "digest", j.item_id, json.dumps(payload), int(s.budgets.job_default_budget_tokens),
         int(s.budgets.job_default_budget_seconds)),
    )
    c.commit()
    return {"ok": True, "job_id": cur.lastrowid, "status": "queued"}


@app.get("/api/jobs")
def list_jobs(login: str = Depends(owner_login), c=Depends(conn)):
    rows = c.execute("SELECT id, kind, item_id, status, cost_usd, error, created_at, finished_at FROM jobs"
                     " ORDER BY id DESC LIMIT 50").fetchall()
    return [dict(r) for r in rows]


@app.post("/api/inbox")
def inbox(m: InboxIn, request: Request, login: str = Depends(owner_login), c=Depends(conn)):
    iid = inbox_mod.append(c, door="web", door_user_id=login, text=m.text)
    return {"ok": True, "inbox_id": iid}


@app.get("/api/conversation")
def conversation(login: str = Depends(owner_login), c=Depends(conn)):
    return [dict(r) for r in inbox_mod.recent(c)]


class FeedIn(BaseModel):
    url: str = Field(min_length=8, max_length=2000)
    name: str = Field(default="", max_length=120)
    kind: str = Field(default="news", pattern="^(research|news|markets)$")


class FeedToggle(BaseModel):
    url: str
    enabled: bool | None = None
    kind: str | None = Field(default=None, pattern="^(research|news|markets)$")


def _probe_feed(url: str) -> tuple[str, int]:
    """Fetch and parse a feed (RSS/Atom or a WordPress.com API posts URL) with the pipeline's plain client.
    Returns (title, n_entries)."""
    import feedparser
    import httpx

    from apps.digest.sources.base import USER_AGENT
    from apps.digest.sources.rss import is_json

    try:
        r = httpx.get(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"}, follow_redirects=True, timeout=15)
    except httpx.HTTPError as e:
        raise HTTPException(422, f"could not fetch: {type(e).__name__}") from e
    if r.status_code != 200:
        raise HTTPException(422, f"feed returned HTTP {r.status_code} (some sites block non-browser clients)")
    if is_json(r):  # WordPress.com public API posts endpoint, see apps/digest/sources/rss.py
        posts = (r.json() or {}).get("posts") if isinstance(r.json(), dict) else None
        if not posts:
            raise HTTPException(422, "no posts found: is this a WordPress.com /sites/<site>/posts/ URL?")
        return httpx.URL(url).path.split("/sites/")[-1].split("/")[0], len(posts)
    parsed = feedparser.parse(r.content)
    if not parsed.entries:
        raise HTTPException(422, "no entries found: is this really an RSS/Atom URL?")
    return (parsed.feed.get("title") or "").strip(), len(parsed.entries)


@app.get("/api/sources")
def sources(login: str = Depends(owner_login), c=Depends(conn)):
    """Current RSS feeds with the latest day's item counts, plus vetted suggestions not yet added."""
    feeds = sources_cfg.load_feeds()
    counts = {r["feed"]: r["n"] for r in c.execute(
        "SELECT json_extract(raw, '$.extra.feed') AS feed, COUNT(*) AS n FROM items"
        " WHERE source = 'rss' AND fetched_at >= datetime('now', '-1 day') GROUP BY feed")}
    totals = {r["feed"]: r["n"] for r in c.execute(
        "SELECT json_extract(raw, '$.extra.feed') AS feed, COUNT(*) AS n FROM items WHERE source = 'rss' GROUP BY feed")}
    have = {f["url"].rstrip("/") for f in feeds}
    suggested = [{"group": g["group"], "feeds": [f for f in g["feeds"] if f["url"].rstrip("/") not in have]}
                 for g in sources_cfg.load_suggested()]
    return {
        "rss": [{"name": f["name"], "url": f["url"], "enabled": f.get("enabled", True), "kind": f.get("kind", "news"),
                 "today": counts.get(f["name"], 0), "total": totals.get(f["name"], 0)} for f in feeds],
        "suggested": [g for g in suggested if g["feeds"]],
    }


@app.post("/api/sources/rss")
def add_source(f: FeedIn, login: str = Depends(owner_login)):
    url = f.url.strip()
    if not URL_RE.match(url):
        raise HTTPException(422, "url must start with http(s)://")
    title, n = _probe_feed(url)
    name = f.name.strip() or title or url
    with gitsave.owner_change([sources_cfg.FEEDS], f"owner: feed added on Sources: {name}"):
        sources_cfg.add_feed(name, url, f.kind)
    return {"ok": True, "name": name, "entries": n, "kind": f.kind}


@app.patch("/api/sources/rss")
def toggle_source(t: FeedToggle, login: str = Depends(owner_login)):
    with gitsave.owner_change([sources_cfg.FEEDS], f"owner: feed turned {'on' if t.enabled else 'off'} on Sources: {t.url}"):
        sources_cfg.set_enabled(t.url, t.enabled, t.kind)
    return {"ok": True}


@app.delete("/api/sources/rss")
def delete_source(url: str, login: str = Depends(owner_login)):
    with gitsave.owner_change([sources_cfg.FEEDS], f"owner: feed removed on Sources: {url}"):
        sources_cfg.remove_feed(url)
    return {"ok": True}


class BoardReply(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    route: str = Field(default="now", pattern="^(now|queue)$")  # Do now: the posting role's live session; Queue: the next build round
    work: bool = False  # older clients: the same as route "queue"


@app.get("/api/board")
def board_items(login: str = Depends(owner_login)):
    """The bulletin board (wiki/board.yaml) with the owner's replies so far."""
    from apps.board import board
    return {"items": board.load()}


@app.post("/api/board/{item_id}")
def board_reply(item_id: str, r: BoardReply, login: str = Depends(owner_login), via: str = Depends(entrance), c=Depends(conn)):
    """The owner replies on a board item; written back to the YAML. Each reply goes one way only, so no task is done
    twice (owner, 2026-11-14): "now" sends it to the role that posted the item, to act on in its live session; "queue"
    files it in the construction inbox for the next build round, and the role only hears that it is queued."""
    import datetime as dt

    from apps.board import board
    from core import construction
    from core.items import clean_lines
    from core.notify import sessions

    public = via == "public"  # through the public entrance: kept on the Board, stamped, never sent or queued from here
    queue = (r.work or r.route == "queue") and not public
    cur = next((i for i in board.load() if i["id"] == item_id), None)
    if cur is None:
        raise HTTPException(404, "no such item")
    said = clean_lines(r.text)
    if not said:
        raise HTTPException(422, "say something")
    inbox_id = None
    if queue:
        inbox_id = construction.file_request(c, login, f"From the board item “{cur['title']}” ({cur['text']}): {said}",
                                             source="board", context={"board_item": cur["id"]})
    try:
        with gitsave.owner_change([board.FILE], f"owner: reply on Board {item_id}"):
            it = board.reply(item_id, said, work=queue, now=not (queue or public), inbox_id=inbox_id,
                             at=dt.datetime.now().strftime("%H:%M"), via="public" if public else "")
    except KeyError:
        raise HTTPException(404, "no such item") from None
    except ValueError:
        raise HTTPException(422, "say something") from None
    if public:
        it["notified"] = {"kept": "on the Board, via public: the role reads it at its next task; nothing is sent or queued from here"}
        return it
    if queue:
        it["inbox_id"] = inbox_id
        note = (f"FYI, owner queued a reply on Board item “{it['title']}” ({it['id']}) for the next build round, as request "
                f"#{inbox_id}: {said} Do not work on it in this session; the build round takes it.")
    else:
        note = f"Owner asks you to act now on Board item “{it['title']}” ({it['id']}): {said}"
    it["notified"] = sessions.notify_role(it.get("role") or "backend", note)
    return it


@app.delete("/api/board/{item_id}/replies/{n}")
def board_unreply(item_id: str, n: int, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner takes back a reply. If it was added to the agents' work and no round has taken it, it is withdrawn
    from the construction inbox too (`withdrawn`: "inbox"); if a round already has it, that round keeps it ("built")."""
    from apps.board import board
    from core import construction
    try:
        with gitsave.owner_change([board.FILE], f"owner: reply taken back on Board {item_id}"):
            it, gone = board.unreply(item_id, n)
    except KeyError:
        raise HTTPException(404, "no such item") from None
    except IndexError:
        raise HTTPException(404, "no such reply") from None
    it["withdrawn"] = construction.withdraw(c, "board", gone["text"], board_item=item_id) if gone.get("work") else None
    return it


class SymbolIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=12, pattern=r"^[A-Za-z0-9.\-]+$")
    name: str = Field(default="", max_length=80)


@app.get("/api/markets/watchlist")
def markets_watchlist(login: str = Depends(owner_login), c=Depends(conn)):
    from apps.markets import store as mstore

    out = []
    for w in mstore.watchlist():
        r = c.execute("SELECT MAX(date) AS d, COUNT(*) AS n FROM prices WHERE symbol = ?", (w["symbol"],)).fetchone()
        out.append({"symbol": w["symbol"], "name": w.get("name", ""), "latest": r["d"], "bars": r["n"]})
    return out


@app.post("/api/markets/watchlist")
def markets_add(s_in: SymbolIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Add a ticker, fetch its history right away (one provider request), rebuild the Markets page."""
    from apps.markets import run as mrun
    from apps.markets import store as mstore
    from apps.markets.provider import ProviderError

    sym = s_in.symbol.upper()
    try:
        provider, history = mrun.providers(mstore.load_cfg())
        bars = provider.fetch_daily(sym)
    except ProviderError as e:
        raise HTTPException(422, str(e)) from e
    if not bars:
        raise HTTPException(422, f"{sym}: no data")
    with gitsave.owner_change([mstore.CFG], f"owner: {sym} added to the watchlist on Markets"):
        mstore.add_symbol(sym, s_in.name)
    mstore.upsert_bars(c, sym, bars)
    if history:
        mrun.backfill(c, [sym], history, log=lambda *_: None)  # one-time full history, skipped if already archived
    mrun.build(c, log=lambda *_: None)
    r = c.execute("SELECT COUNT(*) AS n FROM prices WHERE symbol = ?", (sym,)).fetchone()
    return {"ok": True, "symbol": sym, "bars": r["n"], "latest": bars[-1].date}


@app.post("/api/markets/refresh")
def markets_refresh(login: str = Depends(owner_login), c=Depends(conn)):
    """Fetch all watchlist symbols now (one provider request each) and rebuild the page."""
    from apps.markets import run as mrun
    from apps.markets import store as mstore
    from apps.markets.provider import ProviderError

    cfg = mstore.load_cfg()
    try:
        provider, _ = mrun.providers(cfg)
    except ProviderError as e:
        raise HTTPException(422, str(e)) from e
    symbols = [w["symbol"] for w in cfg.get("watchlist", [])]
    n, errors = mrun.refresh(c, symbols, provider, log=lambda *_: None)
    mrun.build(c, log=lambda *_: None)
    return {"ok": True, "symbols": len(symbols), "bars": n, "errors": errors}


class OrderIn(BaseModel):
    symbols: list[str] = Field(max_length=200)


@app.put("/api/markets/watchlist/order")
def markets_order(o: OrderIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner reordered the watchlist on the Markets tab (Edit mode): save the order and rebuild the page."""
    from apps.markets import run as mrun
    from apps.markets import store as mstore

    with gitsave.owner_change([mstore.CFG], "owner: watchlist order changed on Markets"):
        wl = mstore.reorder(o.symbols)
    mrun.build(c, log=lambda *_: None)
    return {"ok": True, "symbols": [w["symbol"] for w in wl]}


@app.delete("/api/markets/watchlist/{symbol}")
def markets_remove(symbol: str, login: str = Depends(owner_login), c=Depends(conn)):
    from apps.markets import run as mrun
    from apps.markets import store as mstore

    with gitsave.owner_change([mstore.CFG], f"owner: {symbol} removed from the watchlist on Markets"):
        mstore.remove_symbol(symbol)
    mrun.build(c, log=lambda *_: None)  # prices stay in the archive; only the page changes
    return {"ok": True}


class DoneIn(BaseModel):
    done: bool = True


@app.post("/api/mail/{item_id}/done")
def mail_done(item_id: int, d: DoneIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Mark a message completed (or reopen it) and rebuild the Mailbox page."""
    from apps.mailbox import build as mbuild
    from apps.mailbox import store as mstore

    if not c.execute("SELECT 1 FROM mail WHERE item_id = ?", (item_id,)).fetchone():
        raise HTTPException(404, "no such message")
    r = mstore.set_status(c, item_id, d.done)
    mbuild.build(c, log=lambda *_: None)
    return {"ok": True, "item_id": item_id, **r}


@app.get("/api/costs")
def costs_get(login: str = Depends(owner_login), c=Depends(conn)):
    """API spend by local day and furniture (core/costs.py), for Settings and the owl."""
    from core import costs

    return costs.summary(c)


class ScheduleIn(BaseModel):
    enabled: bool | None = None
    schedule: str | None = Field(default=None, max_length=40)  # HH:MM, *:MM/NN, or "off" for the evening push


@app.get("/api/history")
def history_get(n: int = 120, check: int = 25, login: str = Depends(owner_login)):
    """Every change to the house, newest first, in plain words with its role (core/history.py); the newest `check`
    say whether they can be undone cleanly right now."""
    from core import history

    rows = history.changes(min(max(n, 1), 500))
    undone = {r["revert_of"] for r in rows if r["revert_of"]}
    for i, r in enumerate(rows):
        r["undone"] = any(u and r["sha"].startswith(u) for u in undone)
        if i < check and not r["undone"]:
            c = history.check(r["sha"])
            r["undo"] = {"ok": c["ok"], "why": c["why"]}
    return {"items": rows}


@app.post("/api/history/undo/{sha}")
def history_undo(sha: str, login: str = Depends(owner_login)):
    """Undo one change on the owner's tap: a new commit that reverses it, only when that is clean (core/history.py)."""
    from core import history
    from core.jobs.kinds.repo_change import _rebuild, _restart_api

    try:
        return history.undo(sha, login, rebuild=_rebuild, restart=_restart_api)
    except history.UndoError as e:
        raise HTTPException(409, str(e)) from e


class ArrowIn(BaseModel):
    kind: str
    to: str
    on: bool


@app.get("/api/signals")
def signals_get(login: str = Depends(owner_login), c=Depends(conn)):
    """Every signal arrow (kind -> listener) with its last 30 days and its switch (core/signals.py)."""
    from core import signals

    return {"items": signals.arrows(c)}


@app.post("/api/signals/arrow")
def signals_arrow(m: ArrowIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Turn one arrow off or on; off leaves its signals waiting, unhandled, until it is on again."""
    from core import signals

    if not any(p == m.to and k == m.kind for p, k, _ in signals.listeners()):
        raise HTTPException(404, "no such arrow")
    signals.set_arrow(c, m.kind, m.to, m.on)
    return {"items": signals.arrows(c)}


@app.get("/api/schedules")
def schedules_get(login: str = Depends(owner_login), c=Depends(conn)):
    """Every recurring schedule with its time, pause state and systemd state (core/schedules.py)."""
    from core import schedules

    return {"items": schedules.listing(c), "pending": schedules.pending()}


@app.post("/api/schedules/{sid}")
def schedules_post(sid: str, m: ScheduleIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Pause or resume a schedule (applies at once), or change its time (app.yaml and the timer file; systemd picks it up
    after the owner runs make install-units, which the reply names in `apply`)."""
    from core import schedules

    out: dict = {}
    try:
        if m.enabled is not None:
            with gitsave.owner_change([schedules.FILE], f"owner: {sid} {'resumed' if m.enabled else 'paused'} on Settings, Schedules"):
                out["paused"] = schedules.set_enabled(sid, m.enabled)
        if m.schedule is not None:
            with gitsave.owner_change(schedules.files_of(sid), f"owner: {sid} set to {m.schedule or 'off'} on Settings, Schedules"):
                out.update(schedules.set_schedule(sid, m.schedule))
            if schedules.pending():  # a timer file changed: apply it now, when the owner has installed the helper
                out["units"] = schedules.apply_units()
    except KeyError:
        raise HTTPException(404, "no such schedule") from None
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"ok": True, **out, "items": schedules.listing(c), "pending": schedules.pending()}


class TodoIn(BaseModel):
    action: str = Field(pattern=r"^(toggle|add|edit|remove)$")
    line: int | None = Field(default=None, ge=0)
    expect: str = Field(default="", max_length=2000)  # the line as the page saw it (toggle/edit/remove)
    text: str | None = Field(default=None, max_length=500)  # edit: None leaves the text alone, "" removes the item
    done: bool = True
    section: int | None = Field(default=None, ge=0)  # the list's heading line (add: which list; edit: move there)
    due: str | None = Field(default=None, pattern=r"^(\d{4}-\d{2}-\d{2})?$")  # None = unchanged, "" = clear
    time: str | None = Field(default=None, pattern=r"^(\d{2}:\d{2})?$")
    repeat: str | None = Field(default=None, max_length=40)
    flag: bool | None = None


@app.get("/api/todo")
def todo_get(login: str = Depends(owner_login)):
    """The owner's to-do list, parsed from its file (apps/todo/todo.py)."""
    from apps.todo import todo

    return todo.read()


@app.post("/api/todo")
def todo_post(m: TodoIn, login: str = Depends(owner_login), c=Depends(conn)):
    """One change to the list file (tick, add, edit, remove a line), then the Work pages are rebuilt. 409 when the
    line the page saw is no longer there: the body is the current list, so the page can redraw and the owner retry."""
    from fastapi.responses import JSONResponse

    from apps.todo import build as tbuild
    from apps.todo import todo

    try:
        if m.action == "add":
            todo.add(m.text or "", m.section, due=m.due, time=m.time, repeat=m.repeat, flag=m.flag)
        elif m.line is None:
            raise HTTPException(422, "line is required")
        elif m.action == "toggle":
            todo.toggle(m.line, m.expect, m.done)
        elif m.action == "edit":
            todo.edit(m.line, m.expect, m.text, due=m.due, time=m.time, repeat=m.repeat, flag=m.flag, section=m.section)
        else:
            todo.remove(m.line, m.expect)
    except todo.Stale:
        return JSONResponse(todo.read(), status_code=409)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    tbuild.build(c, log=lambda *_: None)
    try:  # the Work overview's To-do card
        from apps.calendar import build as cbuild

        cbuild.build(c, log=lambda *_: None)
    except Exception:  # noqa: BLE001  (no calendar data yet: the list itself is saved)
        pass
    return todo.read()


@app.get("/api/mail/state")
def mail_state(login: str = Depends(owner_login), c=Depends(conn)):
    """{item_id: status} for the Mailbox page to apply on load."""
    return {str(r["item_id"]): r["status"] for r in c.execute("SELECT item_id, status FROM mail")}


class PushSub(BaseModel):
    subscription: dict
    label: str = ""


@app.get("/api/push/key")
def push_key(login: str = Depends(owner_login)):
    from core.notify import push

    return {"key": push.public_key()}


@app.post("/api/push/subscribe")
def push_subscribe(p_in: PushSub, login: str = Depends(owner_login), c=Depends(conn)):
    from core.notify import push

    try:
        n = push.subscribe(c, p_in.subscription, p_in.label)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"ok": True, "devices": n}


@app.delete("/api/push/subscribe")
def push_unsubscribe(endpoint: str, login: str = Depends(owner_login), c=Depends(conn)):
    from core.notify import push

    push.unsubscribe(c, endpoint)
    return {"ok": True}


@app.get("/api/push/devices")
def push_devices(login: str = Depends(owner_login), c=Depends(conn)):
    from core.notify import push

    return push.subscriptions(c)


@app.get("/api/push/log")
def push_log(limit: int = 100, login: str = Depends(owner_login), c=Depends(conn)):
    """Past notifications, newest first."""
    from core.notify import push

    return {"items": push.history(c, limit)}


@app.post("/api/push/test")
def push_test(login: str = Depends(owner_login), c=Depends(conn)):
    from core.notify import push

    ok, failed = push.send(c, settings().owner.agent_name, "Notifications are on. Only high-priority mail will come through.", url="mailbox.html", tag="test", log=lambda *_: None)
    return {"ok": ok > 0, "delivered": ok, "failed": failed}



class ChatIn(BaseModel):
    text: str = Field(default="", max_length=2000)
    image: str | None = Field(default=None, max_length=8_000_000)  # a data: URL, shrunk on the phone before sending
    day: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    appearance: dict[str, str] | None = None  # this device's look (pa.appearance), so the owl can change or restore it


DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATA_URL = re.compile(r"^data:(image/(?:jpeg|png|webp|gif));base64,([A-Za-z0-9+/=\s]+)$")


def _data_url(s: str | None) -> tuple[str, bytes] | None:
    """(media type, bytes) from a picture's data: URL, or None; 422 if it is not an image."""
    if not s:
        return None
    import base64
    import binascii

    m = DATA_URL.match(s)
    if not m:
        raise HTTPException(422, "send a JPEG, PNG, WebP or GIF picture")
    try:
        return m.group(1), base64.b64decode(m.group(2), validate=False)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "that picture could not be read") from None


def _chat_day(c, day: str | None) -> str | None:
    from apps.briefing import chat as bchat

    if day and not DAY_RE.match(day):
        raise HTTPException(422, "day must be YYYY-MM-DD")
    return day or bchat.latest_day(c)


@app.get("/api/brief/chat")
def brief_chat(day: str | None = None, login: str = Depends(owner_login), c=Depends(conn)):
    """The follow-up thread under a briefing (default: the latest one)."""
    from apps.briefing import chat as bchat

    d = _chat_day(c, day)
    return bchat.state(c, d) if d else {"day": None, "turns": [], "spent_usd": 0, "cap_usd": bchat.cfg()["cap_usd"]}


@app.post("/api/brief/chat")
def brief_ask(m: ChatIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Ask the briefing's model one question about that day; both turns are stored."""
    from apps.briefing import chat as bchat

    try:
        return bchat.ask(c, _chat_day(c, m.day), m.text, login=login, appearance=m.appearance, image=_data_url(m.image))
    except bchat.ChatError as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # noqa: BLE001  (API or network failure: tell the owner, keep the thread intact)
        raise HTTPException(502, f"the model could not be reached: {type(e).__name__}") from e


class DraftIn(BaseModel):
    day: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    question: str = Field(min_length=1, max_length=2000)
    summary: str = Field(min_length=1, max_length=1500)
    test_steps: str = Field(default="", max_length=600)
    now: bool = False  # Build now: the request becomes its own round at once (the owner's tap is the confirmation)


@app.post("/api/brief/chat/file")
def brief_file(m: DraftIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner confirms a build request the owl drafted: it goes to the construction inbox with the conversation."""
    from apps.briefing import chat as bchat

    try:
        return bchat.file_draft(c, _chat_day(c, m.day), login, m.question, m.summary, m.test_steps, now=m.now)
    except bchat.ChatError as e:
        raise HTTPException(422, str(e)) from e


class EventIn(BaseModel):
    action: str = Field(pattern="^(add|edit|delete)$")
    ref: int = 0
    calendar: str = Field(default="", max_length=120)
    title: str = Field(default="", max_length=200)
    date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")  # empty for a delete
    end_date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")  # the last day of an event over several days
    start: str = Field(default="", max_length=5)
    end: str = Field(default="", max_length=5)
    all_day: bool = False
    location: str = Field(default="", max_length=200)
    # how the card finds its event if it was renumbered since the draft (write.find); dropped here before 2026-12-10,
    # so a card confirmed after a sync answered "no longer on the calendar" (request #45)
    gid: str = Field(default="", max_length=300)
    on: str = Field(default="", max_length=120)
    was: str = Field(default="", max_length=300)


class EventFeedbackIn(BaseModel):
    google_id: str = Field(min_length=1, max_length=200)
    verdict: int = Field(ge=-1, le=1)
    note: str = Field(default="", max_length=500)


from core.items import clean_lines  # noqa: E402  (reply boxes keep their line breaks)


@app.get("/api/calendar/feedback")
def calendar_feedback_state(login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's verdicts on events the mail pipeline added: {google_id: {verdict, note}}."""
    return {r["google_id"]: {"verdict": r["verdict"], "note": r["note"] or ""} for r in c.execute("SELECT google_id, verdict, note FROM event_feedback")}


@app.post("/api/calendar/feedback")
def calendar_feedback(m: EventFeedbackIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Good to add / not for me / a note, on a From the agent event: preference data for the mail event finder.
    A verdict of 0 with no note removes the row."""
    row = c.execute("SELECT calendar, summary FROM events WHERE href = ? ORDER BY id DESC LIMIT 1", (m.google_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "no such event")
    mail = c.execute("SELECT item_id FROM mail_events WHERE google_id = ?", (m.google_id,)).fetchone()
    note = clean_lines(m.note)[:500]
    if m.verdict == 0 and not note:
        c.execute("DELETE FROM event_feedback WHERE google_id = ?", (m.google_id,))
    else:
        c.execute("INSERT INTO event_feedback(google_id, item_id, calendar, summary, verdict, note) VALUES (?,?,?,?,?,?)"
                  " ON CONFLICT(google_id) DO UPDATE SET verdict = excluded.verdict, note = excluded.note,"
                  " at = strftime('%Y-%m-%dT%H:%M:%fZ','now')",
                  (m.google_id, mail["item_id"] if mail else None, row["calendar"], row["summary"], m.verdict, note or None))
    c.commit()
    return {"ok": True, "verdict": m.verdict, "note": note}


@app.post("/api/calendar/event")
def calendar_event(m: EventIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner confirms a calendar change the owl drafted: written to their own Google calendar, then the Work pages
    are rebuilt so it shows at once."""
    from apps.briefing import chat as bchat
    from apps.calendar import build as cbuild
    from apps.calendar import write as cwrite

    try:
        out = cwrite.apply(c, m.model_dump(), login=login, source="owl")  # a draft the owl made, confirmed by the owner
    except cwrite.WriteError as e:
        raise HTTPException(422, str(e)) from e
    try:
        cbuild.build(c, log=lambda *_: None)
    except Exception:  # noqa: BLE001  (the event is written; the pages catch up at the next sync)
        pass
    from apps.active import reply as areply
    from apps.active import store as astore

    d = _chat_day(c, None)  # tell the chat what now exists, so a later "move it" edits this event
    if astore.is_on(c):  # active mode: the draft came from the active chat, so the line goes there
        out["ref"] = areply.note_event(c, out)
    elif d:
        out["ref"] = bchat.note_event(c, d, out)
    return out


@app.post("/api/brief/chat/new")
def brief_new(day: str | None = None, login: str = Depends(owner_login), c=Depends(conn)):
    """Start a new conversation; the current one is kept as history."""
    from apps.briefing import chat as bchat

    d = _chat_day(c, day)
    if not d:
        return {"turns": [], "archived": 0}
    n = bchat.new_thread(c, d)
    return {**bchat.state(c, d), "archived": n}


@app.get("/api/brief/chat/history")
def brief_history(login: str = Depends(owner_login), c=Depends(conn)):
    """Past conversations with the agent, newest first."""
    from apps.briefing import chat as bchat

    return {"threads": bchat.history(c)}


@app.delete("/api/brief/chat")
def brief_clear(day: str | None = None, login: str = Depends(owner_login), c=Depends(conn)):
    from apps.briefing import chat as bchat

    d = _chat_day(c, day)
    return {"ok": True, "removed": bchat.clear(c, d) if d else 0}


# ---- active agent (beta): the owl volunteers short pieces on new data (apps/active) ---------------------------------

class ActiveMode(BaseModel):
    enabled: bool


class ActiveDraftIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    summary: str = Field(min_length=1, max_length=1500)
    test_steps: str = Field(default="", max_length=600)
    now: bool = False


def _wake_loop() -> None:
    """Ask the loop (a thread of this process, apps/active/loop.py) to look again at its next poll."""
    from apps.active import loop

    loop._state["last_clock"] = None


@app.get("/api/active")
def active_state(after: int = 0, login: str = Depends(owner_login), c=Depends(conn)):
    """The active chat: on/off, its messages (after `after`), today's counts."""
    from apps.active import store

    return store.state(c, max(0, after))


@app.post("/api/active/mode")
def active_mode(m: ActiveMode, login: str = Depends(owner_login), c=Depends(conn)):
    """Switch active mode on or off. Off leaves the Agent chat exactly as it was; the active chat is kept."""
    from apps.active import store

    store.set_on(c, m.enabled)
    if m.enabled:
        _wake_loop()
    return store.state(c)


@app.post("/api/active/say")
def active_say(m: ChatIn, login: str = Depends(owner_login), via: str = Depends(entrance), c=Depends(conn)):
    """The owner writes in the active chat: 👍 for a plain acknowledgement, otherwise the old chat's model answers."""
    from apps.active import reply

    try:
        return reply.say(c, m.text, login=login, appearance=m.appearance, image=_data_url(m.image), via=via)
    except reply.ReplyError as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # noqa: BLE001  (tell the owner what kind of failure it was; the chat stays intact)
        import traceback

        import anthropic
        traceback.print_exc()  # into pa-api's journal, for whoever looks next
        if isinstance(e, anthropic.APIError):
            raise HTTPException(502, f"the model could not be reached: {type(e).__name__}") from e
        raise HTTPException(500, f"the house hit an error ({type(e).__name__}); try again in a moment") from e


@app.post("/api/active/refresh")
def active_refresh(login: str = Depends(owner_login), c=Depends(conn)):
    """Blank the active chat; its messages are kept (History) and the owl remembers what it already said."""
    from apps.active import store

    n = store.refresh(c)
    return {**store.state(c), "archived": n}


@app.get("/api/active/history")
def active_history(login: str = Depends(owner_login), c=Depends(conn)):
    from apps.active import store

    return {"threads": store.history(c)}


@app.post("/api/active/file")
def active_file(m: ActiveDraftIn, login: str = Depends(owner_login), c=Depends(conn)):
    from apps.active import reply

    try:
        return reply.file_draft(c, login, m.question, m.summary, m.test_steps, now=m.now)
    except reply.ReplyError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/active/look")
def active_look(login: str = Depends(owner_login), c=Depends(conn)):
    """Look now instead of at the next run: the loop notices and takes a due step within its poll interval."""
    from apps.active import store

    u = store.open_update(c)
    if u:
        u["next_at"] = store.iso(store.utcnow())
        store.save_update(c, u)
    _wake_loop()
    return store.state(c)


class ActiveFeedbackIn(BaseModel):
    message_id: int
    verdict: int = Field(default=0, ge=-1, le=1)  # 1 useful, -1 not, 0 a comment only (0 and no comment removes it)
    note: str = Field(default="", max_length=500)


class ActiveMemoryIn(BaseModel):
    text: str = Field(min_length=4, max_length=240)


@app.post("/api/active/feedback")
def active_feedback(m: ActiveFeedbackIn, login: str = Depends(owner_login), c=Depends(conn)):
    """Rate one of the owl's messages, with an optional comment; its next looks read the latest ratings."""
    from apps.active import store

    msg = store.set_feedback(c, m.message_id, m.verdict, m.note)
    if msg is None:
        raise HTTPException(404, "not one of the owl's messages")
    return {"message": msg}


def _memory_state(c) -> dict:
    from apps.active import distill, store

    every = int(store.sub(store.cfg(), "distill").get("every", 15))
    retired = [m for m in store.memory(c, include_retired=True) if m["retired_at"]][-15:]
    return {"summary": store.summary(c), "rules": store.memory(c), "max": store.MEMORY_MAX,
            "skills": [{"name": n, **v} for n, v in store.skills(c).items()], "feedback": store.recent_feedback(c, 30),
            "waiting": store.waiting_count(c), "every": every, "runs": distill.runs(c), "retired": list(reversed(retired))}


@app.get("/api/active/memory")
def active_memory(login: str = Depends(owner_login), c=Depends(conn)):
    """The owl's memory: its summary, rules and skills, the ratings waiting for the next update, and the updates so far."""
    return _memory_state(c)


@app.post("/api/active/memory")
def active_memory_add(m: ActiveMemoryIn, login: str = Depends(owner_login), c=Depends(conn)):
    from apps.active import store

    if store.remember(c, m.text, source="owner") is None:
        raise HTTPException(422, "already there in other words, or the rules are full")
    return _memory_state(c)


@app.delete("/api/active/memory/{rule_id}")
def active_memory_drop(rule_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    from apps.active import store

    if store.forget(c, rule_id) is None:
        raise HTTPException(404, "no such rule")
    return _memory_state(c)


@app.post("/api/active/memory/{rule_id}/restore")
def active_memory_restore(rule_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    from apps.active import store

    if store.restore(c, rule_id) is None:
        raise HTTPException(422, "not a retired rule, or the rules are full")
    return _memory_state(c)


@app.post("/api/active/memory/undo/{run_id}")
def active_memory_undo(run_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    """Undo a memory update (the latest one first): its versions are retired, the ones it replaced come back."""
    from apps.active import distill

    latest = c.execute("SELECT MAX(id) FROM active_distills WHERE status = 'applied'").fetchone()[0]
    if latest != run_id:
        raise HTTPException(409, "undo the newest memory update first")
    if distill.undo(c, run_id) is None:
        raise HTTPException(404, "no such update")
    return _memory_state(c)


@app.get("/api/active/compare")
def active_compare(login: str = Depends(owner_login), c=Depends(conn)):
    """The Opus vs Sonnet trial: spend against its budget, each model's numbers, the latest pairs side by side."""
    from apps.active import compare, store

    return compare.summary(c, store.cfg())


@app.get("/api/active/call/{call_id}")
def active_call(call_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    """One model call in full, for the lab notebook: what it saw, its reasoning summary, its answer, and its pair."""
    from apps.active import store

    d = store.call_detail(c, call_id)
    if d is None:
        raise HTTPException(404, "no such call")
    return d


@app.get("/api/active/log")
def active_log(login: str = Depends(owner_login), c=Depends(conn)):
    """The experiment's notebook: every model call and what came of it, the topics raised, the latest updates."""
    from apps.active import store

    topics = [dict(r) for r in c.execute("SELECT key, title, gist, n, last_at FROM active_topics ORDER BY last_at DESC LIMIT 30")]
    updates = [{k: r[k] for k in ("id", "trigger", "pieces", "steps", "status", "end_note", "created_at", "finished_at")}
               for r in c.execute("SELECT * FROM active_updates ORDER BY id DESC LIMIT 15")]
    return {**store.state(c), "calls": store.notebook(c), "topics": topics, "updates": updates}


# ---- construction: the feedback inbox, batched into build rounds (core/construction.py) ----------------------------

class RequestIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class ReminderIn(BaseModel):
    reminder: str | None = Field(default=None, pattern="^(off|daily|weekly)$")
    reminder_day: str | None = Field(default=None, pattern="^(mon|tue|wed|thu|fri|sat|sun)$")
    reminder_time: str | None = Field(default=None, pattern=r"^([01]?\d|2[0-3]):[0-5]\d$")
    min_pending: int | None = Field(default=None, ge=1, le=99)


@app.get("/api/construction")
def construction_state(login: str = Depends(owner_login), c=Depends(conn)):
    """What the next build round would contain, the brief as it stands, recent rounds, the reminder settings."""
    from core import construction as con
    from core.jobs.kinds import repo_change as rc

    p = con.pending(c)
    return {**p, "brief": con.brief(c, p), "reminder": con.reminder_settings(), "rounds": rc.rounds(c)}


@app.get("/api/construction/rounds/{job_id}/diff")
def construction_diff(job_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    from core.jobs.kinds import repo_change as rc

    try:
        return {"job_id": job_id, "diff": rc.diff_text(c, job_id)}
    except rc.RoundError as e:
        raise HTTPException(404, str(e)) from e


class PickIn(BaseModel):
    inbox_ids: list[int] | None = None  # None = all
    include_feedback: bool = True       # the votes with notes and the dropped notes


@app.post("/api/construction/rounds/{job_id}/restart")
def construction_restart(job_id: int, m: PickIn | None = None, login: str = Depends(owner_login), c=Depends(conn)):
    """Run a failed round again as a new round: the requests picked from it (all by default), its votes and notes if
    wanted, its finished commits carried over. Requests left out go back to the queue."""
    from core import construction as con

    m = m or PickIn()
    try:
        return {"ok": True, **con.restart(c, job_id, inbox_ids=m.inbox_ids, include_feedback=m.include_feedback, login=login)}
    except con.ConstructionError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/construction/request/{inbox_id}/requeue")
def construction_requeue(inbox_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    """Put a request a finished round did not build back in the queue (the owner's tap under Rounds)."""
    from core import construction as con

    job = con.requeue(c, inbox_id)
    if job is None:
        raise HTTPException(409, "that request is waiting already, or its round is not finished")
    return {"ok": True, "inbox_id": inbox_id, "from_round": job}


@app.post("/api/construction/rounds/{job_id}/{action}")
def construction_round_action(job_id: int, action: str, login: str = Depends(owner_login), c=Depends(conn)):
    """Deploy (fast-forward main, rebuild, restart the API if its code changed), discard, or undo (git revert) a round."""
    from core.jobs.kinds import repo_change as rc

    fn = {"deploy": rc.deploy, "discard": rc.discard, "undo": rc.undo}.get(action)
    if fn is None:
        raise HTTPException(404, "action must be deploy, discard or undo")
    try:
        return {"ok": True, **fn(c, job_id)}
    except rc.RoundError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/construction/request")
def construction_request(m: RequestIn, login: str = Depends(owner_login), c=Depends(conn)):
    """A change request typed on the Feedback tab (the briefing chat files its own, with the thread as context)."""
    from core import construction as con

    try:
        return {"ok": True, "inbox_id": con.file_request(c, login, m.text, source="feedback-tab")}
    except con.ConstructionError as e:
        raise HTTPException(422, str(e)) from e


@app.delete("/api/construction/request/{inbox_id}")
def construction_dismiss(inbox_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    from core import construction as con

    if not con.dismiss(c, inbox_id):
        raise HTTPException(404, "no such waiting request")
    return {"ok": True}


@app.post("/api/construction/build")
def construction_build(m: PickIn | None = None, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner confirms a build round: the waiting requests they picked (all when none are named), with or without
    the votes and notes, become one repo-change job with its brief on disk. Requests not picked stay waiting."""
    from core import construction as con

    m = m or PickIn()
    try:
        return {"ok": True, **con.queue(c, login=login, inbox_ids=m.inbox_ids, include_feedback=m.include_feedback)}
    except con.ConstructionError as e:
        raise HTTPException(422, str(e)) from e


@app.put("/api/construction/reminder")
def construction_reminder(m: ReminderIn, login: str = Depends(owner_login)):
    """Reminder cadence, written into config/settings.yaml (construction:) for every device."""
    from core import construction as con

    try:
        from core import config as core_config

        with gitsave.owner_change([core_config.SETTINGS_FILE], "owner: build reminder changed on Feedback, Construction"):
            saved = con.save_reminder(m.model_dump(exclude_none=True))
        return {"ok": True, "reminder": saved}
    except con.ConstructionError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/construction/reminder/test")
def construction_reminder_test(login: str = Depends(owner_login), c=Depends(conn)):
    """Push the reminder now, whatever the schedule, so the owner can see it arrive."""
    from core import construction as con
    from core.notify import push

    p = con.pending(c)
    ok, failed = push.send(c, "🔧 Construction reminder (test)", f"{p['count']} waiting. Open Feedback to queue a build.",
                           url="feedback.html#construction", tag="construction")
    return {"ok": ok > 0, "delivered": ok, "failed": failed}

def _note_row(r) -> dict:
    d = dict(r)
    d["kind_label"] = {"text": "note", "link": "link", "image": "image"}[d["kind"]]
    return d


@app.post("/api/notes")
def add_note(n: NoteIn, login: str = Depends(owner_login), c=Depends(conn)):
    text, url = n.text.strip(), n.url.strip()
    if not text and not url:
        raise HTTPException(422, "empty note")
    if not url and URL_RE.match(text) and len(text.split()) == 1:
        text, url = "", text  # a bare URL pasted into the text box is a link
    if url and not URL_RE.match(url):
        raise HTTPException(422, "url must start with http(s)://")
    kind = "link" if url else "text"
    cur = c.execute("INSERT INTO notes(kind, text, url) VALUES (?,?,?)", (kind, text or None, url or None))
    c.commit()
    return {"ok": True, "id": cur.lastrowid, "kind": kind}


@app.post("/api/notes/upload")
async def upload_note(file: UploadFile = File(...), text: str = Form(""), login: str = Depends(owner_login), c=Depends(conn)):
    ext = IMAGE_TYPES.get(file.content_type or "")
    if not ext:
        raise HTTPException(415, f"unsupported type {file.content_type}; images only")
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "image over 15 MB")
    s = settings()
    rel = Path("uploads") / f"{dt.datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}{ext}"
    dest = Path(s.paths.site_private) / rel  # private site only; never copied to the public build
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    cur = c.execute("INSERT INTO notes(kind, text, file_path, mime) VALUES ('image', ?, ?, ?)",
                    (text.strip() or None, str(rel), file.content_type))
    c.commit()
    return {"ok": True, "id": cur.lastrowid, "kind": "image", "file_path": str(rel)}


@app.delete("/api/notes/{note_id}")
def delete_note(note_id: int, login: str = Depends(owner_login), c=Depends(conn)):
    c.execute("UPDATE notes SET deleted_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = ? AND deleted_at IS NULL", (note_id,))
    c.commit()
    return {"ok": True}


@app.get("/api/timeline")
def timeline(login: str = Depends(owner_login), c=Depends(conn), limit: int = 300):
    """Notes and votes, newest first, for the Feedback tab."""
    notes = [dict(r, type="note") for r in c.execute(
        "SELECT id, kind, text, url, file_path, created_at FROM notes WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT ?",
        (limit,))]
    votes = [dict(r, type="vote") for r in c.execute(
        "SELECT f.id, f.item_id, f.verdict, f.note AS text, f.created_at, i.title, i.url, i.source"
        " FROM feedback f JOIN items i ON i.id = f.item_id ORDER BY f.created_at DESC LIMIT ?", (limit,))]
    events = sorted(notes + votes, key=lambda e: e["created_at"], reverse=True)[:limit]
    return events


# ---- piece phases (core/phases.py): trial or workhorse, moved only by the owner's tap on Dev, Furniture --------------

class PhaseIn(BaseModel):
    to: str = Field(pattern="^(workhorse|revoked|trial)$")


class SeenIn(BaseModel):
    path: str = Field(min_length=1, max_length=300)


@app.get("/api/pieces")
def pieces_list(login: str = Depends(owner_login), c=Depends(conn)):
    """Every piece with its phase (trial or workhorse, off when revoked) and how much the owner used it lately."""
    from core import phases
    return {"pieces": phases.listing(c), "days": phases.USE_DAYS}


@app.post("/api/pieces/seen")
def pieces_seen(m: SeenIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner opened a page: counted for the piece that declares it (app.yaml `pages`), nothing else is kept."""
    from core import phases
    piece = phases.piece_of(m.path)
    if piece:
        phases.used(c, piece, "opens")
    return {"ok": True}


@app.post("/api/pieces/{name}/phase")
def pieces_phase(name: str, m: PhaseIn, login: str = Depends(owner_login), c=Depends(conn)):
    """The owner's tap: promote a trial to a workhorse, revoke a trial (off, code and data kept), or put one back on trial."""
    from core import phases
    try:
        return {"name": name, **phases.change(c, name, m.to)}
    except phases.PhaseError as e:
        raise HTTPException(404 if str(e) == "no such piece" else 409, str(e)) from e


def _piece_gate(piece: str):
    def gate(request: Request, c=Depends(conn)):
        from core import phases
        if phases.state(c, piece)["off"]:
            raise HTTPException(409, f"{piece} is switched off: you revoked it on Dev, Furniture, and can bring it back there")
        if request.method != "GET":
            phases.used(c, piece, "taps")
    return gate


def include_piece(target: FastAPI, router, piece: str | None = None) -> None:
    """Mount one piece's routes behind the frame's own owner check, so a piece that forgets Depends(owner_login) is
    still closed to anyone else (FastAPI runs the check once a request either way). With `piece`, its routes also
    answer 409 while the owner has it revoked, and each tap on them is counted as use (core/phases.py)."""
    target.include_router(router, dependencies=[Depends(owner_login)] + ([Depends(_piece_gate(piece))] if piece else []))


def _mount_piece_routes() -> None:
    """Module standard step 5, begun: a piece may bring its own routes (apps/<piece>/routes.py, an APIRouter named
    `router`, listed under `routes:` in its module.md); the frame mounts every one it finds without naming the piece,
    after its own routes. tests/test_piece_routes.py checks each is owner-only and not answered first by a frame route."""
    import importlib

    from core.config import ROOT
    for d in sorted((ROOT / "apps").iterdir()):
        if (d / "routes.py").is_file():
            include_piece(app, importlib.import_module(f"apps.{d.name}.routes").router, d.name)


_mount_piece_routes()


def main() -> None:
    import uvicorn

    s = settings()
    uvicorn.run("core.web.api:app", host="127.0.0.1", port=int(s.web.api_port), log_level="info")


if __name__ == "__main__":
    main()


# Profile pictures (owner, 2026-11-16): the owner's own picture, and the agent's (the owl is the system picture and
# always available). Kept on the private site as avatars/<who>.jpg, shrunk to a square on the phone before sending;
# kv avatar.<who> holds a version so pages refetch after a change.
AVATARS = ("owner", "agent")


class AvatarIn(BaseModel):
    who: str = Field(pattern="^(owner|agent)$")
    image: str = Field(max_length=2_000_000)  # a data: URL


def _avatar_state(c) -> dict:
    from core import db as _db

    out = {}
    for who in AVATARS:
        v = _db.kv_get(c, f"avatar.{who}") or ""
        out[who] = f"avatars/{who}.jpg?v={v}" if v and (Path(settings().paths.site_private) / "avatars" / f"{who}.jpg").exists() else ""
    return out


@app.get("/api/profile")
def profile_state(login: str = Depends(owner_login), c=Depends(conn)):
    """The profile pictures in use, as site-relative paths; empty means the default (none for the owner, the owl)."""
    return _avatar_state(c)


@app.post("/api/profile/avatar")
def profile_avatar(m: AvatarIn, login: str = Depends(owner_login), c=Depends(conn)):
    import time

    from core import db as _db

    got = _data_url(m.image)
    if not got:
        raise HTTPException(422, "choose a picture")
    media, data = got
    if len(data) > 1_000_000:
        raise HTTPException(422, "that picture is too large")
    folder = Path(settings().paths.site_private) / "avatars"  # private site only; never in the public build
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{m.who}.jpg").write_bytes(data)
    _db.kv_set(c, f"avatar.{m.who}", str(int(time.time())))
    return _avatar_state(c)


@app.delete("/api/profile/avatar/{who}")
def profile_avatar_clear(who: str, login: str = Depends(owner_login), c=Depends(conn)):
    """Back to the default: no picture for the owner, the owl for the agent."""
    from core import db as _db

    if who not in AVATARS:
        raise HTTPException(404, "no such picture")
    (Path(settings().paths.site_private) / "avatars" / f"{who}.jpg").unlink(missing_ok=True)
    _db.kv_set(c, f"avatar.{who}", "")
    return _avatar_state(c)
