"""A beam write's fields, its four steps and its calculations: the one list the store, the import, the page and the
tests read. Modelled on the lab's sheet "ATS EBPG Beamwrites 2024-2025" (one column per write), read on the owner's ask
on 2026-12-12; the page does the same sums live in beamwrite.js, and the tests hold both to the sheet's own values."""
from __future__ import annotations

import datetime as dt
import re

QUADS = ["TL", "TR", "BL", "BR"]
CORNERS = ["TL", "TR", "BL", "BR"]
MARKS = ["TL", "TR", "BR", "BL"]


def _f(key, label, kind="num", sheet=None, choices=None, unit="", eg=""):
    return {"key": key, "label": label, "kind": kind, "sheet": sheet or label, "choices": choices or [], "unit": unit, "eg": eg}


STEPS = [
    {"key": "setup", "title": "Setup", "fields": [
        _f("date", "Date", "date"), _f("people", "People", "text"), _f("pattern", "Pattern", "text"),
        _f("ebpg", "EBPG", "choice", "which EBPG", ["1", "2"]),
        _f("bss_nm", "BSS", sheet="BSS [nm]", unit="nm"), # the beam file, named by its current (owner, 2026-12-12); the key stays current_pa so saved writes keep their value
        _f("current_pa", "Beam", "text", "current (pA)", unit="nA", eg="5na_200.beam_100"),
        _f("dose", "Dose", unit="µC/cm²", sheet="dose"),
        _f("grid_nm", "Write grid", sheet="write grid res [nm]", unit="nm"),
        _f("mainfield_nm", "Main field res", sheet="mainfield res [nm]", unit="nm"),
        _f("subfield_nm", "Subfield res", sheet="subfield res [nm]", unit="nm"),
        _f("fill", "Shape filling", "text", "shape filling"),
        _f("holder", "Holder", "text", "Holder name"), _f("quadrant", "Quadrant", "choice", "Holder quadrant", QUADS),
        _f("table_coords", "Adjust table coords", "yesno", "adjust table coords?"),
        _f("height_um", "Height", "text", "height [um]", unit="µm"), _f("tilt", "Tilt", "text", "tilt [um/mm]", unit="µm/mm"),
        _f("rotation_deg", "Rotation", sheet="rotation [deg]", unit="°"),
        _f("springs", "Release springs", "yesno", "release springs?"),
    ]},
    {"key": "optical", "title": "Optical alignment", "fields": [
        _f("tl_x", "Chip TL x", sheet="TL optical x"), _f("tl_y", "Chip TL y", sheet="TL optical y"),
        _f("br_x", "Chip BR x", sheet="BR optical x"), _f("br_y", "Chip BR y", sheet="BR optical y"),
        _f("mark_type", "Mark type", "text", "mark type"),
        _f("corner", "Chip corner", "choice", "chip corner type", CORNERS),
        _f("corner_x", "Corner x", sheet="chip corner x"), _f("corner_y", "Corner y", sheet="chip corner y"),
        *[_f(f"m{m.lower()}_{a}", f"{m} mark {a}", sheet=f"{m} mark optical {a}") for m in MARKS for a in "xy"],
    ]},
    {"key": "sem", "title": "Find chip in SEM", "fields": [
        _f("pumping", "Started pumping", "time", "time started pumping"),
        _f("transferred", "Transferred", "time", "time transfered"),
        _f("corner_sem_x", "Corner SEM x", sheet="chip corner SEM x"), _f("corner_sem_y", "Corner SEM y", sheet="chip corner SEM y"),
        *[_f(f"s{m.lower()}_{a}", f"{m} mark SEM {a}", sheet=f"{m} mark SEM {a}") for m in MARKS for a in "xy"],
    ]},
    {"key": "write", "title": "Write", "fields": [
        _f("start", "Start", "time", "start time"), _f("end", "End", "time", "end time"),
        _f("notes", "Notes", "text", "-"),
    ]},
]
FIELDS = {f["key"]: f for s in STEPS for f in s["fields"]}
# what Copy last carries into a new write: the setup that repeats, not the day's measurements
COPY = ["people", "pattern", "ebpg", "bss_nm", "current_pa", "dose", "grid_nm", "mainfield_nm", "subfield_nm", "fill",
        "holder", "quadrant", "table_coords", "springs", "mark_type", "corner"]


def num(v) -> float | None:
    try:
        return float(str(v).strip().replace("−", "-"))
    except (TypeError, ValueError):
        return None


def _r(x: float | None) -> float | None:
    """Three decimals, half away from zero as Sheets shows them (157.0085 is 157.009, where round() says 157.008)."""
    if x is None:
        return None
    from decimal import ROUND_HALF_UP, Decimal
    return float(Decimal(repr(round(x, 9))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)) + 0.0


def minutes(a, b) -> int | None:
    def t(s):
        m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})(?::\d{2})?\s*(am|pm)?\s*", str(s or ""), re.I)
        if not m:
            return None
        h = int(m.group(1)) % 12 + (12 if (m.group(3) or "").lower() == "pm" else 0) if m.group(3) else int(m.group(1))
        return h * 60 + int(m.group(2))
    x, y = t(a), t(b)
    return None if x is None or y is None else (y - x) % (24 * 60)


def calc(f: dict) -> dict:
    """The sheet's sums: chip center and width from the optical TL/BR, the corner's offset between the optical and the
    SEM (delta = SEM - optical), each mark's expected SEM position (optical + delta), and the write's duration."""
    g = {k: num(f.get(k)) for k in FIELDS if FIELDS[k]["kind"] == "num"}
    out: dict = {}
    for a in "xy":
        tl, br = g.get(f"tl_{a}"), g.get(f"br_{a}")
        out[f"center_{a}"] = _r((tl + br) / 2) if tl is not None and br is not None else None
        out[f"width_{a}"] = _r(abs(tl - br)) if tl is not None and br is not None else None
        c, s = g.get(f"corner_{a}"), g.get(f"corner_sem_{a}")
        d = s - c if c is not None and s is not None else None
        out[f"delta_{a}"] = _r(d)
        for m in MARKS:
            o = g.get(f"m{m.lower()}_{a}")
            out[f"a{m.lower()}_{a}"] = _r(o + d) if o is not None and d is not None else None
    out["duration_min"] = minutes(f.get("start"), f.get("end"))
    return out


def hints(src: dict) -> dict:
    """From the write a new one was copied from: each mark's offset from the chip corner, so once the new corner is
    found the page can say where to look for each mark."""
    out = {}
    for m in MARKS:
        for a in "xy":
            o, c = num(src.get(f"m{m.lower()}_{a}")), num(src.get(f"corner_{a}"))
            if o is not None and c is not None:
                out[f"m{m.lower()}_{a}"] = _r(o - c)
    return out


def iso_day(v) -> str:
    """'12/6/2026' or '20240725' to 2026-12-06 / 2024-07-25; '' when it is neither."""
    s = str(v or "").strip()
    for fmt in ("%m/%d/%Y", "%Y%m%d", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def clean(key: str, value) -> str:
    """One field's value as kept: a short string, checked against the field's kind."""
    f = FIELDS.get(key)
    if f is None:
        raise ValueError(f"no field {key!r}")
    v = re.sub(r"\s+", " ", str(value if value is not None else "")).strip()[:300 if key == "notes" else 120]
    if not v:
        return ""
    if f["kind"] == "choice" and v not in f["choices"]:
        raise ValueError(f"{f['label']} is one of {', '.join(f['choices'])}")
    if f["kind"] == "yesno":
        v = {"yes": "Yes", "no": "No"}.get(v.lower(), "")
        if not v:
            raise ValueError(f"{f['label']} is Yes or No")
    if f["kind"] == "date":
        v = iso_day(v) or ""
        if not v:
            raise ValueError("the date is YYYY-MM-DD")
    return v
