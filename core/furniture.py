"""The furniture as the house sees it: each piece's module file (apps/<piece>/module.md) read beside what its code does,
and the module standard's checks run over both (agent/CONSTITUTION.md, wiki/notes/module-standard.md).

Plain code: no model, no network, no writes. It finds pieces by their folders and names none of them. The wiki renders
the result as Dev, Furniture on every site build, so the page follows every change to the house.

Today's violations are listed in apps/debt.yaml. A violation found here and listed there is known debt; one that is not
listed is new; an entry that no longer matches anything is fixed and should be deleted, so the list only shrinks. Where an
entry records a count (`lines`, for the frame naming a piece), the count may only fall: more lines is new debt, fewer
lines asks for the entry to be lowered.
"""
from __future__ import annotations

import datetime as dt
import re
import subprocess
from pathlib import Path

import yaml

from core.config import ROOT

APPS = ROOT / "apps"
CORE = ROOT / "core"
SCHEMA = CORE / "db" / "schema.sql"
DEBT = APPS / "debt.yaml"

FIELDS = ("name", "purpose", "status", "trigger", "sources", "goal", "record", "acts", "emits", "listens", "shows", "budget")
STATUSES = ("standard", "beta", "flagged", "retiring")
PHASES = ("trial", "workhorse")  # the phase a piece started as; the owner's taps since are in the record (core/phases.py)
GATES = ("tap", "contained")
MODES = ("draft", "contained")
ORIGINS = ("owner", "house", "outside")
# The steps of a piece's flow (module file, flow:), each drawn as one box of its internal flowchart.
FLOW_KINDS = {"fetch": "Fetch", "model": "Model", "code": "Code", "save": "Save", "signal": "Signal", "show": "Show",
              "tell": "Notify", "act": "Act", "wait": "You"}
SIZE_WARN = 1500  # lines of Python, tests excluded: above this a piece is worth a look, never flagged on size alone

# The frame's own tables: the house-wide stores every piece uses. Pieces write them through the frame's functions,
# never with their own SQL (constitution, rule 5). Every other table belongs to the one piece that declares it.
FRAME_TABLES = frozenset({"schema_version", "apps", "items", "embeddings", "runs", "scores", "feedback", "jobs", "inbox",
                          "conversation", "profile_versions", "source_state", "notes", "push_subscriptions", "push_log", "kv",
                          "feedback_uses",
                          "signals", "signal_outcomes"})  # written only through core/signals.py (send, deliver)  # receipts for the owner's feedback, written through core/feedback_uses.used

# Which constitution rule each kind of violation breaks, and its words on the page.
RULES = {
    "no-module": (2, "has no module file"),
    "missing-field": (2, "its module file has no {subject}"),
    "bad-field": (2, "its module file has an unclear {subject}"),
    "name-mismatch": (2, "its module file is named {subject}"),
    "clock-mismatch": (2, "its module file says the clock is {subject}, app.yaml says otherwise"),
    "undeclared-model": (2, "calls a model but declares no goal"),
    "prompt-missing": (2, "its goal names {subject}, which does not exist"),
    "reads-undeclared": (2, "reads `{subject}` without declaring it"),
    "imports-piece": (4, "imports the code of {subject}"),
    "signal-unmatched": (4, "{subject}"),
    "signal-mismatch": (2, "its signals differ from its module file: {subject}"),
    "writes-unowned": (5, "writes `{subject}`, which is not its table"),
    "table-two-owners": (5, "`{subject}` is claimed by more than one owner"),
    "table-no-owner": (5, "`{subject}` has no owner"),
    "frame-names-piece": (6, "the frame names {subject}"),
    "frame-writes-piece-table": (5, "the frame writes `{subject}`, a piece's table"),
    "routes-mismatch": (2, "its routes differ from its module file: {subject}"),
    "route-two-owners": (2, "`{subject}` is answered by more than one owner"),
    "act-no-gate": (9, "an action in the world has no tap or contained gate: {subject}"),
}
WARNINGS = {
    "size": "is {subject} lines of code; worth a look for a second job",
    "purpose-and": "its purpose has an \"and\": one job or two?",
    "owns-unused": "declares `{subject}` but never writes it",
    "status-optimistic": "says it is standard but has {subject} debt",
    "status-stale": "says it is flagged but has no debt of its own",
    "no-flow": "has no flow yet, so its page has no flowchart",
    "no-show-step": "builds pages, but its flow has no show step",
    "no-goal-words": "its goal has no does: line, so its page cannot say it in plain words",
    "no-notes": "has no design note: list one under `notes:` (wiki/notes/)",
    "note-missing": "lists the note `{subject}`, which is not there",
    "notes-behind": "changed its {subject}, and none of its notes was touched since",
}
NOTE_KINDS = ("no-notes", "note-missing", "notes-behind")  # rule 2's notes clause (owner, 2026-12-04): only a reader can judge a note
NOTES_SINCE = "2026-12-04"  # commits before the clause are not judged
NOTE_FIELDS = {"record": "tables", "routes": "routes", "emits": "signals", "listens": "signals"}

# SQL keywords are matched in capitals only: the code writes SQL that way, and `from apps.x import` must not read as a query.
_WRITE = re.compile(r"\b(?:INSERT(?:\s+OR\s+[A-Z]+)?\s+INTO|REPLACE\s+INTO|UPDATE|DELETE\s+FROM)\s+([a-z_][a-z0-9_]*)")
_READ = re.compile(r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*)")
_IMPORT = re.compile(r"^\s*(?:from\s+apps\.([a-z_0-9]+)|import\s+apps\.([a-z_0-9]+)|from\s+apps\s+import\s+([a-z_0-9]+))", re.M)
_MODEL = re.compile(r"\bcore\.llm\b|from core import llm|\banthropic\b|ClaudeChat")
_NAMED = re.compile(r"[\"']apps\.([a-z_0-9]+)(?:\.[a-z_0-9]+)*[\"']")  # "apps.x.build" handed to importlib
_ROUTE = re.compile(r"@(router|app)\.(get|post|put|delete|patch)\(\s*[\"']([^\"']+)[\"']")
_PREFIX = re.compile(r"APIRouter\([^)]*prefix\s*=\s*[\"']([^\"']*)[\"']")
_SEND = re.compile(r"\bsignals\.send\(\s*[a-z_]+\s*,\s*[\"']([a-z_.]+)[\"']")
_TABLE = re.compile(r"CREATE TABLE(?: IF NOT EXISTS)?\s+([a-z_][a-z0-9_]*)", re.I)


# ---- reading --------------------------------------------------------------------------------------------------------

def tables(schema: Path = SCHEMA) -> list[str]:
    return _TABLE.findall(schema.read_text(encoding="utf-8")) if schema.exists() else []


def piece_dirs(apps: Path = APPS) -> list[Path]:
    """Every folder under apps/ with an app.yaml is a piece."""
    return sorted(d for d in apps.iterdir() if d.is_dir() and (d / "app.yaml").exists())


def read_module(path: Path) -> tuple[dict | None, str, str]:
    """(header, body, error) from a module file: a YAML header between two --- lines, then Markdown."""
    if not path.exists():
        return None, "", ""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return None, text, "no header between --- lines"
    try:
        head = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        return None, m.group(2), f"header is not YAML: {e}".splitlines()[0]
    if not isinstance(head, dict):
        return None, m.group(2), "header is not a mapping"
    return head, m.group(2).strip(), ""


def _py(d: Path):
    return sorted(p for p in d.rglob("*.py") if "tests" not in p.relative_to(d).parts and "__pycache__" not in p.parts)


def _imports(text: str) -> set[str]:
    return {next(g for g in m if g) for m in _IMPORT.findall(text)}


def code_facts(d: Path, known: set[str]) -> dict:
    """What a piece's code does, read from its source: tables it writes and reads, pieces it imports, prompts, size."""
    name = d.name
    texts = {p: p.read_text(encoding="utf-8", errors="replace") for p in _py(d)}
    code = "\n".join(texts.values())
    writes = set(_WRITE.findall(code)) & known
    reads = set(_READ.findall(code)) & known
    prompts = sorted(str(p.relative_to(d)) for p in d.rglob("prompts/*.md"))
    live = [p for p in prompts if Path(p).name in code]
    return {"writes": sorted(writes), "reads": sorted(reads - writes), "imports": sorted(_imports(code) - {name}),
            "routes": routes_in(d / "routes.py"),
            "sends": sorted(set(_SEND.findall(code))), "handles": handlers_in(d / "signals.py"),
            "prompts": prompts, "live_prompts": live, "has_model": bool(_MODEL.search(code)),
            "lines": sum(t.count("\n") for t in texts.values()), "files": len(texts)}


def routes_in(path: Path, owner: str = "router") -> list[str]:
    """"METHOD /path" for every route a file declares with @router.<method>("...") (or @app. for the frame), with the
    router's prefix. Read from the source, like everything else here."""
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    m = _PREFIX.search(text) if owner == "router" else None
    prefix = m.group(1) if m else ""
    return sorted({f"{verb.upper()} {prefix}{route}" for who, verb, route in _ROUTE.findall(text) if who == owner})


def handlers_in(path: Path) -> list[str]:
    """The kinds a piece's signals.py handles: the keys of its HANDLERS dict, read from the source."""
    if not path.is_file():
        return []
    m = re.search(r"^HANDLERS\s*=\s*\{(.*?)\}", path.read_text(encoding="utf-8", errors="replace"), re.S | re.M)
    return sorted(set(re.findall(r"[\"']([a-z_.]+)[\"']\s*:", m.group(1)))) if m else []


def frame_writes(core: Path, known: set[str]) -> set[str]:
    """Tables the frame's code writes with its own SQL, other than the frame's own tables."""
    out: set[str] = set()
    for p in _py(core):
        out |= set(_WRITE.findall(p.read_text(encoding="utf-8", errors="replace"))) & known
    return out - FRAME_TABLES


def frame_imports(core: Path = CORE) -> dict[str, int]:
    """Lines in the frame (core/) that name a piece, per piece: an import, or a module path handed to importlib."""
    out: dict[str, int] = {}
    for p in _py(core):
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            named = {next(g for g in m if g) for m in _IMPORT.findall(line)} | set(_NAMED.findall(line))
            for piece in named:
                out[piece] = out.get(piece, 0) + 1
    return out


def load_app(d: Path) -> dict:
    try:
        return yaml.safe_load((d / "app.yaml").read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return {}


def load_debt(path: Path = DEBT) -> list[dict]:
    if not path.exists():
        return []
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [e for e in (d.get("debt") or []) if isinstance(e, dict)]


# ---- words ----------------------------------------------------------------------------------------------------------

def clock_words(s: str | None) -> str:
    """A systemd OnCalendar string from app.yaml in plain words: "*:00/30" → every 30 min, "06:20" → daily 06:20."""
    s = str(s or "").strip()
    if not s:
        return ""
    m = re.fullmatch(r"\*:(\d{2})/(\d+)", s)
    if m:
        n = int(m.group(2))
        return f"every {n} min" if n < 60 else f"every {n // 60} h"
    m = re.fullmatch(r"(?:\*-\*-\*\s+)?(\d{1,2}):(\d{2})(?::00)?(?:\s+\S+)?", s)
    if m:
        return f"daily {int(m.group(1)):02d}:{m.group(2)}"
    m = re.fullmatch(r"\*:(\d{2})", s)
    if m:
        return f"hourly at :{m.group(1)}"
    return s


def _as_list(v) -> list:
    if v is None:
        return []
    if isinstance(v, dict):
        return list(v)
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v]


def _kinds(v) -> list[str]:
    """emits/listens as a mapping {kind: {...}} or a list of kinds or of one-key mappings."""
    out = []
    for x in _as_list(v):
        out += list(x) if isinstance(x, dict) else [str(x)]
    return out


def _listen_spec(listens, kind: str) -> dict:
    if isinstance(listens, dict):
        v = listens.get(kind)
        return v if isinstance(v, dict) else {}
    for x in _as_list(listens):
        if isinstance(x, dict) and kind in x and isinstance(x[kind], dict):
            return x[kind]
    return {}


def _acts(v) -> list[dict]:
    out = []
    for x in _as_list(v):
        if isinstance(x, dict) and len(x) == 1 and isinstance(next(iter(x.values())), dict):
            what, spec = next(iter(x.items()))
            out.append({"what": str(what), **spec})
        elif isinstance(x, dict):
            out.append({"what": str(x.get("what", "")), **x})
        else:
            out.append({"what": str(x)})
    return out


# ---- the check ------------------------------------------------------------------------------------------------------

def _v(piece: str, kind: str, subject: str = "", level: str = "debt") -> dict:
    if level == "debt":
        rule, words = RULES[kind]
    else:
        rule, words = None, WARNINGS[kind]
    return {"key": f"{piece}:{kind}:{subject}", "piece": piece, "kind": kind, "subject": subject, "rule": rule,
            "level": level, "text": words.format(subject=subject)}


def check_piece(p: dict, owners: dict[str, list[str]], known: set[str] | None = None) -> list[dict]:
    """The standard's per-piece checks: the file complete and true to the code."""
    name, h, f = p["name"], p["module"], p["facts"]
    out = []
    if h is None:
        out.append(_v(name, "no-module"))
        for t in f["writes"]:
            if t in FRAME_TABLES:
                out.append(_v(name, "writes-unowned", t))
        for x in f["imports"]:
            out.append(_v(name, "imports-piece", x))
        return out
    for k in FIELDS:
        if k not in h or (k in ("name", "purpose", "status", "trigger", "goal", "record") and not h.get(k)):
            out.append(_v(name, "missing-field", k))
    if h.get("name") and str(h["name"]) != name:
        out.append(_v(name, "name-mismatch", str(h["name"])))
    if h.get("status") and h["status"] not in STATUSES:
        out.append(_v(name, "bad-field", "status"))
    if h.get("phase") and h["phase"] not in PHASES:  # no phase at all reads as trial: a new piece starts as one
        out.append(_v(name, "bad-field", "phase"))
    purpose = str(h.get("purpose") or "").strip()
    if purpose and len(re.findall(r"[.!?](?:\s|$)", purpose)) > 1:
        out.append(_v(name, "bad-field", "purpose (more than one sentence)"))
    if re.search(r"\band\b", purpose):
        out.append(_v(name, "purpose-and", level="warn"))
    trig = h.get("trigger") or {}
    clock = trig.get("clock") if isinstance(trig, dict) else None
    sched = p["app"].get("schedule")
    if clock and sched and str(clock).strip() != str(sched).strip():
        out.append(_v(name, "clock-mismatch", str(clock)))
    srcs = h.get("sources") or {}
    for s, spec in (srcs.items() if isinstance(srcs, dict) else []):
        if not isinstance(spec, dict) or spec.get("origin") not in ORIGINS:
            out.append(_v(name, "bad-field", f"origin of source {s}"))
    goal = h.get("goal")
    if goal in (None, "none", "None") or goal == {}:
        if f["has_model"]:
            out.append(_v(name, "undeclared-model"))
    elif isinstance(goal, dict):
        for pr in _as_list(goal.get("prompt")):
            if pr and not (p["dir"] / str(pr)).exists():
                out.append(_v(name, "prompt-missing", str(pr)))
    rec = h.get("record") or {}
    owns = set(_as_list(rec.get("owns"))) if isinstance(rec, dict) else set()
    reads = set(_as_list(rec.get("reads"))) if isinstance(rec, dict) else set()
    frame = set(_as_list(rec.get("frame"))) if isinstance(rec, dict) else set()
    for t in f["writes"]:
        if t not in owns:
            v = _v(name, "writes-unowned", t)
            who = [o for o in owners.get(t, []) if o != name]
            v["text"] = (f"writes the frame's `{t}` with its own SQL" if "frame" in who
                         else f"writes `{t}`, which belongs to {who[0]}" if who else f"writes `{t}`, which no piece declares")
            out.append(v)
    for t in f["reads"]:
        if t not in owns | reads | frame:
            out.append(_v(name, "reads-undeclared", t))
    for t in sorted(owns):
        if t not in f["writes"] and t in (known if known is not None else owners):
            out.append(_v(name, "owns-unused", t, level="warn"))
    for x in f["imports"]:
        out.append(_v(name, "imports-piece", x))
    from core.signals import KINDS
    emits, listens = set(_kinds(h.get("emits"))), set(_kinds(h.get("listens")))
    f = {"sends": [], "handles": [], **f}
    for k in sorted((emits | listens | set(f["sends"]) | set(f["handles"])) - set(KINDS)):
        out.append(_v(name, "signal-mismatch", f"{k} is not a kind in core/signals.py"))
    for k in sorted(set(f["sends"]) - emits):
        out.append(_v(name, "signal-mismatch", f"sends {k} without declaring it under emits"))
    for k in sorted(emits - set(f["sends"])):
        out.append(_v(name, "signal-mismatch", f"declares {k} under emits but never sends it"))
    for k in sorted(listens ^ set(f["handles"])):
        out.append(_v(name, "signal-mismatch", f"{k}: listens and the HANDLERS in signals.py differ"))
    declared, found = {str(r).strip() for r in _as_list(h.get("routes"))}, set(f["routes"])
    if found and "routes" not in h:
        out.append(_v(name, "missing-field", "routes"))
    elif declared != found:
        gap = [f"{r} not in routes.py" for r in sorted(declared - found)] + [f"{r} not declared" for r in sorted(found - declared)]
        out.append(_v(name, "routes-mismatch", "; ".join(gap)))
    flow = h.get("flow")
    if flow is None:
        out.append(_v(name, "no-flow", level="warn"))
    else:
        for step in flow_steps(flow):
            if step["kind"] not in FLOW_KINDS:
                out.append(_v(name, "bad-field", f"flow step kind {step['kind']}"))
            elif step["kind"] == "model" and not isinstance(goal, dict):
                out.append(_v(name, "bad-field", "flow (a model step, but no goal)"))
    if flow is not None and (p["dir"] / "build.py").exists() and "show" not in {x["kind"] for x in flow_steps(flow)}:
        out.append(_v(name, "no-show-step", level="warn"))
    if isinstance(goal, dict) and not goal.get("does"):
        out.append(_v(name, "no-goal-words", level="warn"))
    notes = [str(n) for n in _as_list(h.get("notes"))]
    if not notes:
        out.append(_v(name, "no-notes", level="warn"))
    for n in notes:
        if not (p["dir"].parent.parent / n).is_file():
            out.append(_v(name, "note-missing", n, level="warn"))
    for field in ("acts", "emits", "listens", "goal", "sources"):
        for key in _split_keys(h.get(field)):
            out.append(_v(name, "bad-field", f"{field}: a comma split a value at \"{key[:40]}\"; quote it"))
    budget, caps = h.get("budget"), p["app"].get("budgets")
    if isinstance(budget, dict) and isinstance(caps, dict) and budget != caps:
        out.append(_v(name, "bad-field", "budget (it differs from app.yaml)"))
    for a in _acts(h.get("acts")):
        if a.get("gate") not in GATES:
            out.append(_v(name, "act-no-gate", a["what"]))
    if f["lines"] > SIZE_WARN:
        out.append(_v(name, "size", f"{f['lines']:,}", level="warn"))
    return out


def flow_steps(flow) -> list[dict]:
    """The flow as [{kind, text}]: each step is a one-key mapping (fetch: Read the inbox) or a "kind: text" string."""
    out = []
    for x in _as_list(flow):
        if isinstance(x, dict) and len(x) == 1:
            k, v = next(iter(x.items()))
            out.append({"kind": str(k), "text": str(v or "")})
        elif isinstance(x, str) and ":" in x:
            k, v = x.split(":", 1)
            out.append({"kind": k.strip(), "text": v.strip()})
        else:
            out.append({"kind": "?", "text": str(x)})
    return out


def _split_keys(v, depth: int = 0) -> list[str]:
    """Keys that are really pieces of a value: in a YAML flow mapping, a comma inside an unquoted value starts a new
    key with no value ({ledger: event_writes, mail_rules}). A key with nothing after it, below the top, is that."""
    out = []
    if isinstance(v, dict):
        for k, x in v.items():
            if x is None and depth > 0:  # a spec value is never empty, so a key with nothing after it is a fragment
                out.append(str(k))
            out += _split_keys(x, depth + 1)
    elif isinstance(v, list):
        for x in v:
            out += _split_keys(x, depth + 1)
    return out


def table_notes(schema: Path = SCHEMA) -> dict[str, str]:
    """Each table's comment in schema.sql, the one on its CREATE line or the block just above it, first sentence only."""
    if not schema.exists():
        return {}
    lines = schema.read_text(encoding="utf-8").splitlines()
    out = {}
    for i, line in enumerate(lines):
        m = _TABLE.search(line)
        if not m:
            continue
        note = line.split("--", 1)[1].strip() if "--" in line else ""
        if not note:
            block, j = [], i - 1
            while j >= 0 and lines[j].lstrip().startswith("--"):
                block.insert(0, lines[j].lstrip()[2:].strip())
                j -= 1
            note = " ".join(block)
        note = re.split(r"(?<=[.!?])\s", note, maxsplit=1)[0].strip()
        out[m.group(1)] = note
    return out


def app_settings(path: Path) -> list[dict]:
    """A piece's app.yaml as settings to show: [{key, value, note, children}], the note being the line's own comment.
    Values come from YAML; notes from the text, since YAML drops comments."""
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError:
        return []
    notes: dict[tuple, str] = {}
    stack: list[tuple[int, str]] = []
    for raw in text.splitlines():
        m = re.match(r"^(\s*)([A-Za-z_][\w.-]*|\"[^\"]+\"|'[^']+'):(.*)$", raw)
        if not m or raw.lstrip().startswith(("#", "-")):
            continue
        indent, key, rest = len(m.group(1)), m.group(2).strip("\"'"), m.group(3)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, key))
        note = _comment(rest)
        if note:
            notes[tuple(k for _, k in stack)] = note
    def walk(d: dict, path: tuple) -> list[dict]:
        rows = []
        for k, v in d.items():
            here = path + (str(k),)
            row = {"key": str(k), "note": notes.get(here, ""), "value": None, "children": []}
            if isinstance(v, dict):
                row["children"] = walk(v, here)
            else:
                row["value"] = v
            rows.append(row)
        return rows
    return walk(data, ()) if isinstance(data, dict) else []


def _comment(rest: str) -> str:
    """The comment after a YAML value, skipping a # inside quotes."""
    quote = None
    for i, ch in enumerate(rest):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or rest[i - 1] in " \t"):
            return rest[i + 1:].strip()
    return ""


def _git(root: Path, *args: str, data: bytes | None = None) -> bytes | None:
    try:
        r = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _blobs(root: Path, specs: list[str]) -> dict[str, str]:
    """Files at commits ("sha:path"), read by one `git cat-file --batch`; a spec git does not have is left out."""
    raw = _git(root, "cat-file", "--batch", data="".join(x + "\n" for x in specs).encode()) if specs else None
    out, i = {}, 0
    for spec in specs if raw else []:
        j = raw.index(b"\n", i)
        head, i = raw[i:j].split(), j + 1
        if len(head) == 3 and head[1] == b"blob":
            n = int(head[2])
            out[spec], i = raw[i:i + n].decode("utf-8", "replace"), i + n + 1
    return out


def _header(text: str | None) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text or "", re.S)
    try:
        h = yaml.safe_load(m.group(1)) if m else None
    except yaml.YAMLError:
        return {}
    return h if isinstance(h, dict) else {}


def notes_behind(root: Path, pieces: list[dict], since: str = NOTES_SINCE, depth: int = 60) -> list[dict]:
    """Rule 2's second heuristic: a module file whose tables, routes or signals changed in a commit (since the clause)
    after which none of the piece's notes was touched, the change itself included. Each piece's newest such change is
    judged. It reads git; outside a checkout it finds nothing."""
    log = _git(root, "log", f"--since={since}T00:00:00", f"-n{depth}", "--format=%x00%h", "--name-only", "--", "apps/*/module.md")  # a bare date is that day at the current hour
    if not log:
        return []
    noted = {p["name"]: [str(n) for n in _as_list(p["module"].get("notes"))] for p in pieces if p["module"]}
    changes = []  # (sha, piece, path), newest first
    for chunk in log.decode().split("\0")[1:]:
        sha, *files = [x for x in chunk.split("\n") if x.strip()]
        for f in files:
            m = re.fullmatch(r"apps/([a-z_0-9]+)/module\.md", f)
            if m and noted.get(m.group(1)):  # a piece with no note at all is flagged as no-notes instead
                changes.append((sha, m.group(1), f))
    blobs = _blobs(root, [x for sha, _, f in changes for x in (f"{sha}^:{f}", f"{sha}:{f}")])
    out, judged = [], set()
    for sha, piece, f in changes:
        if piece in judged:
            continue
        before, after = _header(blobs.get(f"{sha}^:{f}")), _header(blobs.get(f"{sha}:{f}"))
        what = list(dict.fromkeys(w for k, w in NOTE_FIELDS.items() if before.get(k) != after.get(k)))
        if not what:
            continue
        judged.add(piece)
        since_it = f"{sha}^..HEAD" if _git(root, "rev-parse", "-q", "--verify", f"{sha}^") is not None else "HEAD"  # a first commit has no parent
        if not (_git(root, "log", "-n1", "--format=%h", since_it, "--", *noted[piece]) or b"").strip():
            out.append(_v(piece, "notes-behind", f"{' and '.join(what)} in {sha}", level="warn"))
    return out


def check_house(pieces: list[dict], known: list[str], framed: dict[str, int], frame_routes: list[str] | None = None) -> list[dict]:
    """The standard's house-wide checks: one owner per table, a frame that names no piece, signals that meet."""
    out = []
    frame_routes = frame_routes or []
    owners = table_owners(pieces, set(known))
    if all(p["module"] is not None for p in pieces):
        for t in known:
            if not owners.get(t):
                out.append(_v("house", "table-no-owner", t))
    for t, who in sorted(owners.items()):
        if len(who) > 1:
            out.append(_v("house", "table-two-owners", t))
    names = {p["name"] for p in pieces}
    for piece, n in sorted(framed.items()):
        if piece in names:
            v = _v("frame", "frame-names-piece", piece)
            v["text"] = f"the frame names {piece} in {n} line{'s' if n != 1 else ''}"
            v["count"] = n
            out.append(v)
    answered: dict[str, list[str]] = {}
    for p in pieces:
        for r in p["facts"]["routes"]:
            answered.setdefault(r, []).append(p["name"])
    for r in frame_routes:
        answered.setdefault(r, []).append("frame")
    for r, who in sorted(answered.items()):
        if len(who) > 1:
            out.append(_v("house", "route-two-owners", r))
    from core.signals import FRAME_SENDS  # kinds the frame's round runner sends
    sent = {k for p in pieces if p["module"] for k in _kinds(p["module"].get("emits"))} | set(FRAME_SENDS)
    heard = {k for p in pieces if p["module"] for k in _kinds(p["module"].get("listens"))}
    for k in sorted(sent - heard):
        out.append(_v("house", "signal-unmatched", f"{k} is sent but nobody listens"))
    for k in sorted(heard - sent):
        out.append(_v("house", "signal-unmatched", f"{k} is listened for but nobody sends it"))
    return out


def table_owners(pieces: list[dict], known: set[str] | None = None) -> dict[str, list[str]]:
    """Table -> who declares it: "frame" for the frame's tables, else the pieces whose module file owns it. Files a
    piece owns (paths, not tables) are left out."""
    owners: dict[str, list[str]] = {t: ["frame"] for t in FRAME_TABLES}
    for p in pieces:
        rec = (p["module"] or {}).get("record") or {}
        for t in _as_list(rec.get("owns")) if isinstance(rec, dict) else []:
            t = str(t)
            if known is None or t in known:
                owners.setdefault(t, []).append(p["name"])
    return owners


def links(pieces: list[dict]) -> list[dict]:
    """Every link between pieces: signals (declared, the standard) and code imports (today's debt)."""
    out = []
    by_kind: dict[str, list[str]] = {}
    for p in pieces:
        for k in _kinds((p["module"] or {}).get("listens")):
            by_kind.setdefault(k, []).append(p["name"])
    for p in pieces:
        for k in _kinds((p["module"] or {}).get("emits")):
            for to in by_kind.get(k, []):
                spec = next((_listen_spec(q["module"].get("listens"), k) for q in pieces if q["name"] == to), {})
                out.append({"from": p["name"], "to": to, "via": "signal", "kind": k, "mode": spec.get("mode", "draft")})
        for x in p["facts"]["imports"]:
            out.append({"from": p["name"], "to": x, "via": "import", "kind": "", "mode": ""})
    return out


def outside_reach(pieces: list[dict], owners: dict[str, list[str]], ls: list[dict]) -> dict[str, list[str]]:
    """Which pieces outside content can reach, and through what: a source marked outside, a table written by a piece
    outside content reaches, a signal from one, or an import of one. The wall holds if every such piece acts in the
    world only through a tap or into a contained place."""
    why: dict[str, list[str]] = {}
    for p in pieces:
        srcs = (p["module"] or {}).get("sources") or {}
        outs = [s for s, spec in (srcs.items() if isinstance(srcs, dict) else []) if isinstance(spec, dict) and spec.get("origin") == "outside"]
        if outs:
            why[p["name"]] = [f"reads {', '.join(outs)}"]
    changed = True
    while changed:
        changed = False
        for p in pieces:
            if p["name"] in why:
                continue
            rec = (p["module"] or {}).get("record") or {}
            reads = set(_as_list(rec.get("reads")) if isinstance(rec, dict) else []) | set(p["facts"]["reads"])
            for t in sorted(reads):
                src = [o for o in owners.get(t, []) if o in why]
                if src:
                    why[p["name"]] = [f"reads `{t}` from {src[0]}"]
                    changed = True
                    break
            if p["name"] in why:
                continue
            for link in ls:  # content flows to a listener from its sender, and to an importer from the code it calls
                if link["via"] == "signal" and link["to"] == p["name"] and link["from"] in why:
                    why[p["name"]] = [f"hears {link['kind']} from {link['from']}"]
                    changed = True
                    break
                if link["from"] == p["name"] and link["via"] == "import" and link["to"] in why:
                    why[p["name"]] = [f"imports {link['to']}"]
                    changed = True
                    break
    return why


def house(apps: Path = APPS, core: Path = CORE, schema: Path = SCHEMA, debt_path: Path = DEBT,
          today: dt.date | None = None) -> dict:
    """Everything the Furniture tab shows: the pieces with their files and facts, the links, the check, the debt."""
    known = tables(schema)
    kset = set(known)
    framed = frame_imports(core)
    pieces = []
    for d in piece_dirs(apps):
        head, body, err = read_module(d / "module.md")
        app = load_app(d)
        pieces.append({"name": d.name, "dir": d, "app": app, "module": head, "body": body, "error": err,
                       "title": str((head or {}).get("title") or app.get("title") or d.name.capitalize()),
                       "facts": code_facts(d, kset), "framed": framed.get(d.name, 0)})
    owners = table_owners(pieces, kset)
    found = []
    for p in pieces:
        vs = check_piece(p, owners, kset)
        if p["error"]:
            vs.insert(0, _v(p["name"], "bad-field", f"header ({p['error']})"))
        p["violations"] = vs
        found += vs
    found += check_house(pieces, known, framed, routes_in(core / "web" / "api.py", owner="app"))
    for w in notes_behind(apps.parent, pieces):
        next(p for p in pieces if p["name"] == w["piece"])["violations"].append(w)
        found.append(w)
    for t in sorted(frame_writes(core, kset)):  # the frame doing a piece's job: writing a table a piece owns
        who = [o for o in owners.get(t, []) if o != "frame"]
        if who:
            v = _v("frame", "frame-writes-piece-table", t)
            v["text"] = f"the frame writes `{t}`, which belongs to {who[0]}"
            found.append(v)
    ls = links(pieces)
    reach = outside_reach(pieces, owners, ls)
    for p in pieces:
        p["outside"] = reach.get(p["name"], [])
        p["acts"] = _acts((p["module"] or {}).get("acts"))
        p["status"] = (p["module"] or {}).get("status") or "flagged"
        p["phase"] = (p["module"] or {}).get("phase") if (p["module"] or {}).get("phase") in PHASES else "trial"
    entries = load_debt(debt_path)
    by_key = {_entry_key(e): e for e in entries}
    debts = [v for v in found if v["level"] == "debt"]
    lowered = []
    for v in debts:
        e = by_key.get(v["key"])
        v["state"] = "known" if e else "new"
        v["since"] = (e or {}).get("since", "")
        v["plan"] = (e or {}).get("plan", "")
        if e and e.get("lines") is not None and v.get("count") is not None:  # a counted entry may only fall
            if v["count"] > int(e["lines"]):
                v["state"] = "new"
                v["text"] += f", up from {e['lines']}"
            elif v["count"] < int(e["lines"]):
                lowered.append({**e, "key": v["key"], "state": "lowered",
                                "note": f"now {v['count']}, listed as {e['lines']}: lower the entry"})
    live = {v["key"] for v in debts}
    fixed = [{**e, "key": _entry_key(e), "state": "fixed"} for e in entries
             if not e.get("manual") and _entry_key(e) not in live] + lowered
    manual = [{**e, "key": _entry_key(e), "state": "known", "text": e.get("text", ""), "rule": e.get("rule")}
              for e in entries if e.get("manual")]
    for p in pieces:
        p["debt"] = [v for v in p["violations"] if v["level"] == "debt"] + [m for m in manual if m.get("piece") == p["name"]]
        if p["status"] == "standard" and p["debt"]:
            w = _v(p["name"], "status-optimistic", str(len(p["debt"])), level="warn")
            p["violations"].append(w)
            found.append(w)
        if p["status"] == "flagged" and not p["debt"]:
            w = _v(p["name"], "status-stale", level="warn")
            p["violations"].append(w)
            found.append(w)
        p["warnings"] = [v for v in p["violations"] if v["level"] == "warn"]
    return {"pieces": pieces, "links": ls, "tables": known, "owners": owners, "framed": framed,
            "debt": debts + manual, "fixed": fixed, "warnings": [v for v in found if v["level"] == "warn"],
            "house_debt": [v for v in debts if v["piece"] in ("house", "frame")] + manual,
            "counts": {"pieces": len(pieces), "defined": sum(p["module"] is not None for p in pieces),
                       "debt": len(debts) + len(manual), "new": sum(v["state"] == "new" for v in debts),
                       "fixed": len(fixed), "signals": sum(link["via"] == "signal" for link in ls),
                       "imports": sum(link["via"] == "import" for link in ls),
                       "framed": sum(1 for n in framed if n in {p["name"] for p in pieces}),
                       "framed_lines": sum(v for k, v in framed.items() if k in {p["name"] for p in pieces})},
            "built": (today or dt.date.today()).isoformat()}


def _entry_key(e: dict) -> str:
    return f"{e.get('piece', '')}:{e.get('kind', '')}:{e.get('subject', '')}"


def debt_yaml(h: dict, since: str, plans: dict[str, str] | None = None) -> str:
    """Today's computed violations as a debt list, for seeding apps/debt.yaml (python -m core.furniture --seed)."""
    plans = plans or {}
    rows = []
    for v in h["debt"]:
        if v.get("manual"):
            continue
        row = {"piece": v["piece"], "kind": v["kind"], "subject": v["subject"], "since": v.get("since") or since,
               "plan": v.get("plan") or plans.get(v["kind"], "")}
        if v.get("count") is not None:
            row["lines"] = v["count"]
        rows.append(row)
    return yaml.safe_dump({"debt": rows}, sort_keys=False, allow_unicode=True, width=120)


def main(argv: list[str]) -> int:
    h = house()
    if "--seed" in argv:
        print(debt_yaml(h, dt.date.today().isoformat()), end="")
        return 0
    c = h["counts"]
    print(f"{c['pieces']} pieces, {c['defined']} with a module file; {c['debt']} debt ({c['new']} new, {c['fixed']} fixed);"
          f" {c['signals']} signals, {c['imports']} imports between pieces; the frame names {c['framed']} pieces in {c['framed_lines']} lines")
    for v in h["debt"]:
        if v.get("state") == "new":
            print(f"  new  {v['piece']}: {v['text']}")
    for e in h["fixed"]:
        print(f"  {e['state']} {e['key']}: " + (e.get("note") or "delete its entry in apps/debt.yaml"))
    for v in h["warnings"]:
        if v["kind"] in NOTE_KINDS:
            print(f"  note {v['piece']}: {v['text']}")
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
