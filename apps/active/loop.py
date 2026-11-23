"""The owl's loop: it notices new information and works through it a piece at a time.

It runs as one background thread inside the private API process (pa-api, started by core/web/serve.py), so it needs no
timer of its own: every `poll_seconds` it checks whether a run finished (a mail check, a calendar sync, the digest...),
and every `clock_minutes` it looks anyway (events starting soon, to-dos due). New or changed items open an update; the
update is explored one step at a time until the owl says it is done, or a cap is reached. While the mode is off the
loop only sleeps. A file lock keeps it to one loop per house even if a second API is started by hand.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import os
import threading
import time

from core.config import ROOT

from . import compare, distill, reminders, sources, store, think
from . import reply as _reply  # noqa: F401  (loaded with the loop at API start, so a running API never mixes old and new code)

LOCK = ROOT / "data" / "active.lock"
_state = {"last_run": None, "last_clock": None}


def quiet(now: dt.datetime, c: dict) -> bool:
    q = store.sub(c, "loop").get("quiet_hours") or []
    if len(q) != 2:
        return False
    t = now.astimezone(store.tz()).strftime("%H:%M")
    a, b = str(q[0]), str(q[1])
    return (a <= t < b) if a <= b else (t >= a or t < b)


def _last_run(conn) -> int:
    r = conn.execute("SELECT MAX(id) FROM runs WHERE finished_at IS NOT NULL").fetchone()
    return int(r[0] or 0)


def _refs(update: dict | None, items: list[dict]) -> list[dict]:
    """Give new items refs that continue the update's own numbering (m1, m2 … per kind)."""
    taken = {it["ref"] for it in (update or {}).get("items", [])}
    out = []
    for it in items:
        p = sources.PREFIX.get(it["kind"], "x")
        n = 1
        while f"{p}{n}" in taken:
            n += 1
        it = {k: v for k, v in it.items() if k != "rank"}
        it["ref"] = f"{p}{n}"
        taken.add(it["ref"])
        out.append(it)
    return out


def notice(conn, now: dt.datetime, c: dict) -> dict | None:
    """Collect what is new; add it to the open update or open one. Returns the update, or None when nothing is new."""
    new = sources.fresh(conn, sources.collect(conn, now))
    u = store.open_update(conn)
    if u:
        have = {it["key"] for it in u["items"]}
        new = [it for it in new if it["key"] not in have]
    if not new:
        return None
    kinds = sorted({it["kind"] for it in new})
    if not [it for it in new if not it.get("minor")]:  # only low-priority things: note them as seen, say nothing
        store.mark_seen(conn, new)
        return None
    loop = store.sub(c, "loop")
    urgent = any(it.get("rank", 0) >= float(loop.get("urgent_rank", 80)) and not it.get("minor") for it in new)
    if u:
        u["items"] = u["items"] + _refs(u, new)
        u["trigger"] = ", ".join(sorted(set((u.get("trigger") or "").split(", ")) | set(kinds) - {""}))
        if urgent:  # something that can't wait pulls the next step forward
            u["next_at"] = store.iso(min(store.parse(u.get("next_at")) or now, now))
        store.save_update(conn, u)
        return u
    start = now
    last = store.last_finished(conn)
    gap = dt.timedelta(minutes=int(loop.get("min_gap_minutes", 45)))
    if not urgent and last and now - last < gap:  # a few messages a day: let news gather between batches
        start = last + gap
    return store.new_update(conn, ", ".join(kinds), _refs(None, new), start)


def _hear(conn) -> None:
    """Deliver the signals waiting for the owl (a briefing written while the mode was off). Never stops a look."""
    try:
        from core import signals
        signals.deliver(conn, to="active", log=lambda *_: None)
    except Exception:  # noqa: BLE001
        pass


def tick(conn, now: dt.datetime | None = None, thinker=None, c: dict | None = None, force: bool = False, shadow=None,
         provider=None) -> dict:
    """One look: notice new things (when a run finished, the clock says so, or `force`), then take a due step.
    `thinker` (and `shadow`) are used as given; otherwise `provider(model)` builds them, the speaking and the shadow
    model coming from compare.arms (a trial alternates them by batch). Returns what happened, for logs and tests."""
    c = c or store.cfg()
    now = now or store.utcnow()
    if not store.is_on(conn):
        return {"did": "off"}
    _hear(conn)  # signals for the owl (the morning briefing), before quiet hours: saying the briefing is not speaking up
    if quiet(now, c) and not force:
        return {"did": "quiet"}
    loop = store.sub(c, "loop")
    run = _last_run(conn)
    clock = _state["last_clock"]
    due_clock = clock is None or now - clock >= dt.timedelta(minutes=int(loop.get("clock_minutes", 5)))
    if force or run != _state["last_run"] or due_clock:
        _state["last_run"], _state["last_clock"] = run, now
        notice(conn, now, c)
    u = store.open_update(conn)
    if not u:
        return {"did": "nothing"}
    nxt = store.parse(u.get("next_at")) or now
    if nxt > now and not force:
        return {"did": "waiting", "update": u["id"], "next_at": u.get("next_at")}
    owner = store.last_owner_at(conn)
    hold = dt.timedelta(seconds=int(loop.get("hold_after_owner_seconds", 90)))
    if owner and now - owner < hold and not force:  # the owner is talking: don't cut in
        u["next_at"] = store.iso(owner + hold)
        store.save_update(conn, u)
        return {"did": "holding", "update": u["id"]}
    lim, day, trial = store.sub(c, "limits"), store.today(conn, now), compare.trial(c, now)
    cap = float((trial or {}).get("cost_cap_usd_day") or lim.get("cost_cap_usd_day", 0.3))  # a trial runs two models: its own cap
    free = store.uncapped(conn, now)  # "no cap today": the dollar caps wait until midnight; the count cap stays
    over = compare.budget(conn, c, now) == "over" and not free
    if over or day["pieces"] >= int(lim.get("pieces_per_day", 30)) or (day["think_usd"] >= cap and not free):
        store.mark_seen(conn, u["items"])
        store.close_update(conn, u, "budget")
        return {"did": "budget", "update": u["id"], "why": "trial budget spent" if over else "daily cap"}
    if thinker is None:
        live, second = compare.arms(c, u["id"], now)
        get = provider or (lambda m: think.make_thinker(False, c, m))
        thinker, shadow = get(live), (get(second) if second else None)
    out = think.step(conn, u, thinker, c, now, shadow=shadow)
    return {"did": "step", "update": u["id"], **out}


def _main(log=print) -> None:
    from core import db

    LOCK.parent.mkdir(parents=True, exist_ok=True)
    fh = open(LOCK, "w")  # noqa: SIM115  (held for the life of the thread)
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        log("active: another loop holds data/active.lock; this one stays idle")
        return
    conn = db.connect()
    db.init(conn)
    cache: dict[tuple, object] = {}
    log("active: loop started")
    while True:
        c = store.cfg()

        def provider(model: str, c: dict = c):  # one client per model and setting; a change in app.yaml takes effect here
            key = (model, c.get("effort"), c.get("max_tokens"), c.get("fallbacks"))
            if key not in cache:
                cache[key] = think.make_thinker(False, c, model)
            return cache[key]
        try:
            compare.ended(conn, c, log=log)  # one push when a trial's period is over, whether or not the mode is on
            reminders.send_due(conn, log=log)  # reminders the owner booked go at their time, mode on or off
            if store.is_on(conn):
                distill.maybe(conn, c, log=log)  # enough ratings waiting: fold them into the memory (one call)
                out = tick(conn, c=c, provider=provider)
                if out.get("did") == "step":
                    log(f"active: update {out.get('update')} ({out.get('model')}) → {out.get('outcome')}"
                        + (f": {out.get('say')}" if out.get("say") else f" ({out.get('why') or out.get('next')})"))
                    continue  # a step may be followed at once by the next one when it is due
        except Exception as e:  # noqa: BLE001  (the loop must outlive any one bad look)
            log(f"active: look failed: {type(e).__name__}: {e}")
        time.sleep(int(store.sub(c, "loop").get("poll_seconds", 30)))


def start_background(log=print) -> threading.Thread | None:
    """Start the loop thread (pa-api calls this once). PA_ACTIVE_LOOP=0 keeps it from starting."""
    if os.environ.get("PA_ACTIVE_LOOP", "1") == "0":
        return None
    t = threading.Thread(target=_main, kwargs={"log": log}, name="active-agent", daemon=True)
    t.start()
    return t
