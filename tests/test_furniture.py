"""The furniture check (core/furniture.py): module files read beside the code, the standard's rules, the debt list
that only shrinks. Every test builds its own small house in tmp_path."""
import textwrap

from core import furniture as f


def house_at(tmp_path, debt: str = "debt: []\n"):
    apps, core = tmp_path / "apps", tmp_path / "core"
    (apps / "alpha").mkdir(parents=True)
    (apps / "beta").mkdir()
    (apps / "gamma").mkdir()
    core.mkdir()
    schema = tmp_path / "schema.sql"
    schema.write_text("CREATE TABLE alpha_rows (id);\nCREATE TABLE IF NOT EXISTS runs (id);\nCREATE TABLE beta_rows (id);\n"
                      "CREATE TABLE gamma_rows (id);\n")
    (apps / "alpha" / "app.yaml").write_text('name: alpha\nschedule: "*:00/30"   # every half hour, it says\nbudgets:\n  run_cost_cap_usd: 0.1\n')
    (apps / "alpha" / "module.md").write_text(textwrap.dedent('''\
        ---
        name: alpha
        purpose: Fetch the alpha feed.
        status: standard
        trigger: {clock: "*:00/30"}
        sources: {alpha feed: {origin: outside}}
        goal: none
        record: {owns: [alpha_rows], reads: [], frame: [runs]}
        acts:
          - post to the world: {ledger: nowhere}
        emits: {event.found: {}}
        listens: {}
        shows: [Alpha]
        budget: {run_cost_cap_usd: 0.1}
        ---

        ## What it is for

        Alpha rows.
        '''))
    (apps / "alpha" / "run.py").write_text(textwrap.dedent('''\
        from apps.beta import helper
        from apps.alpha import store
        SQL = "INSERT INTO alpha_rows(id) VALUES (1)"
        COST = "INSERT INTO runs(id) VALUES (1)"
        def found(conn):
            signals.send(conn, "event.found", {}, sender="alpha", origin="outside")
        '''))
    (apps / "alpha" / "tests").mkdir()
    (apps / "alpha" / "tests" / "test_x.py").write_text("from apps.gamma import anything\n")  # tests never count
    (apps / "beta" / "app.yaml").write_text("name: beta\n")
    (apps / "beta" / "store.py").write_text('Q = "SELECT * FROM alpha_rows JOIN beta_rows"\nW = "UPDATE beta_rows SET x = 1"\n')
    (apps / "gamma" / "app.yaml").write_text("name: gamma\n")
    (apps / "gamma" / "module.md").write_text(textwrap.dedent('''\
        ---
        name: gamma
        purpose: Act on the rows alpha writes.
        status: standard
        trigger: {owner: [a tap]}
        sources: {}
        goal: none
        record: {owns: [gamma_rows], reads: [alpha_rows]}
        acts: []
        emits: {}
        listens: {event.found: {mode: contained}}
        shows: []
        budget: {}
        flow:
          - signal: Hears event.found
          - save: Keeps a row of its own
        ---
        '''))
    (apps / "gamma" / "g.py").write_text('Q = "SELECT * FROM alpha_rows"\nI = "INSERT INTO gamma_rows VALUES (1)"\n')
    (apps / "gamma" / "signals.py").write_text('def on(conn, ss, log=print):\n    return []\n\n\nHANDLERS = {"event.found": on}\n')
    (core / "web.py").write_text('from apps.alpha import run\nBUILDERS = ("apps.beta.build",)\n')
    path = tmp_path / "debt.yaml"
    path.write_text(debt)
    return f.house(apps=apps, core=core, schema=schema, debt_path=path)


def kinds(h, piece):
    return {(v["kind"], v["subject"]) for v in h["debt"] + h["warnings"] if v["piece"] == piece}


def test_code_facts_read_sql_and_imports_but_not_tests_or_python_imports(tmp_path):
    h = house_at(tmp_path)
    alpha = next(p for p in h["pieces"] if p["name"] == "alpha")
    assert alpha["facts"]["writes"] == ["alpha_rows", "runs"]
    assert alpha["facts"]["reads"] == []  # `from apps.beta import` is Python, not a query
    assert alpha["facts"]["imports"] == ["beta"]  # its own package and its tests are left out


def test_the_standard_rules_find_each_kind_of_debt(tmp_path):
    h = house_at(tmp_path)
    a = kinds(h, "alpha")
    assert ("writes-unowned", "runs") in a and ("imports-piece", "beta") in a
    assert ("act-no-gate", "post to the world") in a
    assert ("status-optimistic", "3") in a  # it says standard but has debt
    assert ("no-module", "") in kinds(h, "beta") and ("writes-unowned", "beta_rows") not in kinds(h, "beta")
    assert {("frame-names-piece", "alpha"), ("frame-names-piece", "beta")} <= kinds(h, "frame")  # an import and an importlib path
    assert {k for k in kinds(h, "gamma") if k[0] not in f.NOTE_KINDS} == set()  # declared reads, its own table, a matched signal
    text = next(v["text"] for v in h["debt"] if v["key"] == "alpha:writes-unowned:runs")
    assert "the frame's `runs`" in text


def test_signals_link_pieces_and_outside_content_travels(tmp_path):
    h = house_at(tmp_path)
    sig = [link for link in h["links"] if link["via"] == "signal"]
    assert sig == [{"from": "alpha", "to": "gamma", "via": "signal", "kind": "event.found", "mode": "contained"}]
    reach = {p["name"]: p["outside"] for p in h["pieces"]}
    assert reach["alpha"] == ["reads alpha feed"] and reach["gamma"]  # gamma reads alpha's table and hears its signal
    assert reach["beta"] == ["reads `alpha_rows` from alpha"]  # through the record, from a table alpha writes


def test_debt_list_only_shrinks(tmp_path):
    debt = textwrap.dedent('''\
        debt:
          - {piece: alpha, kind: imports-piece, subject: beta, since: "2026-11-14", plan: Use a signal.}
          - {piece: alpha, kind: imports-piece, subject: delta, since: "2026-11-14", plan: Gone already.}
          - {manual: true, piece: frame, kind: frame-has-goal, subject: builder, rule: 6, since: "2026-11-14", text: Found by reading.}
        ''')
    h = house_at(tmp_path, debt)
    state = {v["key"]: v["state"] for v in h["debt"]}
    assert state["alpha:imports-piece:beta"] == "known"
    assert state["alpha:writes-unowned:runs"] == "new"  # not on the list: fix it, do not list it
    assert state["frame:frame-has-goal:builder"] == "known"  # manual entries stay until the architect removes them
    assert [e["key"] for e in h["fixed"]] == ["alpha:imports-piece:delta"]  # delete its entry
    assert h["counts"]["fixed"] == 1 and h["counts"]["new"] >= 1


def test_module_file_checks(tmp_path):
    h = house_at(tmp_path)
    p = next(p for p in h["pieces"] if p["name"] == "alpha")
    p["module"]["trigger"] = {"clock": "06:00"}
    p["module"]["purpose"] = "Fetch alpha and post it."
    del p["module"]["shows"]
    got = {(v["kind"], v["subject"]) for v in f.check_piece(p, f.table_owners(h["pieces"]), set(h["tables"]))}
    assert {("clock-mismatch", "06:00"), ("purpose-and", ""), ("missing-field", "shows")} <= got
    head, body, err = f.read_module(tmp_path / "apps" / "alpha" / "module.md")
    assert head["name"] == "alpha" and body.startswith("## What it is for") and err == ""
    (tmp_path / "bad.md").write_text("no header here\n")
    assert f.read_module(tmp_path / "bad.md")[2] == "no header between --- lines"


def test_clock_words():
    assert f.clock_words("*:00/30") == "every 30 min" and f.clock_words("*:05/15") == "every 15 min"
    assert f.clock_words("06:20") == "daily 06:20" and f.clock_words("*-*-* 23:30:00 America/Los_Angeles") == "daily 23:30"
    assert f.clock_words(None) == ""


def test_the_real_house_has_no_new_debt():
    """Every piece has a module file, and nothing breaks the standard that apps/debt.yaml does not already list. New code
    follows the standard; an entry whose violation is gone is deleted from the list."""
    h = f.house()
    assert h["counts"]["defined"] == h["counts"]["pieces"]
    assert [v["key"] for v in h["debt"] if v.get("state") == "new"] == []
    assert [e["key"] for e in h["fixed"]] == []


def test_a_counted_entry_may_only_fall(tmp_path):
    """The frame naming a piece is counted in lines: more lines is new debt, fewer asks for the entry to be lowered."""
    debt = textwrap.dedent('''\
        debt:
          - {piece: frame, kind: frame-names-piece, subject: alpha, lines: 1, since: "2026-11-14"}
          - {piece: frame, kind: frame-names-piece, subject: beta, lines: 3, since: "2026-11-14"}
        ''')
    h = house_at(tmp_path, debt)
    state = {v["key"]: v["state"] for v in h["debt"]}
    assert state["frame:frame-names-piece:alpha"] == "known"
    assert [e["key"] for e in h["fixed"] if e["state"] == "lowered"] == ["frame:frame-names-piece:beta"]  # 1 line now, listed as 3
    (tmp_path / "core" / "more.py").write_text("from apps.alpha import store\n")
    h = f.house(apps=tmp_path / "apps", core=tmp_path / "core", schema=tmp_path / "schema.sql", debt_path=tmp_path / "debt.yaml")
    grown = next(v for v in h["debt"] if v["key"] == "frame:frame-names-piece:alpha")
    assert grown["state"] == "new" and grown["text"].endswith("in 2 lines, up from 1")


def test_routes_are_declared_and_have_one_owner(tmp_path):
    """A piece with routes.py lists its routes in its module file, and no route is answered by two owners."""
    house_at(tmp_path)
    apps = tmp_path / "apps"
    (apps / "alpha" / "routes.py").write_text(textwrap.dedent('''\
        router = APIRouter(prefix="/api/alpha")
        @router.get("/rows")
        def rows(): ...
        @router.delete("/rows/{row_id}")
        def drop(row_id: int): ...
        '''))
    (apps / "gamma" / "routes.py").write_text('router = APIRouter()\n@router.get("/api/alpha/rows")\ndef also(): ...\n')
    paths = {"apps": apps, "core": tmp_path / "core", "schema": tmp_path / "schema.sql", "debt_path": tmp_path / "debt.yaml"}
    h = f.house(**paths)
    got = {(v["piece"], v["kind"], v["subject"]) for v in h["debt"]}
    assert ("alpha", "missing-field", "routes") in got and ("gamma", "missing-field", "routes") in got  # routes.py, no list
    assert ("house", "route-two-owners", "GET /api/alpha/rows") in got
    head = (apps / "alpha" / "module.md").read_text()
    (apps / "alpha" / "module.md").write_text(head.replace("shows: [Alpha]\n", "shows: [Alpha]\nroutes:\n  - GET /api/alpha/rows\n  - GET /api/alpha/old\n"))
    got = {(v["piece"], v["kind"], v["subject"]) for v in f.house(**paths)["debt"]}
    assert ("alpha", "routes-mismatch", "GET /api/alpha/old not in routes.py; DELETE /api/alpha/rows/{row_id} not declared") in got
    (apps / "alpha" / "module.md").write_text(head.replace("shows: [Alpha]\n", "shows: [Alpha]\nroutes:\n  - GET /api/alpha/rows\n  - DELETE /api/alpha/rows/{row_id}\n"))
    assert not [v for v in f.house(**paths)["debt"] if v["piece"] == "alpha" and "routes" in v["kind"] + v["subject"]]


def test_flows_settings_and_split_values(tmp_path):
    """A flow names known kinds; a comma inside a braced value is caught; settings keep their comments; the frame
    writing a piece's table is debt."""
    house_at(tmp_path)
    apps, core = tmp_path / "apps", tmp_path / "core"
    head = (apps / "alpha" / "module.md").read_text()
    assert "sources: {alpha feed: {origin: outside}}" in head and "shows: [Alpha]\n" in head
    (apps / "alpha" / "module.md").write_text(head.replace("sources: {alpha feed: {origin: outside}}",
        "sources: {alpha feed: {origin: outside, access: an API, read-only}}").replace("shows: [Alpha]\n",
        "shows: [Alpha]\nflow:\n  - fetch: Read the feed\n  - model: Rank it\n  - dance: Celebrate\n"))
    (core / "api.py").write_text('Q = "INSERT INTO gamma_rows VALUES (1)"\n')
    h = f.house(apps=apps, core=core, schema=tmp_path / "schema.sql", debt_path=tmp_path / "debt.yaml")
    got = {(v["piece"], v["kind"], v["subject"]) for v in h["debt"]}
    assert ("alpha", "bad-field", "flow step kind dance") in got
    assert ("alpha", "bad-field", "flow (a model step, but no goal)") in got
    assert ("alpha", "bad-field", 'sources: a comma split a value at "read-only"; quote it') in got
    assert ("frame", "frame-writes-piece-table", "gamma_rows") in got
    assert f.flow_steps([{"fetch": "Read"}, "save: Keep"]) == [{"kind": "fetch", "text": "Read"}, {"kind": "save", "text": "Keep"}]
    rows = f.app_settings(apps / "alpha" / "app.yaml")
    assert [(r["key"], r["value"], r["note"]) for r in rows][:2] == [("name", "alpha", ""), ("schedule", "*:00/30", "every half hour, it says")]
    assert rows[2]["children"][0]["key"] == "run_cost_cap_usd"
    (tmp_path / "s.sql").write_text("-- The archive: every item. Kept.\nCREATE TABLE items (id);\nCREATE TABLE b (id); -- beside it\n")
    assert f.table_notes(tmp_path / "s.sql") == {"items": "The archive: every item.", "b": "beside it"}


def test_design_notes_are_warnings_that_follow_tables_routes_and_signals(tmp_path):
    """Rule 2's notes clause (owner, 2026-12-04): a piece with no note, a note that is not there, and a module file whose
    tables, routes or signals changed with no note touched since are warnings, never debt."""
    import subprocess
    house_at(tmp_path)
    apps = tmp_path / "apps"
    paths = {"apps": apps, "core": tmp_path / "core", "schema": tmp_path / "schema.sql", "debt_path": tmp_path / "debt.yaml"}
    warns = lambda: {(v["piece"], v["kind"], v["subject"]) for v in f.house(**paths)["warnings"] if v["kind"] in f.NOTE_KINDS}  # noqa: E731
    assert ("alpha", "no-notes", "") in warns() and not [v for v in f.house(**paths)["debt"] if v["kind"] in f.NOTE_KINDS]
    mod = apps / "alpha" / "module.md"
    mod.write_text(mod.read_text().replace("budget: {run_cost_cap_usd: 0.1}\n", "budget: {run_cost_cap_usd: 0.1}\nnotes: [wiki/notes/alpha.md]\n"))
    assert ("alpha", "note-missing", "wiki/notes/alpha.md") in warns()  # outside git the history check finds nothing
    (tmp_path / "wiki" / "notes").mkdir(parents=True)
    (tmp_path / "wiki" / "notes" / "alpha.md").write_text("# Alpha\n")

    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null",
                        "-c", "commit.gpgsign=false", *a], check=True, capture_output=True)
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "alpha with its note")
    assert not [w for w in warns() if w[0] == "alpha"]  # the first commit wrote the note with the module file
    mod.write_text(mod.read_text().replace("emits: {event.found: {}}", "emits: {event.found: {}, links.found: {}}"))
    git("commit", "-qam", "a new signal, no note")
    [w] = [w for w in warns() if w[0] == "alpha"]
    assert w[1] == "notes-behind" and w[2].startswith("signals in ")
    mod.write_text(mod.read_text().replace("purpose: Fetch the alpha feed.", "purpose: Fetch the alpha feed, gently."))
    git("commit", "-qam", "words only")  # a change that is not to tables, routes or signals does not hide the older one
    assert [w for w in warns() if w[0] == "alpha"][0][1] == "notes-behind"
    (tmp_path / "wiki" / "notes" / "alpha.md").write_text("# Alpha\n\nIt also sends links.found.\n")
    git("commit", "-qam", "the note catches up")
    assert not [w for w in warns() if w[0] == "alpha"]
