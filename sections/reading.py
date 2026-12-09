"""Reading: the day's ~40 book pages (config.READING["words"]) from a PDF.

Extraction (PyMuPDF) rebuilds clean paragraphs from the PDF layout:
- multi-column pages are read column by column (columns split evenly by width)
- running headers/footers are dropped by a top/bottom margin
- fake-bold headings (the same text drawn several times, slightly offset)
  are de-duplicated
- new paragraphs are detected by first-line indent; end-of-line hyphenation
  is rejoined
The parsed book is cached in build/cache/.

The daily chunk always ends at a paragraph boundary (so never mid-sentence),
choosing the boundary nearest the word target, and never ends on a heading.

Progress lives in config.READING["state"]: a record of which paragraphs each
date received. Rebuilding a date gives the same text; a new date continues
from the latest earlier date. finalize() records the date after a successful
build.
"""

import json
from datetime import date

import pymupdf

from . import Section, heading, para

HEADING_SIZE = 13      # lines mostly at or above this size are headings
DROP_CAP_SIZE = 40     # single letters at or above this size are drop caps
INDENT = 4             # pt beyond the column's left edge that marks a new paragraph
LINE_TOL = 2.5         # pt: characters whose baselines differ less share a line


def _page_lines(page, columns, skip_top, skip_bottom):
    """Lines on a page in reading order: dicts with col, x, heading, text, dropcap."""
    width, height = page.rect.width, page.rect.height
    chars, drops, seen = [], [], set()
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            for sp in l["spans"]:
                size = sp["size"]
                for ch in sp["chars"]:
                    x, y = ch["origin"]
                    x0, y0, x1, y1 = ch["bbox"]
                    if y0 < skip_top or y1 > height - skip_bottom:
                        continue
                    col = min(int(x // (width / columns)), columns - 1)
                    if size >= DROP_CAP_SIZE:
                        if ch["c"].strip():
                            drops.append({"col": col, "c": ch["c"], "y0": y0, "y1": y1})
                        continue
                    if size >= HEADING_SIZE:
                        # Fake bold: same glyph redrawn within ~1pt. Keep one.
                        rx, ry = round(x), round(y)
                        if any((ch["c"], rx + dx, ry + dy) in seen
                               for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                            continue
                        seen.add((ch["c"], rx, ry))
                    chars.append({"col": col, "x": x, "y": y, "size": size, "c": ch["c"]})

    # Cluster characters into lines per column by baseline.
    chars.sort(key=lambda c: (c["col"], c["y"], c["x"]))
    groups = []
    for c in chars:
        g = groups[-1] if groups else None
        if g and g[0]["col"] == c["col"] and abs(c["y"] - g[0]["y"]) < LINE_TOL:
            g.append(c)
        else:
            groups.append([c])

    out = []
    for g in groups:
        g.sort(key=lambda c: c["x"])
        text = " ".join("".join(c["c"] for c in g).split())
        if not text:
            continue
        ink = [c for c in g if c["c"].strip()]
        big = sum(c["size"] >= HEADING_SIZE for c in ink)
        out.append({"col": g[0]["col"], "x": ink[0]["x"], "y": g[0]["y"],
                    "heading": big > len(ink) / 2, "text": text, "dropcap": False})

    # Attach each drop cap to the first line beside it; lines beside it are
    # pushed right by the cap, which is not a paragraph indent.
    for d in drops:
        beside = [l for l in out if l["col"] == d["col"] and d["y0"] - 2 <= l["y"] <= d["y1"] + 2
                  and not l["heading"]]
        if beside:
            beside[0]["text"] = d["c"] + beside[0]["text"]
            beside[0]["dropcap"] = "first"
            for l in beside[1:]:
                l["dropcap"] = True
    return out


STRUCTURE = ("BOOK ", "CHAPTER ", "PART ", "INTRODUCTION", "CONCLUSION", "APPENDIX")


def _join(a, b):
    """Join two lines, undoing end-of-line hyphenation: "divi-"+"sion" and
    "MAR-"+"KET" close up; "East-"+"India" keeps its hyphen."""
    if a.endswith("-"):
        if b[:1].islower() or (a[-2:-1].isupper() and b[:1].isupper()):
            return a[:-1] + b
        return a + b
    return f"{a} {b}"


def extract(pdf_path, start_page=1, columns=1, skip_top=0, skip_bottom=0):
    """Parse a PDF into [{"type": "heading"|"para", "text": str}, ...]."""
    doc = pymupdf.open(pdf_path)
    items = []
    current = None      # item being built
    for pn in range(start_page - 1, doc.page_count):
        page = doc[pn]
        lines = _page_lines(page, columns, skip_top, skip_bottom)
        # Left edge of each column on this page = its smallest x.
        left = {}
        for l in lines:
            if not l["heading"] and not l["dropcap"]:
                left[l["col"]] = min(left.get(l["col"], l["x"]), l["x"])
        for l in lines:
            kind = "heading" if l["heading"] else "para"
            indented = (l["dropcap"] == "first"
                        or (not l["dropcap"] and l["x"] - left.get(l["col"], l["x"]) > INDENT))
            new = (
                current is None
                or kind != current["type"]
                or (kind == "para" and indented)
                or (kind == "heading" and l["text"].startswith(STRUCTURE))
            )
            if new:
                current = {"type": kind, "text": l["text"]}
                items.append(current)
            else:
                current["text"] = _join(current["text"], l["text"])
    return items


def load_book(cfg, cache_dir):
    pdf = cfg["file"]
    cache = cache_dir / f"{pdf.stem}.json"
    if cache.exists() and cache.stat().st_mtime >= pdf.stat().st_mtime:
        return json.loads(cache.read_text())
    items = extract(pdf, **cfg.get("pdf", {}))
    for it in items:
        it["words"] = len(it["text"].split())
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(items, ensure_ascii=False))
    return items


# --- Chunking & state --------------------------------------------------------

def choose_chunk(items, start, target):
    """[start, end) ending at the paragraph boundary nearest `target` words."""
    words, end = 0, start
    while end < len(items):
        w = items[end]["words"]
        if words + w / 2 > target and end > start:
            break
        words += w
        end += 1
    while end - 1 > start and items[end - 1]["type"] == "heading":
        end -= 1          # don't finish on a dangling heading
    return end


def _state(cfg):
    path = cfg["state"]
    return json.loads(path.read_text()) if path.exists() else {"history": {}}


def _range_for(cfg, items, day):
    hist = _state(cfg)["history"]
    if day.isoformat() in hist:
        return tuple(hist[day.isoformat()])
    earlier = [v for k, v in hist.items() if date.fromisoformat(k) < day]
    start = max((e for _, e in earlier), default=0)
    return start, choose_chunk(items, start, cfg["words"])


def _context(items, start):
    """Most recent headings before `start`, to say where the reading resumes."""
    heads = []
    for it in reversed(items[:start]):
        if it["type"] == "heading":
            heads.insert(0, it["text"])
            if len(heads) == 3:
                break
        elif heads:
            break
    return " · ".join(heads)


# --- Section -----------------------------------------------------------------

def build(ctx):
    cfg = ctx.config.READING
    items = load_book(cfg, ctx.config.BUILD_DIR / "cache")
    start, end = _range_for(cfg, items, ctx.date)
    if start >= len(items):
        return Section(title="Reading", blocks=[para(f"{cfg['title']} is finished.")])

    chunk = items[start:end]
    words = sum(it["words"] for it in chunk)
    done = sum(it["words"] for it in items[:end]) / sum(it["words"] for it in items)
    intro = f"{cfg['author']}, {cfg['title']}. {words:,} words; {done:.0%} through after today."
    blocks = [para(intro)]
    if chunk[0]["type"] != "heading" and (ctx_heads := _context(items, start)):
        blocks.append(para(f"Continuing {ctx_heads}."))
    for it in chunk:
        blocks.append(heading(it["text"]) if it["type"] == "heading" else para(it["text"]))

    ctx.reading_range = (start, end)
    return Section(title=f"Reading · {cfg['title']}", style="reading", blocks=blocks)


def finalize(ctx):
    cfg = ctx.config.READING
    if not hasattr(ctx, "reading_range"):
        return
    state = _state(cfg)
    state["history"][ctx.date.isoformat()] = list(ctx.reading_range)
    cfg["state"].parent.mkdir(parents=True, exist_ok=True)
    cfg["state"].write_text(json.dumps(state, indent=1))
