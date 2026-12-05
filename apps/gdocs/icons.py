"""A symbol for each section and each tool of the SOP, drawn inline.

The house loads nothing from outside, so there is no icon font and no CDN; these are SVG paths in the house's
own line style, the one the bottom bar uses: a 24×24 box, no fill, `currentColor` stroke at 1.8, round caps.
No emoji either: the server has no emoji font and phones draw them differently.

A tool's symbol is inferred from words in its name, so a tool the owner adds to the document next month gets a
sensible symbol with no config. When no word matches, the tool falls back to its section's symbol, which is
always right if less specific. The mapping came from the architect's reading of the lab, 2026-12-04.
"""
from __future__ import annotations

import re

# Each icon is the inside of a 24×24 <svg>. Drawn to read at 1.25rem on a phone: few strokes, nothing under 2px
# apart at that size, and a silhouette that survives being small.
PATHS: dict[str, str] = {
    # --- sections ---
    "book": '<path d="M12 6.4C10.4 5 8.2 4.4 5 4.4v13c3.2 0 5.4.6 7 2 1.6-1.4 3.8-2 7-2v-13c-3.2 0-5.4.6-7 2Z"/>'
            '<path d="M12 6.4v13"/>',
    "beam-wafer": '<path d="M8 3h8"/><path d="m8 3 3.3 10"/><path d="m16 3-3.3 10"/><path d="M4 17h16"/>'
                  '<path d="M7 20h10"/>',
    "beaker": '<path d="M9.5 3h5"/><path d="M10 3v6L5.6 17.6A1.8 1.8 0 0 0 7.2 20h9.6a1.8 1.8 0 0 0 1.6-2.4L14 9V3"/>'
              '<path d="M7.8 14h8.4"/>',
    "layers-down": '<path d="m12 3-5 3.5 5 3.5 5-3.5z"/><path d="m5 11 7 4.5 7-4.5"/><path d="m5 15.8 7 4.5 7-4.5"/>',
    "trench": '<path d="M4 8h5v7h6V8h5"/><path d="M4 8v11h16V8"/>',
    "microscope": '<path d="M9 4h3l1.5 7h-6L9 4Z"/><path d="M10.5 11 9 15"/><path d="M6 20h12"/>'
                  '<path d="M8 20a5 5 0 0 1 8-4"/>',
    "wrench": '<path d="M15.5 4.2a4.6 4.6 0 0 0-5.9 5.9l-5 5a1.7 1.7 0 0 0 2.4 2.4l5-5a4.6 4.6 0 0 0 5.9-5.9l-2.6 2.6'
              '-2.4-.6-.6-2.4 2.6-2.6Z"/>',
    "chip-wires": '<path d="M8 9h8v8H8z"/><path d="M8 12H4"/><path d="M20 12h-4"/><path d="M12 9V5"/>'
                  '<path d="M12 21v-4"/>',
    # --- tools ---
    "e-beam": '<path d="M7 3h10"/><path d="M12 3v9"/><path d="M9.6 8.4 12 12l2.4-3.6"/><path d="M5 18h14"/>'
              '<circle cx="12" cy="14.6" r="1.1"/>',
    "monitor": '<path d="M3.5 5h17v10h-17z"/><path d="M9 19h6"/><path d="M12 15v4"/>',
    "laser": '<path d="M12 3v6"/><path d="M6.5 5.5 9 8"/><path d="M17.5 5.5 15 8"/>'
             '<path d="M8.5 9h7l-1.2 4.5h-4.6z"/><path d="M12 13.5V21"/>',
    "beaker-hazard": '<path d="M9.5 3h5"/><path d="M10 3v6l-4.4 8.6A1.8 1.8 0 0 0 7.2 20h9.6a1.8 1.8 0 0 0 1.6-2.4L14 9V3"/>'
                     '<path d="M12 12v2.6"/><path d="M12 17.1v.1"/>',
    "spinner": '<circle cx="12" cy="12" r="5.2"/><circle cx="12" cy="12" r="1"/>'
               '<path d="M12 3.4a8.6 8.6 0 0 1 6.1 2.5"/><path d="M12 20.6a8.6 8.6 0 0 1-6.1-2.5"/>',
    "peel": '<path d="M4 17h16"/><path d="M4 13h7"/><path d="M11 13c3.5 0 5-2.2 5-5.2 0-1 1-1.6 1.8-1"/>',
    "waves": '<path d="M4 7h16v12H4z"/><path d="M6 11.5c1.5-1.4 3-1.4 4.5 0s3 1.4 4.5 0 3-1.4 4.5 0"/>'
             '<path d="M6 15.5c1.5-1.4 3-1.4 4.5 0s3 1.4 4.5 0 3-1.4 4.5 0"/>',
    "evaporator": '<path d="M5 4h14v12a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z"/><path d="M12 16V9"/>'
                  '<path d="M9.6 11.4 12 9l2.4 2.4"/><circle cx="12" cy="6.6" r="1"/>',
    "evaporator-tilt": '<path d="M5 4h14v12a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z"/><path d="M14.5 16 9.5 9"/>'
                       '<path d="M9.2 11.9 9.5 9l2.9.4"/><circle cx="15" cy="6.6" r="1"/>',
    "plasma": '<path d="M5 5h14v9H5z"/><path d="M8 19h8"/><path d="M12 14v5"/>'
              '<path d="m9.5 7-1.6 2.6h2.4L8.7 12"/><path d="m15.3 7-1.6 2.6h2.4L14.5 12"/>',
    "ion-beam": '<path d="M8 3h8l-1.5 5h-5z"/><path d="M12 8v6"/><path d="M9.8 11.6 12 14l2.2-2.4"/>'
                '<path d="M4.5 18h15"/>',
    "sem": '<path d="M12 3v5"/><path d="M9.8 5.6 12 8l2.2-2.4"/><path d="M8 8h8l-1.3 4H9.3z"/>'
           '<path d="M5 20h14"/><path d="M12 12v5"/><circle cx="12" cy="18.6" r="1.2"/>',
    "probe": '<path d="M4 20h16"/><path d="M18 4 8.5 16.5"/><path d="m8.5 16.5-1.2 2.9 2.7-1.6"/>',
    "thin-film": '<path d="M12 3v4"/><path d="M12 7 7 12"/><path d="M12 7l5 5"/><path d="M4 13h16"/>'
                 '<path d="M4 17h16"/>',
    "stylus": '<path d="M4 6v5"/><path d="M4 11h6l1.5-4h8.5"/><path d="M8 4.5 9.6 9.5"/>'
              '<path d="M4 20h16"/>',
    "uv-lamp": '<path d="M7 4h10v4H7z"/><path d="M9 8v2.5"/><path d="M12 8v3.5"/><path d="M15 8v2.5"/>'
               '<path d="M5.5 15h13"/><path d="M8 19h8"/>',
    "saw": '<circle cx="12" cy="11" r="6"/><circle cx="12" cy="11" r="1.1"/>'
           '<path d="M12 5v1.8"/><path d="M18 11h-1.8"/><path d="M12 17v-1.8"/><path d="M6 11h1.8"/>'
           '<path d="m16.2 6.8-1.2 1.2"/><path d="m16.2 15.2-1.2-1.2"/><path d="m7.8 15.2 1.2-1.2"/>'
           '<path d="m7.8 6.8 1.2 1.2"/>',
    "bond": '<path d="M4 17h4"/><path d="M16 17h4"/><path d="M8 17c0-5 8-5 8 0"/>'
            '<circle cx="8" cy="17" r="1.2"/><circle cx="16" cy="17" r="1.2"/>',
    "pcb": '<path d="M4.5 4.5h15v15h-15z"/><path d="M8 8h3v3H8z"/><path d="M13 8h3"/><path d="M13 11h3"/>'
           '<path d="M8 15h8"/><circle cx="9.5" cy="15" r=".9"/>',
}

# Section symbols, by a word in the section's title. First match wins, so order matters.
SECTIONS: tuple[tuple[str, str], ...] = (
    ("start", "book"), ("ebl", "beam-wafer"), ("photolith", "beam-wafer"), ("wet bench", "beaker"),
    ("deposition", "layers-down"), ("etch", "trench"), ("characteriz", "microscope"),
    ("miscellaneous", "wrench"), ("packaging", "chip-wires"),
)

# Tool symbols, by a word in the tool's name. First match wins, so the specific ones come before the general.
TOOLS: tuple[tuple[str, str], ...] = (
    ("ebpg", "e-beam"), ("raith", "e-beam"),
    ("beamer", "monitor"),
    ("mla", "laser"), ("heidelberg", "laser"),
    ("koh", "beaker-hazard"), ("piranha", "beaker-hazard"),
    ("spinning", "spinner"), ("spinner", "spinner"),
    ("liftoff", "peel"), ("strip resist", "peel"),
    ("sonication", "waves"),
    ("plassys", "evaporator-tilt"),
    ("lesker", "evaporator"), ("kjl", "evaporator"), ("evaporator", "evaporator"), ("sputter", "evaporator"),
    ("ox-gen", "plasma"), ("oxgen", "plasma"), ("rie", "plasma"), ("asher", "plasma"), ("plasma", "plasma"),
    ("ion mill", "ion-beam"), ("mill", "ion-beam"),
    ("sem", "sem"),
    ("micromanipulator", "probe"), ("probe", "probe"),
    ("filmetric", "thin-film"), ("ellipsom", "thin-film"),
    ("dektak", "stylus"), ("profilom", "stylus"),
    ("ozone", "uv-lamp"), ("uv", "uv-lamp"),
    ("saw", "saw"), ("dicing", "saw"), ("disco", "saw"),
    ("bonder", "bond"), ("bonding", "bond"),
    ("pcb", "pcb"),
    ("wbflex", "beaker"), ("bench", "beaker"),
)

_WORD = re.compile(r"[^a-z0-9]+")


def _flat(name: str) -> str:
    """A name reduced to spaced lowercase words, so "Ox-gen", "ox gen" and "OX_GEN" all match the same entry."""
    return " " + _WORD.sub(" ", (name or "").lower()).strip() + " "


def _has(flat: str, word: str) -> bool:
    return _flat(word).strip().join((" ", " ")) in flat or f" {_flat(word).strip()}" in flat


def for_section(title: str) -> str:
    """The icon key for a section, or "book" for one the lab has not taught us yet."""
    flat = _flat(title)
    for word, key in SECTIONS:
        if _has(flat, word):
            return key
    return "book"


def for_tool(title: str, section_title: str = "") -> str:
    """The icon key for a tool, inferred from its name; a name we do not know falls back to its section's."""
    flat = _flat(title)
    for word, key in TOOLS:
        if _has(flat, word):
            return key
    return for_section(section_title)


def svg(key: str, cls: str = "ic") -> str:
    """The icon as inline SVG. An unknown key draws nothing rather than a broken box."""
    inner = PATHS.get(key)
    if not inner:
        return ""
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{inner}</svg>'


# One hue per section for the colour look, in the fixed order the sections appear, never cycled: a ninth
# section falls back to the ink colour rather than reusing the first section's hue. These are the validated
# categorical theme from the house's chart guidance; the light steps are darkened from it so every one clears
# 3:1 against #ffffff, which is the brightest surface any of the seven styles uses. Both columns pass the
# palette validator on the house's extreme surfaces, white and black.
#
# Colour here is redundant. A section is already told apart by its heading, its position and its own icon
# shape, so no reader has to tell two hues apart to know what they are looking at. That matters, because eight
# hues cannot be made colourblind-distinct as a set when any two may be compared: the guidance caps that at
# three. These eight clear the adjacent-pair gates and group a section's rows; they never carry meaning alone.
HUES: tuple[tuple[str, str, str], ...] = (
    ("blue", "#2a78d6", "#3987e5"),
    ("orange", "#c24a18", "#d95926"),
    ("aqua", "#0f8a5f", "#199e70"),
    ("yellow", "#9a6a00", "#c98500"),
    ("magenta", "#c0537a", "#d55181"),
    ("green", "#008300", "#008300"),
    ("violet", "#6250d6", "#9085e9"),
    ("red", "#cf3433", "#e66767"),
)


def hue(i: int) -> str:
    """The class name for the i-th section's hue (0-based), or "" past the end of the palette."""
    return HUES[i][0] if 0 <= i < len(HUES) else ""


def css() -> str:
    """The hue classes, light and dark, as the stylesheet needs them."""
    light = "\n".join(f'.toc[data-icons=colour] .{n} .ic{{color:{lo}}}' for n, lo, _ in HUES)
    dark = "\n".join(f'  .toc[data-icons=colour] .{n} .ic{{color:{hi}}}' for n, _, hi in HUES)
    return (light + "\n@media (prefers-color-scheme: dark){\n" + dark + "\n}\n"
            + ":root[data-theme=dark]{\n" + dark.replace(".toc", ".toc") + "\n}\n")
