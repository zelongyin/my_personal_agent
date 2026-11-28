"""Numbered rules in an owner-written markdown file: read them, and work out the file after one rule is added, changed
or removed. Plain text in and out; nothing here writes a file or knows which piece the file belongs to.

A rule list is the run of `N. text` items under one `## <heading>` (continuation lines indented, blank lines between
items allowed), up to the next `## ` heading or the end. Changing the list renumbers it 1, 2, 3 … and keeps every other
line of the file as it was, so the owner's own line breaks in the rules they did not touch stay."""
from __future__ import annotations

import re

ITEM = re.compile(r"^(\d+)\.\s+(.*)$")


class RuleError(ValueError):
    pass


def _section(lines: list[str], heading: str) -> tuple[int, int]:
    """(first line after the heading, line where the section ends)."""
    want = heading.strip().lower()
    start = next((i + 1 for i, ln in enumerate(lines) if ln.startswith("## ") and ln[3:].strip().lower() == want), None)
    if start is None:
        raise RuleError(f"no '## {heading}' section")
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return start, end


def read(text: str, heading: str) -> list[tuple[int, str]]:
    """The rules under `heading` as (number, text on one line), in file order."""
    lines = text.splitlines()
    start, end = _section(lines, heading)
    out: list[list] = []
    for ln in lines[start:end]:
        m = ITEM.match(ln)
        if m:
            out.append([int(m.group(1)), m.group(2).strip()])
        elif out and ln.startswith((" ", "\t")) and ln.strip():
            out[-1][1] += " " + ln.strip()
    return [(n, t) for n, t in out]


def one_line(text: str, limit: int = 600) -> str:
    t = " ".join(str(text or "").split())
    if not t:
        raise RuleError("the rule is empty")
    if len(t) > limit:
        raise RuleError(f"the rule is longer than {limit} characters")
    if t.startswith("#"):
        raise RuleError("a rule cannot start with #")
    return t


def change(text: str, heading: str, action: str, ref: int = 0, rule: str = "") -> tuple[str, str, str]:
    """(the new file text, the rule as it read before, as it reads after) for one change. `action` is add (at the end),
    edit (rule number `ref` becomes `rule`) or remove (rule `ref`). Raises RuleError when it cannot apply."""
    rules = read(text, heading)
    if action in ("edit", "remove") and ref not in dict(rules):
        raise RuleError(f"there is no rule {ref}")
    if action == "add":
        before, after = "", one_line(rule)
    elif action == "edit":
        before, after = dict(rules)[ref], one_line(rule)
    elif action == "remove":
        before, after = dict(rules)[ref], ""
    else:
        raise RuleError(f"unknown action '{action}'")
    lines = text.splitlines()
    start, end = _section(lines, heading)
    head: list[str] = []
    blocks: list[list[str]] = []  # the raw lines of each item, the blank lines after it included
    for ln in lines[start:end]:
        if ITEM.match(ln):
            blocks.append([ln])
        elif blocks:
            blocks[-1].append(ln)
        else:
            head.append(ln)
    kept = []
    for blk, (n, _) in zip(blocks, rules, strict=True):
        if action == "remove" and n == ref:
            continue
        if action == "edit" and n == ref:
            blk = [f"{n}. {after}"] + [ln for ln in blk[1:] if not ln.strip()]
        kept.append(blk)
    if action == "add":
        if kept:
            while len(kept[-1]) > 1 and not kept[-1][-1].strip():
                kept[-1].pop()
        elif head and head[-1].strip():
            head.append("")
        kept.append([f"0. {after}"] + ([""] if end < len(lines) else []))
    body = list(head)
    for i, blk in enumerate(kept, 1):
        body += [ITEM.sub(lambda m, i=i: f"{i}. {m.group(2)}", blk[0], count=1)] + blk[1:]
    return "\n".join(lines[:start] + body + lines[end:]) + "\n", before, after
