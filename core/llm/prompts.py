"""Versioned prompt files: a `---` header with `version:` then the template body."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    body: str

    def render(self, **kw: str) -> str:
        out = self.body
        for k, v in kw.items():
            out = out.replace("{{" + k + "}}", v)
        return out


def load_prompt(path: Path) -> Prompt:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"{path}: missing version header")
    _, header, body = text.split("---", 2)
    meta = yaml.safe_load(header) or {}
    if "version" not in meta:
        raise ValueError(f"{path}: header has no `version`")
    return Prompt(name=path.stem, version=str(meta["version"]), body=body.strip("\n"))
