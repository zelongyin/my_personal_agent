"""Dev, Furniture: the house map, and for each piece a chart of its five parts, a flowchart of how it works inside and
its settings, all drawn from what core/furniture.py reads in the module files, app.yaml and the code. Presentation
only: no model, no writes. Nothing here is drawn by hand, so the pages cannot fall behind the house."""
from __future__ import annotations

import datetime as dt
import math
import re
import sqlite3
from html import escape

from core import furniture, phases

W = 360  # the map is 360 wide, the width of a phone

GATE_WORDS = {"tap": "only after your tap", "contained": "on its own, but only into a place set aside for the house"}
ORIGIN_WORDS = {"outside": "From outside the house, so it is only ever read as data.", "owner": "Yours.",
                "house": "Written by the house."}
MODE_WORDS = {"contained": "It acts on its own, but only into a place set aside for the house",
              "draft": "Each one waits for your tap"}
STATUS_WORDS = {"standard": "It meets the house's standard.", "beta": "A trial piece, still changing.",
                "flagged": "It breaks the house's standard in places, listed under Debt with their fixes.",
                "retiring": "It is being phased out."}
NAMES = {"icloud": "iCloud", "gmail": "Gmail", "arxiv": "arXiv", "github": "GitHub", "google calendar": "Google Calendar",
         "hacker news": "Hacker News", "twelve data": "Twelve Data", "alpha vantage": "Alpha Vantage"}
HIDDEN_SETTINGS = {"name", "title", "entry", "pages"}


def short(title: str) -> str:
    return title.split(" and ")[0].strip()


def fit(text: str, n: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: max(n - 1, 1)].rstrip(" ,;:") + "…"


def words(text: str, n: int) -> str:
    """At most n characters, cut at a word, for a box's very short summary."""
    text = " ".join(str(text or "").split())
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0].rstrip(" ,;:")
    return (cut or text[: n - 1]) + "…"


def cap(s: str) -> str:
    s = str(s or "").strip()
    return s[:1].upper() + s[1:]


def you(s: str) -> str:
    """Module files speak of the owner; the page speaks to them."""
    s = str(s or "")
    for a, b in (("The owner's", "Your"), ("the owner's", "your"), ("The owner", "You"), ("the owner", "you")):
        s = s.replace(a, b)
    return s


def name_of(s: str) -> str:
    s = str(s)
    for a in ("owner's ", "owner "):
        if s.lower().startswith(a):
            return "Your " + s[len(a):]
    return NAMES.get(s.lower(), cap(s))


def plain_clock(s) -> str:
    w = furniture.clock_words(s)
    m = re.fullmatch(r"every (\d+) min", w)
    if m:
        return f"Every {m.group(1)} minutes"
    m = re.fullmatch(r"daily (\d\d:\d\d)", w)
    if m:
        return f"Every day at {m.group(1)}"
    return cap(w)


def _t(x, y, text, cls="t", anchor="middle", extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="{cls}"{extra}>{escape(str(text))}</text>'


def costs(conn: sqlite3.Connection | None, h: dict | None = None, days: int = 7) -> dict[str, dict]:
    """Spending per piece over the last `days` days: {piece: {usd, runs}}, from the frame's cost ledger plus any cost
    table of its own that a piece declares in its module file (record.costs, a table it owns with cost_usd, created_at)."""
    if conn is None:
        return {}
    since = (dt.datetime.now(dt.UTC) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
    out: dict[str, dict] = {}
    try:
        for r in conn.execute("SELECT app, SUM(cost_usd), COUNT(*) FROM runs WHERE started_at > ? GROUP BY app", (since,)):
            out[r[0]] = {"usd": float(r[1] or 0), "runs": int(r[2])}
    except sqlite3.Error:
        return {}
    for p in (h or {}).get("pieces", []):
        rec = (p["module"] or {}).get("record") or {}
        table = rec.get("costs") if isinstance(rec, dict) else None
        owns = furniture._as_list(rec.get("owns")) if isinstance(rec, dict) else []
        if not table or table not in owns or table not in h["tables"]:  # only a table the piece owns and the schema knows
            continue
        try:
            usd, n = conn.execute(f"SELECT SUM(cost_usd), COUNT(*) FROM {table} WHERE created_at > ?", (since,)).fetchone()
        except sqlite3.Error:
            continue
        mine = out.setdefault(p["name"], {"usd": 0.0, "runs": 0})
        mine["usd"] += float(usd or 0)
        mine["runs"] += int(n or 0)
    return out


# ---- the house map --------------------------------------------------------------------------------------------------

def house_map(h: dict) -> str:
    """The pieces on a ring around the frame, above the record. Solid accent curves are signals; dashed red curves are
    one piece importing another's code. Faint lines from the centre are the pieces the frame names."""
    pieces = ring_order(h["pieces"], h["links"])
    n = len(pieces) or 1
    cx, cy, rx, ry = W / 2, 166, 142, 118  # an ellipse, so neighbours at the top and bottom keep a gap
    pos = {}
    for i, p in enumerate(pieces):
        a = -math.pi / 2 + 2 * math.pi * i / n
        pos[p["name"]] = (cx + rx * math.cos(a), cy + ry * math.sin(a))
    out = [f'<svg class="fu-map" viewBox="0 0 {W} 380" role="img" aria-label="{escape(_map_label(h))}">',
           '<defs><marker id="fu-a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
           '<path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker></defs>']
    for p in pieces:  # the frame naming a piece: a faint spoke
        if p["framed"]:
            x, y = pos[p["name"]]
            out.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{x:.1f}" y2="{y:.1f}" class="fu-spoke"/>')
    for link in h["links"]:
        if link["from"] not in pos or link["to"] not in pos:
            continue
        (x1, y1), (x2, y2) = pos[link["from"]], pos[link["to"]]
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        qx, qy = cx + (mx - cx) * 0.35, cy + (my - cy) * 0.35
        sx, sy = _toward(x1, y1, qx, qy, 15)
        ex, ey = _toward(x2, y2, qx, qy, 17)
        cls = "fu-sig" if link["via"] == "signal" else "fu-imp"
        out.append(f'<path d="M{sx:.1f} {sy:.1f}Q{qx:.1f} {qy:.1f} {ex:.1f} {ey:.1f}" class="{cls}" marker-end="url(#fu-a)"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="34" class="fu-frame"/>')
    out.append(_t(cx, cy - 2, "Frame", "b"))
    c = h["counts"]
    out.append(_t(cx, cy + 13, f"names {c['framed']}", "s"))
    for p in pieces:
        x, y = pos[p["name"]]
        cls = {"standard": "fu-node", "beta": "fu-node fu-beta", "retiring": "fu-node fu-old"}.get(p["status"], "fu-node fu-flag")
        out.append(f'<a href="{p["name"]}.html"><rect x="{x - 36:.1f}" y="{y - 12:.1f}" width="72" height="24" rx="7" class="{cls}"/>')
        out.append(_t(x, y + 4, fit(short(p["title"]), 12), "n"))
        if p["debt"]:
            out.append(f'<circle cx="{x + 33:.1f}" cy="{y - 11:.1f}" r="8" class="fu-badge"/>')
            out.append(_t(x + 33, y - 7.5, len(p["debt"]), "bn"))
        out.append("</a>")
    out.append(f'<rect x="14" y="334" width="{W - 28}" height="36" rx="8" class="fu-rec"/>')
    out.append(_t(W / 2, 351, "RECORD", "k"))
    out.append(_t(W / 2, 364, f"{len(h['tables'])} tables and the owner's files", "s"))
    out.append("</svg>")
    return "".join(out)


def ring_order(pieces: list[dict], links: list[dict]) -> list[dict]:
    """Pieces in ring order, linked ones side by side: start from the most linked piece, then keep adding the piece most
    linked to the last one placed. Pieces with no links end up together. Deterministic, and it names no piece."""
    names = [p["name"] for p in pieces]
    adj: dict[str, dict[str, int]] = {n: {} for n in names}
    for link in links:
        a, b = link["from"], link["to"]
        if a in adj and b in adj and a != b:
            adj[a][b] = adj[a].get(b, 0) + 1
            adj[b][a] = adj[b].get(a, 0) + 1
    if not names:
        return []
    deg = {n: sum(adj[n].values()) for n in names}
    order = [max(sorted(names), key=lambda n: deg[n])]
    left = set(names) - set(order)
    while left:
        last = order[-1]
        nxt = max(sorted(left), key=lambda n: (adj[n].get(last, 0), sum(adj[n].get(o, 0) for o in order), deg[n]))
        order.append(nxt)
        left.remove(nxt)
    by = {p["name"]: p for p in pieces}
    return [by[n] for n in order]


def _toward(x, y, tx, ty, d):
    dx, dy = tx - x, ty - y
    L = math.hypot(dx, dy) or 1
    return x + dx / L * d, y + dy / L * d


def _map_label(h: dict) -> str:
    c = h["counts"]
    return (f"The house map: {c['pieces']} pieces on a ring around the frame, above the record. {c['signals']} signals and "
            f"{c['imports']} code imports link the pieces, and the frame names {c['framed']} of them. "
            "Red outlines are flagged pieces, a badge counts a piece's debt.")


# ---- one piece: its five parts in plain words ----------------------------------------------------------------------

def ports(p: dict, h: dict, notes: dict[str, str]) -> list[dict]:
    """The chart's boxes, in order: each with a label, a very short summary for the box and the full plain-language
    detail for the box that opens when it is tapped."""
    m = p["module"] or {}
    k = furniture
    out = []

    trig = m.get("trigger") or {}
    trig = trig if isinstance(trig, dict) else {}
    sched, clock = p["app"].get("schedule"), trig.get("clock")
    body, s = [], ""
    if sched:
        s = plain_clock(sched)
        body.append(f"{s}, on its timer ({sched} in app.yaml).")
    elif clock:
        s = "Its own loop" if "loop" in str(clock) else fit(cap(clock), 26)
        body.append(cap(you(clock)) + ".")
    owner = [you(x) for x in k._as_list(trig.get("owner"))]
    if owner:
        s = s or "When you act"
        body.append(("Also when you act: " if sched or clock else "When you act: ") + "; ".join(owner) + ".")
    for x in k._as_list(trig.get("signals")):
        senders = sorted({link["from"] for link in h["links"] if link.get("kind") == x and link["to"] == p["name"]})
        body.append(f"And when it hears {x}" + (f" from {', '.join(senders)}" if senders else "") + ".")
    if trig.get("build"):
        s = s or "Every site build"
        body.append("On every site build.")
    out.append({"id": "trigger", "label": "Trigger", "short": [s or "Nothing yet"], "title": "What starts it", "body": body or ["Nothing starts it yet."]})

    srcs = m.get("sources") or {}
    srcs = srcs if isinstance(srcs, dict) else {}
    items = [(n, spec if isinstance(spec, dict) else {}) for n, spec in srcs.items()]
    outside = [n for n, spec in items if spec.get("origin") == "outside"]
    names = ", ".join(name_of(n) for n, _ in items)
    s = "Nothing outside" if not items else (names if len(names) <= 30 else f"{len(outside)} from outside" if outside else f"{len(items)} sources")
    body = [f"{name_of(n)}: {you(spec.get('access', ''))}. {ORIGIN_WORDS.get(spec.get('origin'), '')}".strip() for n, spec in items]
    if outside:
        body.append("Text from outside reaches a model only as data, and that model holds no tools.")
    out.append({"id": "sources", "label": "Sources", "short": [s], "title": "What it reads from outside its own record",
                "body": body or ["It reads nothing from outside its own record."], "cls": "fp-out" if outside else ""})

    goal = m.get("goal")
    if isinstance(goal, dict):
        does = you(goal.get("does") or "Asks a model")
        prompts = k._as_list(goal.get("prompt"))
        tools = str(goal.get("tools", "")).strip()
        body = [cap(does) + ".",
                "The model holds no tools: it reads what it is given and answers." if tools == "none" else f"Tools: {you(tools)}.",
                "Prompt: " + ", ".join(str(x) for x in prompts) + "." if prompts else ""]
        if goal.get("output"):
            body.append("Its answer is checked: " + you(goal["output"]) + ".")
        out.append({"id": "goal", "label": "Goal", "short": [words(cap(does), 60)], "title": "What its model is asked",
                    "body": [b for b in body if b], "cls": "fp-acc"})
    else:
        out.append({"id": "goal", "label": "Goal", "short": ["No model, plain code"], "title": "What its model is asked",
                    "body": ["No model is asked anything. Plain code does all the work."]})

    acts = p["acts"]
    if acts:
        first = words(cap(you(acts[0]["what"])), 26)
        s = [first] + ([f"and {len(acts) - 1} more"] if len(acts) > 1 else [])
        body = []
        for a in acts:
            line = f"{cap(you(a['what']))}, {GATE_WORDS.get(a.get('gate'), 'with no gate, which is debt')}."
            if a.get("ledger"):
                line += f" Every change is kept in {a['ledger']}."
            body.append(line)
    else:
        s, body = ["Nothing outside"], ["It changes nothing outside the house. It only writes its own records."]
    out.append({"id": "acts", "label": "Actions", "short": s, "title": "What it does outside the house", "body": body})

    emits, listens = k._kinds(m.get("emits")), k._kinds(m.get("listens"))
    body = []
    for x in emits:
        spec = (m.get("emits") or {}).get(x) if isinstance(m.get("emits"), dict) else {}
        to = sorted({link["to"] for link in h["links"] if link.get("kind") == x and link["from"] == p["name"]})
        line = f"Sends {x}" + (f" to {', '.join(to)}" if to else ", which nobody hears yet")
        if isinstance(spec, dict) and spec.get("to"):
            line += f": {you(spec['to'])}"
        body.append(line + ".")
    for x in listens:
        spec = k._listen_spec(m.get("listens"), x)
        frm = sorted({link["from"] for link in h["links"] if link.get("kind") == x and link["to"] == p["name"]})
        line = f"Hears {x}" + (f" from {', '.join(frm)}" if frm else "")
        if spec.get("does"):
            line += f": {you(spec['does'])}"
        line += ". " + MODE_WORDS.get(spec.get("mode", "draft"), "")
        if spec.get("daily_cap"):
            line += f", at most {spec['daily_cap']} a day"
        body.append(line + ".")
    s = ([f"Sends {', '.join(emits)}"] if emits else []) + ([f"Hears {', '.join(listens)}"] if listens else [])
    out.append({"id": "signals", "label": "Signals", "short": s or ["None yet"], "title": "How it starts other pieces, and they it",
                "body": body or ["It does not signal other pieces, and none signal it."], "cls": "fp-acc" if s else ""})

    rec = m.get("record") or {}
    rec = rec if isinstance(rec, dict) else {}
    owns, reads, frame = (k._as_list(rec.get(x)) for x in ("owns", "reads", "frame"))
    def lines(xs):
        return [f"{x}: {you(notes[x])}" if notes.get(x) else (f"{x}, a file or folder" if "/" in str(x) or "." in str(x) else str(x)) for x in xs]
    body = []
    if owns:
        body += ["Keeps, and nobody else writes:"] + [f"• {line}" for line in lines(owns)]
    if reads:
        body += ["Reads:"] + [f"• {line}" for line in lines(reads)]
    if frame:
        body += ["Uses the frame's shared tables, through the frame's own functions:"] + [f"• {line}" for line in lines(frame)]
    s = f"Keeps {len(owns)}, reads {len(reads)}" if owns or reads else "Nothing of its own"
    out.append({"id": "record", "label": "Record", "short": [s], "title": "What it keeps and reads in the record",
                "body": body or ["It keeps nothing and reads nothing of the record."]})

    imports = p["facts"]["imports"]
    partners = sorted({link["to"] if link["from"] == p["name"] else link["from"] for link in h["links"]
                       if link["via"] == "signal" and p["name"] in (link["from"], link["to"])})
    plans = {v.get("subject"): v.get("plan", "") for v in p["debt"] if v["kind"] == "imports-piece"}
    body = [f"It uses {x}'s code directly, which the standard counts as debt." + (f" The fix: {plans[x]}" if plans.get(x) else "")
            for x in imports]
    body += [f"It talks to {x} by signal, through the record." for x in partners]
    if imports:
        s, cls = ["Uses the code of " + ", ".join(imports)], "fp-bad"
    elif partners:
        s, cls = ["By signal: " + ", ".join(partners)], "fp-acc"
    else:
        s, cls = ["No other piece directly"], ""
    out.append({"id": "talks", "label": "Talks to", "short": s, "title": "Which pieces it is tied to",
                "body": body or ["It talks to no other piece directly. It may read their tables, which is allowed when declared."], "cls": cls})
    return out


def centre(p: dict) -> dict:
    m = p["module"] or {}
    n = len(p["debt"])
    body = [cap(you(m.get("purpose", "It has no module file yet."))), STATUS_WORDS.get(p["status"], "")]
    if n:
        body.append(f"{n} debt entr{'ies' if n != 1 else 'y'}, listed under Debt below with the plan for each.")
    return {"id": "piece", "label": short(p["title"]), "short": [f"{n} debt" if n else p["status"]], "title": p["title"], "body": body}


def flow(p: dict) -> list[dict]:
    steps = furniture.flow_steps((p["module"] or {}).get("flow"))
    return [{"kind": s["kind"], "label": furniture.FLOW_KINDS.get(s["kind"], "Step"), "text": cap(you(s["text"]))} for s in steps]


def fmt(v) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    if v is None:
        return "none"
    if isinstance(v, list):
        if not v:
            return "none"
        if all(isinstance(x, dict) for x in v):
            names = [str(x.get("label") or x.get("name") or x.get("kind") or next(iter(x.values()), "")) for x in v]
            return ", ".join(f"{n} ×{names.count(n)}" if names.count(n) > 1 else n for n in dict.fromkeys(names))
        return ", ".join(fmt(x) for x in v)
    return str(v)


def settings(p: dict) -> list[dict]:
    """The piece's app.yaml, every setting with its value and the comment written beside it."""
    def rows(items):
        out = []
        for r in items:
            if r["key"] in HIDDEN_SETTINGS:
                continue
            label = cap(r["key"].replace("_", " "))
            value = fmt(r["value"])
            if r["key"] == "schedule" and r["value"]:
                value = f"{plain_clock(r['value'])} ({r['value']})"
            out.append({"label": label, "value": value, "note": r["note"], "children": rows(r["children"])})
        return out
    return rows(furniture.app_settings(p["dir"] / "app.yaml"))


# ---- the page's view of the house ----------------------------------------------------------------------------------

RULE_NAMES = {2: "Defined by its module file", 3: "One purpose", 4: "Signals, not imports", 5: "One writer per table",
              6: "A frame that names no piece", 9: "Actions behind a gate"}


def by_rule(debt: list[dict]) -> list[dict]:
    groups: dict[int, list[dict]] = {}
    for v in debt:
        groups.setdefault(int(v.get("rule") or 0), []).append(v)
    return [{"rule": r, "name": RULE_NAMES.get(r, "Other"), "items": sorted(items, key=lambda v: (v["piece"], v.get("subject", "")))}
            for r, items in sorted(groups.items())]


def view(conn: sqlite3.Connection | None = None, **paths) -> dict:
    """The house for the Furniture pages; `paths` (apps, core, schema, debt_path) point a test at its own folders."""
    h = furniture.house(**paths)
    notes = furniture.table_notes(paths.get("schema", furniture.SCHEMA))
    spend = costs(conn, h)
    for p in h["pieces"]:
        p["ports"] = {x["id"]: x for x in ports(p, h, notes)}
        p["centre"] = centre(p)
        p["flow"] = flow(p)
        p["settings"] = settings(p)
        p["cost"] = spend.get(p["name"])
        p["clock_words"] = furniture.clock_words(p["app"].get("schedule"))
    # phases (core/phases.py): the owner's taps win over the file's starting phase; use = page opens, taps and runs lately
    live = {x["name"]: x for x in phases.listing(conn)}
    ran = costs(conn, h, days=phases.USE_DAYS)
    for p in h["pieces"]:
        st = live.get(p["name"]) or {}
        p["phase"], p["off"], p["since"] = st.get("phase") or p["phase"], bool(st.get("off")), st.get("since")
        u = st.get("use") or {}
        p["use"] = {"opens": u.get("opens", 0), "taps": u.get("taps", 0), "runs": (ran.get(p["name"]) or {}).get("runs", 0)}
    h["phases"] = sorted(h["pieces"], key=lambda p: (p["phase"] != "trial", -(p["use"]["opens"] + p["use"]["taps"]), p["title"]))
    h["use_days"] = phases.USE_DAYS
    h["map"] = house_map(h)
    h["groups"] = by_rule(h["debt"])
    h["new"] = [v for v in h["debt"] if v.get("state") == "new"]
    return h
