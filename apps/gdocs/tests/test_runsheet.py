"""A run sheet reads like a tool recipe (owner, 2026-12-12): stages, numbered steps, settings, notes, recipe links."""
from apps.gdocs import runsheet


def para(text, style="NORMAL_TEXT"):
    return {"paragraph": {"elements": [{"textRun": {"content": text + "\n"}}], "paragraphStyle": {"namedStyleType": style}}}


def row(a, b=""):
    cell = lambda t: {"content": [para(x) for x in t.split("\n")] if t else []}  # noqa: E731
    return {"tableCells": [cell(a), cell(b)]}


DOC = {"tabs": [{"documentTab": {"body": {"content": [
    para("SNF Circuit Fab Process", "TITLE"), para("Based on the S127 run."),
    {"table": {"columns": 2, "tableRows": [
        row("Recipe", "Notes"),
        row("Wafer Clean and Sputtering"),
        row("Nb sputter at SNF lesker3\nDeposition pressure = 1.3 mTorr\nPower = 250 W DC", "Sunada:\n1.3 mTorr good."),
        row("Optical Write on Heidelberg 2\nDose:\t 60      Defocus: 0    Laser: 375 nm\nPrepare 45:15 mL IPA:H20"),
        row("Ox-gen:\nEtch : Etch w descum O2 Ar Cl2\nSet temp 40C"),
        row("ZY note: strip resist first\n(Optional) Dicing:\nDisco saw\nResist Strip:\nPiranha 10 min"),
    ]}},
    para("Switch to Dolan process for ATS"),
    {"table": {"columns": 2, "tableRows": [row("Ebeam Lithography"), row("Liftoff\nNMP soak for 3-4 hours", "No sonication")]}},
    para("Dicing recommendation"), para("SPR220-7 2000 rpm"),
]}}}]}


def test_tables_become_stages_and_numbered_steps():
    s = runsheet.parse(DOC)
    assert s["title"] == "SNF Circuit Fab Process" and s["intro"] == ["Based on the S127 run."]
    assert (s["steps"], s["sections"]) == (5, 2)
    kinds = [b["kind"] for b in s["blocks"]]
    assert kinds == ["section", "step", "step", "step", "step", "note", "section", "step", "note"]
    nb = s["blocks"][1]
    assert nb["title"] == "Nb sputter at SNF lesker3" and nb["n"] == 1
    assert [(x["label"], x["value"]) for x in nb["items"]] == [("Deposition pressure", "1.3 mTorr"), ("Power", "250 W DC")]
    assert nb["notes"] == [{"who": "Sunada", "text": "1.3 mTorr good."}]
    heid = s["blocks"][2]
    assert [(x.get("label"), x.get("value")) for x in heid["items"][:3]] == [("Dose", "60"), ("Defocus", "0"), ("Laser", "375 nm")]
    assert heid["items"][3] == {"text": "Prepare 45:15 mL IPA:H20"}  # a ratio is not a setting
    strip = s["blocks"][4]
    assert strip["title"] == "(Optional) Dicing · Resist Strip" and strip["notes"][0]["text"] == "ZY note: strip resist first"
    assert [r["kind"] for r in strip["runs"]] == ["group", "lines", "group", "lines"]
    assert s["blocks"][5]["title"] == "Switch to Dolan process for ATS" and not s["blocks"][5]["after"]
    assert s["blocks"][-1]["after"] and s["blocks"][-1]["title"] == "Dicing recommendation" and s["blocks"][-1]["lines"] == ["SPR220-7 2000 rpm"]


def test_a_step_on_a_recipe_tool_links_its_recipes():
    s = runsheet.parse(DOC)
    recipes = [{"title": "Ox-gen etch", "href": "lab/recipes/oxgen-etch.html", "keys": {"ox gen"}},
               {"title": "Nova SEM", "href": "lab/recipes/nova.html", "keys": {"nova sem"}}]
    runsheet.link_recipes(s, recipes)
    ox = next(b for b in s["blocks"] if b.get("title") == "Ox-gen")
    assert [r["title"] for r in ox["recipes"]] == ["Ox-gen etch"]
    assert all(not b.get("recipes") for b in s["blocks"] if b.get("kind") == "step" and b["title"] != "Ox-gen")


def test_a_document_without_tables_is_not_a_run_sheet():
    assert runsheet.parse({"tabs": [{"documentTab": {"body": {"content": [para("Just text")]}}}]})["blocks"] == []
