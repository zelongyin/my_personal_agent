"""Dev, Furniture: the house map and one five-part diagram per piece, drawn as inline SVG from what core/furniture.py
reads in the module files and the code. Presentation only: no model, no writes. The map and the diagrams are drawn
from the files at every site build, never by hand, so they cannot fall behind the house."""
from __future__ import annotations

import datetime as dt
import math
import sqlite3
from html import escape

from core import furniture

W = 360  # every drawing is 360 wide, the width of a phone


def short(title: str) -> str:
    return title.split(" and ")[0].strip()


def fit(text: str, n: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: max(n - 1, 1)].rstrip(" ,;") + "…"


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
        href = f'{p["name"]}.html'
        out.append(f'<a href="{href}"><rect x="{x - 36:.1f}" y="{y - 12:.1f}" width="72" height="24" rx="7" class="{cls}"/>')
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


# ---- one piece ------------------------------------------------------------------------------------------------------

def piece_parts(p: dict, h: dict) -> dict:
    """The five parts of a piece in a few words each, from its module file and its code."""
    m = p["module"] or {}
    trig = m.get("trigger") or {}
    clock = trig.get("clock") if isinstance(trig, dict) else None
    if clock:
        when = furniture.clock_words(clock)
    elif isinstance(trig, dict) and trig.get("owner"):
        when = "your " + ("message" if "message" in str(trig["owner"]) else "tap")
    elif isinstance(trig, dict) and trig.get("build"):
        when = "every site build"
    else:
        when = "nothing"
    srcs = m.get("sources") or {}
    names = list(srcs) if isinstance(srcs, dict) else []
    outside = any(isinstance(v, dict) and v.get("origin") == "outside" for v in (srcs.values() if isinstance(srcs, dict) else []))
    goal = m.get("goal")
    if isinstance(goal, dict):
        prompts = furniture._as_list(goal.get("prompt"))
        g1 = ", ".join(str(x).split("/")[-1].removesuffix(".md") for x in prompts) or "a prompt"
        g2 = "no tools" if str(goal.get("tools", "")).strip() == "none" else "holds tools"
    else:
        g1, g2 = "plain code", "no model"
    acts = p["acts"]
    if not acts:
        a1 = "none outside"
    elif len(acts) == 1:
        a1 = {"tap": "on your tap", "contained": "contained"}.get(acts[0].get("gate"), "no gate")
    else:
        a1 = f"{len(acts)}, gated"
    emits = furniture._kinds(m.get("emits"))
    rec = m.get("record") or {}
    owns = furniture._as_list(rec.get("owns")) if isinstance(rec, dict) else []
    reads = furniture._as_list(rec.get("reads")) if isinstance(rec, dict) else []
    to = [link for link in h["links"] if link["from"] == p["name"]]
    return {"when": when, "sources": ", ".join(names) or "none", "outside": outside, "goal1": g1, "goal2": g2,
            "acts": a1, "emits": ", ".join(emits) or "none yet", "owns": ", ".join(map(str, owns)) or "nothing",
            "reads": ", ".join(map(str, reads)) or "nothing",
            "imports": [link["to"] for link in to if link["via"] == "import"],
            "signals": [f"{link['kind']} to {link['to']}" for link in to if link["via"] == "signal"]}


def piece_diagram(p: dict, h: dict) -> str:
    """The same five-part picture for every piece: trigger and sources on the left, the goal above, the record below,
    actions and signals on the right, and what it talks to underneath."""
    k = piece_parts(p, h)
    st = {"standard": "fu-node", "beta": "fu-node fu-beta", "retiring": "fu-node fu-old"}.get(p["status"], "fu-node fu-flag")
    talks = ([f"imports {x}" for x in k["imports"]] + k["signals"]) or ["nothing"]
    bad = bool(k["imports"])
    out = [f'<svg class="fu-part" viewBox="0 0 {W} 350" role="img" aria-label="{escape(_part_label(p, k))}">',
           '<defs><marker id="fu-b" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           '<path d="M0 0L10 5L0 10z" fill="context-stroke"/></marker></defs>',
           '<g class="fu-box">',
           '<rect x="110" y="6" width="140" height="46" rx="8"/>',
           '<rect x="4" y="78" width="96" height="46" rx="8"/>',
           f'<rect x="4" y="150" width="96" height="46" rx="8"{" stroke-dasharray=\"4 3\"" if k["outside"] else ""}/>',
           '<rect x="262" y="78" width="94" height="46" rx="8"/>',
           f'<rect x="262" y="150" width="94" height="46" rx="8"{" class=\"fu-acc\"" if k["emits"] != "none yet" else ""}/>',
           '<rect x="56" y="222" width="240" height="54" rx="8"/>',
           f'<rect x="232" y="290" width="124" height="56" rx="8"{" class=\"fu-bad\"" if bad else ""}/>',
           "</g>",
           f'<rect x="120" y="74" width="120" height="124" rx="10" class="{st}"/>',
           '<g class="fu-arrow">',
           '<path d="M180 52V71" marker-end="url(#fu-b)"/>',
           '<path d="M100 101H117" marker-end="url(#fu-b)"/>',
           '<path d="M100 173H117" marker-end="url(#fu-b)"/>',
           '<path d="M240 101H259" marker-end="url(#fu-b)"/>',
           '<path d="M240 173H259" marker-end="url(#fu-b)"/>',
           '<path d="M180 201V219" marker-start="url(#fu-b)" marker-end="url(#fu-b)"/>',
           f'<path d="M294 196V287" marker-end="url(#fu-b)"{" class=\"fu-imp\"" if bad else ""}/>',
           "</g>",
           _t(180, 24, "GOAL", "k"), _t(180, 41, fit(f"{k['goal1']}, {k['goal2']}", 24)),
           _t(52, 96, "TRIGGER", "k"), _t(52, 113, fit(k["when"], 15)),
           _t(52, 168, "SOURCES", "k"), _t(52, 185, fit(k["sources"] + (", outside" if k["outside"] else ""), 15)),
           _t(180, 132, fit(short(p["title"]), 15), "b"),
           _t(180, 150, fit(f"{len(p['debt'])} debt" if p["debt"] else p["status"], 15)),
           _t(309, 96, "ACTIONS", "k"), _t(309, 113, fit(k["acts"], 15)),
           _t(309, 168, "SIGNALS", "k"), _t(309, 185, fit(k["emits"], 15)),
           _t(176, 239, "RECORD", "k"), _t(176, 254, fit("owns " + k["owns"], 40)), _t(176, 269, fit("reads " + k["reads"], 40)),
           _t(294, 307, "TALKS TO", "k")]
    for i, line in enumerate(talks[:2]):
        out.append(_t(294, 322 + 14 * i, fit(line, 20)))
    if len(talks) > 2:
        out[-1] = _t(294, 336, fit(f"{talks[1]} +{len(talks) - 2}", 20))
    out.append("</svg>")
    return "".join(out)


def _part_label(p: dict, k: dict) -> str:
    return (f"{p['title']} as a five-part module. Trigger: {k['when']}. Sources: {k['sources']}. Goal: {k['goal1']}, "
            f"{k['goal2']}. Record: owns {k['owns']}, reads {k['reads']}. Actions: {k['acts']}. Signals: {k['emits']}. "
            f"Talks to: {', '.join(['imports ' + x for x in k['imports']] + k['signals']) or 'nothing'}.")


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
    spend = costs(conn, h)
    for p in h["pieces"]:
        p["diagram"] = piece_diagram(p, h)
        p["parts"] = piece_parts(p, h)
        p["cost"] = spend.get(p["name"])
        p["clock_words"] = furniture.clock_words(p["app"].get("schedule"))
    h["map"] = house_map(h)
    h["groups"] = by_rule(h["debt"])
    h["new"] = [v for v in h["debt"] if v.get("state") == "new"]
    return h
