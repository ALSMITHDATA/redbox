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

What to read comes from the reading list (config.READING["list"]), a CSV in
reading order with columns author, work, source_type (pdf | physical) and
optional file (PDF name; matched from the title if blank) and pages (total
pages of a physical book). Per-PDF layout settings live in pdf_settings.toml.

- pdf: ~config.READING["words"] words, ending at the paragraph boundary
  nearest the target (never mid-sentence, never on a heading). A short
  remainder at the end of a book is folded into the last day.
- physical: a header naming the book and the day's page range
  (config.READING["physical_pages"]), then blank ruled pages for notes.

Progress is app-owned, in config.READING["progress"]: for each date, which
book and range it got. Rebuilding a date gives the same reading; a new date
continues from the latest earlier one, moving to the next unfinished book on
the list when a book ends. finalize() records the date after a successful build.
"""

import hashlib
import csv
import json
import re
import sys
import tomllib
from collections import Counter
from datetime import date

import pymupdf

from . import Section, heading, notepages, para

EXTRACT_VERSION = 6    # bump to invalidate cached extractions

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
    chars, drops, seen = [], [], {}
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
                    # Fake bold: the same glyph redrawn a fraction of a point
                    # away. Keep one. Headings keep the old ~1-2pt slack; at body size the
                    # tolerance is tight (real double letters are ~3pt apart).
                    if ch["c"].strip():
                        tol = 2.0 if size > body * HEADING else 0.6
                        rx, ry = round(x), round(y)
                        if any(abs(px - x) <= tol and abs(py - y) <= tol
                               for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                               for px, py in seen.get((ch["c"], rx + dx, ry + dy), ())):
                            continue
                        seen.setdefault((ch["c"], rx, ry), []).append((x, y))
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


def load_book(pdf, opts, cache_dir):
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


# --- Reading list -------------------------------------------------------------

def _words(text):
    return set(re.findall(r"[a-z]+", text.lower())) - {"the", "of", "and", "a", "an", "on", "in", "to"}


def _find_pdf(cfg, book):
    folder = cfg["list"].parent
    if book["file"]:
        path = folder / book["file"]
        if not path.exists():
            raise FileNotFoundError(f"Reading list names {book['file']!r}, not found in {folder}")
        return path
    want = _words(book["work"])
    for path in sorted(folder.glob("*.pdf")):
        if want and want <= _words(path.stem):
            return path
    raise FileNotFoundError(
        f"No PDF in {folder} matches {book['work']!r}; add it, or name it in the 'file' column")


def read_list(cfg):
    """Books in reading order: dicts with key, author, work, source, file, pages."""
    with open(cfg["list"], newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    books = []
    for r in rows:
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        if not r.get("work"):
            continue
        pages = r.get("pages", "")
        books.append({
            "key": f"{r.get('author', '')} — {r['work']}",
            "author": r.get("author", ""),
            "work": r["work"],
            # Blank source_type is treated as physical.
            "source": "pdf" if r.get("source_type", "").lower() == "pdf" else "physical",
            "file": r.get("file", ""),
            "pages": int(pages) if pages.isdigit() else None,
        })
    return books


def _pdf_settings(cfg, pdf):
    path = cfg["pdf_settings"]
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f).get(pdf.name, {})


def _pdf_items(ctx, book):
    cfg = ctx.config.READING
    pdf = _find_pdf(cfg, book)
    return load_book(pdf, _pdf_settings(cfg, pdf), ctx.config.BUILD_DIR / "cache")


# --- Progress & chunking --------------------------------------------------------

def choose_chunk(items, start, target):
    """[start, end) ending at the paragraph boundary nearest `target` words.
    If what would be left of the book is under a quarter of a day, take it all."""
    words, end = 0, start
    while end < len(items):
        w = items[end]["words"]
        if words + w / 2 > target and end > start:
            break
        words += w
        end += 1
    while end - 1 > start and items[end - 1]["type"] == "heading":
        end -= 1          # don't finish on a dangling heading
    if sum(it["words"] for it in items[end:]) < target / 4:
        end = len(items)
    return end


def _progress(cfg):
    path = cfg["progress"]
    return json.loads(path.read_text()) if path.exists() else {"history": {}}


def plan(ctx, books):
    """The day's reading: dict with book, start, end, done (or None if the list is finished)."""
    cfg = ctx.config.READING
    hist = _progress(cfg)["history"]
    day = ctx.date.isoformat()
    by_key = {b["key"]: b for b in books}

    if day in hist and hist[day]["book"] in by_key:
        e = hist[day]
        return {**e, "book": by_key[e["book"]]}

    earlier = sorted((d, e) for d, e in hist.items() if d < day)
    finished = {e["book"] for _, e in earlier if e.get("done")}
    book, start = None, 0
    if earlier:
        last = earlier[-1][1]
        if not last.get("done") and last["book"] in by_key:
            book, start = by_key[last["book"]], last["end"]
    if book is None:
        book = next((b for b in books if b["key"] not in finished), None)
        if book is None:
            return None

    if book["source"] == "pdf":
        items = _pdf_items(ctx, book)
        end = choose_chunk(items, start, cfg["words"])
        done = end >= len(items)
    else:
        end = start + cfg["physical_pages"]
        if book["pages"] and book["pages"] - end < cfg["physical_pages"] / 4:
            end = book["pages"]
        done = bool(book["pages"]) and end >= book["pages"]
    return {"book": book, "start": start, "end": end, "done": done}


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


def _warn_next_pdf(cfg, books, book):
    """Console warning if the next PDF on the list isn't in the folder yet."""
    keys = [b["key"] for b in books]
    for b in books[keys.index(book["key"]) + 1:]:
        if b["source"] == "pdf":
            try:
                _find_pdf(cfg, b)
            except FileNotFoundError as e:
                print(f"reading: heads up, next PDF on the list: {e}", file=sys.stderr)
            return


def _next_title(books, book):
    keys = [b["key"] for b in books]
    i = keys.index(book["key"])
    return f"{books[i + 1]['author']}, {books[i + 1]['work']}" if i + 1 < len(books) else None


# --- Section -----------------------------------------------------------------

def build(ctx):
    cfg = ctx.config.READING
    books = read_list(cfg)
    p = plan(ctx, books)
    if p is None:
        return Section(title="Reading", blocks=[para("The reading list is finished.")])
    ctx.reading_plan = p
    book = p["book"]
    _warn_next_pdf(cfg, books, book)
    name = f"{book['author']}, {book['work']}"
    after = []
    if p["done"]:
        nxt = _next_title(books, book)
        after = [para(f"Finished. Next on the list: {nxt}." if nxt else "Finished: the last book on the list.")]

    if book["source"] == "physical":
        total = f" of {book['pages']}" if book["pages"] else ""
        blocks = [heading(name),
                  para(f"Physical copy: pages {p['start'] + 1}–{p['end']}{total}."),
                  *after,
                  notepages(cfg["notes_pages"])]
        if not book["pages"]:
            blocks.insert(2, para("(Add this book's page count to the reading list so its end is known.)"))
        return Section(title="Reading", blocks=blocks)

    items = _pdf_items(ctx, book)
    chunk = items[p["start"]:p["end"]]
    words = sum(it["words"] for it in chunk)
    through = sum(it["words"] for it in items[:p["end"]]) / sum(it["words"] for it in items)
    blocks = [para(f"{name}. {words:,} words; {through:.0%} through after today.")]
    if chunk and chunk[0]["type"] != "heading" and (heads := _context(items, p["start"])):
        blocks.append(para(f"Continuing {heads}."))
    for it in chunk:
        blocks.append(heading(it["text"]) if it["type"] == "heading" else para(it["text"]))
    blocks += after
    return Section(title="Reading", style="reading", blocks=blocks)


def finalize(ctx):
    p = getattr(ctx, "reading_plan", None)
    if p is None:
        return
    cfg = ctx.config.READING
    state = _progress(cfg)
    state["history"][ctx.date.isoformat()] = {
        "book": p["book"]["key"], "start": p["start"], "end": p["end"], "done": p["done"]}
    cfg["progress"].parent.mkdir(parents=True, exist_ok=True)
    cfg["progress"].write_text(json.dumps(state, indent=1, ensure_ascii=False))
