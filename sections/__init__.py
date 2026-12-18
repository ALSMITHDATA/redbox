"""Shared contract for section modules.

Each module in this package exposes `build(ctx) -> Section | list[Section]`. A Section is
plain data; the Typst template decides how it looks.

Optional `finalize(ctx)`: called after a successful render, to advance or
clear the module's own state (e.g. notes are archived and emptied).

Block types (dicts):
    {"type": "heading", "text": str}
    {"type": "para", "text": str}
    {"type": "verse", "lines": [str, ...], "leading"?: em}   # optional wide spacing
    {"type": "scansion", "lines": [[{"t", "m"} | {"sep"}, ...], ...]}   # see progymnasmata.py
    {"type": "bullets", "items": [str, ...]}
    {"type": "writing", "lines": int}        # ruled space for handwriting
    {"type": "notepages", "pages": int}      # whole ruled pages: fills the current one, then n-1 more
    {"type": "rows", "rows": [[left, right], ...]}   # two-column list (times, labels)
    {"type": "table", "header": [str, ...], "rows": [[str, ...], ...], "align": [str, ...]}
    {"type": "scan", "src": "/build/...png"}   # an image filling the rest of the page
    {"type": "precepts", "title": str, "items": [{"text": str, "subs": [str, ...]}, ...]}
    {"type": "pagebreak"}
"""

from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path


@dataclass
class Context:
    date: date
    config: object          # the config module
    build_dir: Path


@dataclass
class Section:
    title: str
    style: str = "standard"
    blocks: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


def heading(text): return {"type": "heading", "text": text}
def para(text): return {"type": "para", "text": text}
def verse(lines): return {"type": "verse", "lines": list(lines)}
def bullets(items): return {"type": "bullets", "items": list(items)}
def writing(lines): return {"type": "writing", "lines": lines}
def notepages(pages): return {"type": "notepages", "pages": pages}
def pagebreak(): return {"type": "pagebreak"}
def rows(pairs): return {"type": "rows", "rows": [list(p) for p in pairs]}


def table(header, body, align=None):
    return {"type": "table", "header": list(header), "rows": [list(r) for r in body],
            "align": align or ["left"] * len(header)}
