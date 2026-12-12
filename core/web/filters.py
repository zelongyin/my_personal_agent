"""Template helpers: arXiv TeX to readable text, plain source names, short day labels, the score histogram,
and the site's appearance defaults (style, accent, text size, spacing, theme)."""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

from markupsafe import Markup, escape

# ---- TeX in arXiv titles and abstracts -> text. The site loads nothing external, so no MathJax. ----
_GREEK = ("alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi rho sigma "
          "tau upsilon phi varphi chi psi omega").split()
CMD = dict(zip(_GREEK, "α β γ δ ε ε ζ η θ ϑ ι κ λ μ ν ξ π ρ σ τ υ φ φ χ ψ ω".split(), strict=True)) | {
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    "times": "×", "cdot": "·", "pm": "±", "mp": "∓", "approx": "≈", "sim": "∼", "simeq": "≃", "leq": "≤", "le": "≤", "geq": "≥",
    "ge": "≥", "neq": "≠", "ne": "≠", "ll": "≪", "gg": "≫", "infty": "∞", "to": "→", "rightarrow": "→", "leftarrow": "←",
    "leftrightarrow": "↔", "hbar": "ħ", "ell": "ℓ", "partial": "∂", "nabla": "∇", "langle": "⟨", "rangle": "⟩", "dagger": "†",
    "otimes": "⊗", "oplus": "⊕", "sum": "∑", "prod": "∏", "int": "∫", "propto": "∝", "circ": "°", "prime": "′", "ldots": "…",
    "dots": "…", "cdots": "⋯",
}
_FONT = (r"mathrm|mathbf|mathit|mathcal|mathsf|mathtt|mathbb|mathfrak|mathscr|boldsymbol|bm|text|textrm|textbf|textit|"
         r"textsf|texttt|emph|operatorname|rm|bf")
_ACCENT = {'"': "\u0308", "'": "\u0301", "`": "\u0300", "^": "\u0302", "~": "\u0303", "c": "\u0327", "v": "\u030c"}
_BB = {"Z": "ℤ", "R": "ℝ", "C": "ℂ", "N": "ℕ", "Q": "ℚ"}


def _math(s: str) -> str:
    """One $...$ span, already HTML-escaped, to text with <sub>/<sup>."""
    s = re.sub(r"\\mathbb\s*\{([ZRCNQ])\}", lambda m: _BB[m.group(1)], s)
    for _ in range(3):  # nested font commands
        s = re.sub(rf"\\(?:{_FONT})\s*\{{([^{{}}]*)\}}", r"\1", s)
    s = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"\1/\2", s)
    s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"√\1", s)
    s = re.sub(r"\\([A-Za-z]+) ?", lambda m: CMD.get(m.group(1), m.group(1)), s)  # TeX drops the space after a command
    s = s.replace("-", "\u2212")
    s = re.sub(r"\\[,;:! ]", "\u2009", s).replace("\\%", "%").replace("\\&amp;", "&amp;").replace("\\{", "{").replace("\\}", "}")
    s = re.sub(r"\^\{([^{}]*)\}|\^(\S)", lambda m: "<sup>%s</sup>" % (m.group(1) if m.group(1) is not None else m.group(2)), s)
    s = re.sub(r"_\{([^{}]*)\}|_(\S)", lambda m: "<sub>%s</sub>" % (m.group(1) if m.group(1) is not None else m.group(2)), s)
    return s.replace("{", "").replace("}", "").replace("~", "\u00a0")


def tex(text: str | None, source: str = "") -> str:
    """arXiv only: other sources use `$` for money ("valued at $1.1T")."""
    if not text or source != "arxiv":
        return text or ""
    s = re.sub(r"\{?\\([\"'`^~cv])\{?([A-Za-z])\}?\}?", lambda m: m.group(2) + _ACCENT[m.group(1)], text)  # Schr\"odinger
    s = unicodedata.normalize("NFC", str(escape(s)))
    return Markup(re.sub(r"\$([^$]+)\$", lambda m: _math(m.group(1)), s))


SOURCE_NAMES = {"arxiv": "arXiv", "rss": "feeds", "hn": "Hacker News", "github_search": "GitHub", "github_releases": "GitHub releases"}


SHORT_TAGS = {"Error correction": "QEC", "Quantum sensing": "Sensing", "Quantum science": "Quantum"}
TAG_CHARS = 24  # the most tag text an item shows, all tags together


def shorttags(tags: list[str] | None, limit: int = TAG_CHARS) -> list[dict]:
    """Short tag labels that fit beside the authors: "Readout, control & packaging" -> "Readout". "Other" says nothing and is
    dropped; tags are added until their total length would pass `limit` (the first always shows). [{short, full}]"""
    out, total = [], 0
    for t in tags or []:
        t = (t or "").strip()
        if not t or t.lower() == "other":
            continue
        short = SHORT_TAGS.get(t) or re.split(r"\s*(?:,|&|\band\b)\s*", t)[0]
        if out and total + len(short) > limit:
            break
        out.append({"short": short, "full": t})
        total += len(short)
    return out


def srcname(source: str) -> str:
    return SOURCE_NAMES.get(source, source)


def dayshort(day: str) -> str:
    """'2026-11-08' -> 'Sun 8'."""
    return dt.date.fromisoformat(day).strftime("%a %-d")


def hist(items: list[dict]) -> list[dict]:
    """Items per score 0..10: [{s, n, h}] with h = bar height in % of the tallest."""
    counts = [0] * 11
    for i in items:
        counts[max(0, min(10, int(i["score"])))] += 1
    top = max(counts) or 1
    return [{"s": s, "n": n, "h": round(100 * n / top)} for s, n in enumerate(counts)]


# ---- appearance: site default from settings.yaml (web.appearance); each device can override it on the Settings tab ----
APPEARANCE = {
    "style": ("triage", "contents", "classic", "instrument", "swiss", "focus", "pixel-tech", "cyber"),  # first = fallback
    "accent": ("", "sapphire", "teal", "plum", "amber", "graphite"),  # "" = the style's own
    "size": ("m", "s", "l", "xl"),
    "density": ("regular", "compact", "airy"),
    "theme": ("auto", "light", "dark"),
    "icon": ("", "xmon", "pixel"),  # home-screen icon; "" = match the style (pixel for Pixel-tech)
    "font": ("", "grotesk", "serif", "legible", "phone"),  # "" = the style's own; grotesk = Archivo, Swiss's face
    "scene": ("", "off", "gallery-v1"),
    "bubble": ("", "night", "forest", "plum", "paper", "glass"),  # the owl's chat bubbles on the lab; "" = ink (deep blue)  # Home scene: "" = the current one (cryolab-v1, every style), then archived ones; see core/web/shell/scenes/README.md
}


def appearance(cfg) -> dict:
    """Validated defaults; anything unknown falls back to the first allowed value."""
    def get(key):
        if cfg is None:
            return None
        return cfg.get(key) if isinstance(cfg, dict) else getattr(cfg, key, None)
    out = {}
    for key, allowed in APPEARANCE.items():
        v = get(key)
        v = "" if v is None else str(v)
        out[key] = v if v in allowed else allowed[0]
    return out
