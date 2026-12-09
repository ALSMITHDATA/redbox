"""Reading: the day's ~40 book pages (config.READING["words"]) from a PDF.

Extraction (PyMuPDF) rebuilds clean paragraphs from the PDF layout. All size
thresholds are relative to the book's body text size (its most common size):
- multi-column pages are read column by column (columns split evenly by width)
- running headers are dropped by a top/bottom margin (pt, per book)
- footnotes (small text below the last line of body text) are dropped, along
  with superscript note numbers and */† markers
- headings are lines mostly larger than body text; fake-bold headings (the
  same glyphs drawn several times, slightly offset) are de-duplicated;
  small-caps fonts are upper-cased
- drop caps are re-attached to their paragraph
- new paragraphs are detected by first-line indent; end-of-line hyphenation
  is rejoined
The parsed book is cached in build/cache/.

The daily chunk always ends at a paragraph boundary (so never mid-sentence),
choosing the boundary nearest the word target, and never ends on a heading.

Progress lives in config.READING["state_dir"]/<pdf name>.json: a record of
which paragraphs each date received. Rebuilding a date gives the same text; a new date continues
from the latest earlier date. finalize() records the date after a successful
build.
"""

import hashlib
import json
import re
from collections import Counter
from datetime import date

import pymupdf

from . import Section, heading, para

EXTRACT_VERSION = 5    # bump to invalidate cached extractions

# Thresholds as multiples of the body text size.
HEADING = 1.01         # lines mostly above this are headings
FOOTNOTE = 0.85        # lines mostly at/below this, under the body text, are footnotes
SUPERSCRIPT = 0.65     # characters below this are note markers: dropped
DROP_CAP = 3.0         # single letters above this are drop caps

INDENT = 4             # pt beyond the column's left edge that marks a new paragraph
LINE_TOL = 4           # pt: characters whose baselines differ less share a line (raised note spaces included)

STRUCTURE = ("BOOK ", "CHAPTER ", "PART ", "SECTION ", "INTRODUCTION", "CONCLUSION",
             "APPENDIX", "PREFACE")


def _body_size(doc, pages):
    sizes = Counter()
    for pn in pages:
        for b in doc[pn].get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    sizes[round(s["size"], 1)] += len(s["text"].strip())
    return sizes.most_common(1)[0][0]


def _page_lines(page, body, columns, skip_top, skip_bottom):
    """Lines on a page in reading order: dicts with col, x, y, kind, text, dropcap."""
    width, height = page.rect.width, page.rect.height
    chars, drops, seen = [], [], set()
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            for sp in l["spans"]:
                size = sp["size"]
                small_caps = "SC" in sp["font"]
                for ch in sp["chars"]:
                    x, y = ch["origin"]
                    x0, y0, x1, y1 = ch["bbox"]
                    if y0 < skip_top or y1 > height - skip_bottom:
                        continue
                    if size < body * SUPERSCRIPT and ch["c"].strip():
                        continue        # note marker (its spaces are kept)
                    col = min(int(x // (width / columns)), columns - 1)
                    if size >= body * DROP_CAP:
                        if ch["c"].strip():
                            drops.append({"col": col, "c": ch["c"], "y0": y0, "y1": y1})
                        continue
                    if size > body * HEADING:
                        # Fake bold: same glyph redrawn within ~1pt. Keep one.
                        rx, ry = round(x), round(y)
                        if any((ch["c"], rx + dx, ry + dy) in seen
                               for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                            continue
                        seen.add((ch["c"], rx, ry))
                    c = ch["c"].upper() if small_caps else ch["c"]
                    chars.append({"col": col, "x": x, "y": y, "size": size, "c": c})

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
        ink = [c for c in g if c["c"].strip()]
        if not ink:
            continue
        size = Counter(round(c["size"], 1) for c in ink).most_common(1)[0][0]
        kind = "heading" if size > body * HEADING else "small" if size <= body * FOOTNOTE else "body"
        out.append({"col": g[0]["col"], "x": ink[0]["x"], "y": g[0]["y"],
                    "kind": kind, "text": text, "dropcap": False})

    # Footnotes: small lines below the last body line of their column.
    last = {}
    for l in out:
        if l["kind"] == "body":
            last[l["col"]] = max(last.get(l["col"], 0), l["y"])
    out = [l for l in out if not (l["kind"] == "small" and l["y"] > last.get(l["col"], 0))]
    for l in out:
        if l["kind"] == "small":
            l["kind"] = "body"     # small text within the body (quotes, tables)

    # Attach each drop cap to the first line beside it; lines beside it are
    # pushed right by the cap, which is not a paragraph indent.
    for d in drops:
        beside = [l for l in out if l["col"] == d["col"] and d["y0"] - 2 <= l["y"] <= d["y1"] + 2
                  and l["kind"] == "body"]
        if beside:
            beside[0]["text"] = d["c"] + beside[0]["text"]
            beside[0]["dropcap"] = "first"
            for l in beside[1:]:
                l["dropcap"] = True
    return out


def _join(a, b):
    """Join two lines, undoing end-of-line hyphenation: "divi-"+"sion" and
    "MAR-"+"KET" close up; "East-"+"India" keeps its hyphen."""
    if a.endswith("-"):
        if b[:1].islower() or (a[-2:-1].isupper() and b[:1].isupper()):
            return a[:-1] + b
        return a + b
    return f"{a} {b}"


LIGATURES = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ﬅ": "st", "ﬆ": "st"})


def _clean(text):
    text = text.translate(LIGATURES)
    text = re.sub(r"[\x00-\x1f]", " ", text)                  # glyphs with no text (braces)
    text = re.sub(r"(?<=\S)[*†‡§]+", "", text)            # footnote markers
    text = re.sub(r"(?:\s*\.){4,}", " … ", text)           # dot leaders in tables
    return " ".join(text.split())


def extract(pdf_path, start_page=1, end_page=None, skip_pages=(), columns=1,
            skip_top=0, skip_bottom=0):
    """Parse a PDF into [{"type": "heading"|"para", "text": str}, ...].
    Page numbers are 1-based PDF pages, inclusive."""
    doc = pymupdf.open(pdf_path)
    last_page = end_page or doc.page_count
    pages = [pn - 1 for pn in range(start_page, last_page + 1) if pn not in skip_pages]
    body = _body_size(doc, pages)

    items = []
    current = None      # item being built
    for pn in pages:
        lines = _page_lines(doc[pn], body, columns, skip_top, skip_bottom)
        # Left edge of each column on this page = its smallest x.
        left = {}
        for l in lines:
            if l["kind"] == "body" and not l["dropcap"]:
                left[l["col"]] = min(left.get(l["col"], l["x"]), l["x"])
        for l in lines:
            kind = "heading" if l["kind"] == "heading" else "para"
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
    for it in items:
        it["text"] = _clean(it["text"])
    return [it for it in items if re.search(r"\w", it["text"])]


def load_book(cfg, cache_dir):
    pdf = cfg["file"]
    opts = cfg.get("pdf", {})
    key = hashlib.sha1(json.dumps([EXTRACT_VERSION, opts], sort_keys=True).encode()).hexdigest()[:8]
    cache = cache_dir / f"{pdf.stem}.{key}.json"
    if cache.exists() and cache.stat().st_mtime >= pdf.stat().st_mtime:
        return json.loads(cache.read_text())
    items = extract(pdf, **opts)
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


def _state_path(cfg):
    return cfg["state_dir"] / f"{cfg['file'].stem}.json"


def _state(cfg):
    path = _state_path(cfg)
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
    return Section(title="Reading", style="reading", blocks=blocks)


def finalize(ctx):
    cfg = ctx.config.READING
    if not hasattr(ctx, "reading_range"):
        return
    state = _state(cfg)
    state["history"][ctx.date.isoformat()] = list(ctx.reading_range)
    path = _state_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=1))
