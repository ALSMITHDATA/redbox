"""Progymnasmata: daily composition and memory exercises, from
curriculum/Progymnasmata/ (config.PROGYMNASMATA).

1. Lines to memorise (lines.md): two lines a night, in file order. Page one
   has the lines, widely spaced for pencilling in your own scansion; the next
   page has them scanned, with a short note. See lines.md for the markup.

2. Composition, alternating night by night:
   - one of Polti's 36 dramatic situations (in order), to apply to your
     current writing project;
   - one of Libanius's ~144 model exercises, with Gibson's introduction to its
     form, to emulate. Examples are taken round-robin across the 14 forms
     (Fable 1, Narration 1, ... then Fable 2, Narration 2, ...), skipping forms
     that have run out. Once Polti is finished, every night is Libanius.
   The source text is set in the reading style; the prompt gets a ruled page.
   Texts come from the PDFs via sections/rhetoric_sources.py.

3. Songwriting, alternating: A, fit a snippet of verse to chords (tonight's
   lines suggested); B, write new words to the previous A's segment and record.

4. Saintsbury, A History of English Prose Rhythm (1912): the book worked through
   two pages a night (three where a chapter has an odd page over; a portion never
   crosses a chapter), shown as the scanned pages themselves so his scansion
   marks survive. Each night's pages are rendered to cleaned-up greyscale images in
   build/<date>/saintsbury-<page>.png.

State (config.PROGYMNASMATA["progress"]):
  history: date -> {"lines": heading | None,
                    "compose": {"kind": "polti", "n": int}
                             | {"kind": "libanius", "form": str, "n": int} | None,
                    "song": "A" | "B",
                    "saintsbury": [first, last] book pages | None}
Each build takes the next unused items; a night with no build takes nothing,
so a skipped day rolls over. Rebuilding a date shows the same pages.
"""

import json
import re

import pymupdf

from . import Section, heading, notepages, pagebreak, para, rhetoric_sources

STRESS = {"/": "/", "\\": "\\"}


def _entries(path):
    """lines.md -> [{"title", "lines", "scansion", "notes"}], in file order."""
    entries = []
    for chunk in re.split(r"^## ", path.read_text(), flags=re.M)[1:]:
        title, *body = chunk.splitlines()
        e = {"title": title.strip(), "lines": [], "scansion": [], "notes": []}
        for l in body:
            if l.startswith("> "):
                e["lines"].append(l[2:].strip())
            elif l.startswith(": "):
                e["scansion"].append(_scan(l[2:].strip()))
            elif l.strip():
                e["notes"].append(l.strip())
        entries.append(e)
    return entries


def _scan(line):
    """Scansion markup -> items: {"t": syllable, "m": mark} | {"sep": " "|"|"}."""
    items, buf, mark = [], "", ""

    def flush():
        nonlocal buf, mark
        if buf:
            items.append({"t": buf, "m": STRESS.get(mark, "˘")})
        buf, mark = "", ""

    for ch in line:
        if ch == " ":
            flush()
            if items and items[-1].get("sep") != " ":
                items.append({"sep": " "})
        elif ch == "|":
            flush()
            items.append({"sep": "|"})
        elif ch == "·":
            flush()
        elif ch in STRESS:              # a mark always starts a new syllable
            flush()
            mark = ch
        else:
            buf += " " if ch == "_" else ch
    flush()
    return items


def _progress(cfg):
    path = cfg["progress"]
    return json.loads(path.read_text()) if path.exists() else {"history": {}}


def _lines_blocks(entry, n, total):
    if entry is None:
        return [heading("Lines to memorise"),
                para("No lines tonight: every entry in lines.md has been used. Add more.")]
    return [
        heading("Lines to memorise"),
        para(f"{entry['title']}. ({n} of {total}.)"),
        {"type": "verse", "lines": entry["lines"], "leading": 2.6},
        para("Learn them, then mark the stresses and feet above each line. Scansion overleaf."),
        pagebreak(),
        heading("Scansion"),
        {"type": "scansion", "lines": entry["scansion"]},
        *[para(t) for t in entry["notes"]],
    ]


POLTI_CREDIT = "Georges Polti, The Thirty-Six Dramatic Situations, trans. Lucille Ray (1921)."
LIBANIUS_CREDIT = "From Craig A. Gibson, Libanius's Progymnasmata (SBL, 2008)."


def _next_compose(history, polti, libanius):
    done = [h["compose"] for h in history.values() if h.get("compose")]
    used_p = {c["n"] for c in done if c["kind"] == "polti"}
    used_l = {(c["form"], c["n"]) for c in done if c["kind"] == "libanius"}
    want_polti = sum(c["kind"] == "polti" for c in done) <= sum(c["kind"] == "libanius" for c in done)
    nxt_p = next((s["n"] for s in polti if s["n"] not in used_p), None) if polti else None
    nxt_l = None
    if libanius:
        have = {(e["form"], e["n"]) for e in libanius["examples"]}
        rounds = max(e["n"] for e in libanius["examples"])
        order = [(f, r) for r in range(1, rounds + 1) for f in rhetoric_sources.FORMS
                 if (f, r) in have]
        nxt_l = next((k for k in order if k not in used_l), None)
    if nxt_p and (want_polti or not nxt_l):
        return {"kind": "polti", "n": nxt_p}
    if nxt_l:
        return {"kind": "libanius", "form": nxt_l[0], "n": nxt_l[1]}
    return None


def _compose_sections(plan, polti, libanius):
    if plan is None:
        return [Section(title="Progymnasmata", blocks=[heading("Composition"), para(
            "No composition tonight: Polti and Libanius are both finished, or their "
            "PDFs are missing from curriculum/Progymnasmata.")])]
    if plan["kind"] == "polti":
        s = next(x for x in polti if x["n"] == plan["n"])
        elements = s["paras"][0] if s["paras"][0].startswith("(") else ""
        source = [heading(f"Dramatic situation {s['n']} of 36: {s['name']}"),
                  para(POLTI_CREDIT), *[para(t) for t in s["paras"]]]
        prompt = (f"Apply Situation {s['n']}, {s['name']}, to your current writing project. "
                  f"Cast its elements from your own characters and draft the scene, or sketch "
                  f"where it could drive the plot. {elements}")
    else:
        ex = next(e for e in libanius["examples"]
                  if e["form"] == plan["form"] and e["n"] == plan["n"])
        form = libanius["forms"][ex["intro"]]
        source = [heading(f"The Exercise in {form['name']}"), para(LIBANIUS_CREDIT),
                  *[para(t) for t in form["intro"]],
                  heading(f"{ex['form']} {ex['n']}: {ex['title']}"),
                  *[para(t) for t in ex["paras"]]]
        prompt = (f"Write your own {ex['form'].lower()}, taking Libanius's {ex['form']} "
                  f"{ex['n']} ({ex['title']}) as your model: its structure, its moves, its length.")
    return [Section(title="Progymnasmata", style="reading", blocks=source),
            Section(title="Progymnasmata", blocks=[heading("Compose"), para(prompt), notepages(1)])]


def _sources(cfg, ctx):
    cache = ctx.config.BUILD_DIR / "cache"
    polti = rhetoric_sources.polti(cfg["polti"], cache) if cfg["polti"].exists() else None
    lib = rhetoric_sources.libanius(cfg["libanius"], cache) if cfg["libanius"].exists() else None
    return polti, lib


SONG = {
    "A": ("Take a short snippet of verse{lines} and recite it over a few simple chords. "
          "Keep at it until the prosody, a vocal melody and a strumming or fingerpicking "
          "pattern fit together. Note the chords, pattern and melody below."),
    "B": ("Write new words to yesterday's segment, keeping its melody, chords and "
          "pattern, then record it."),
}


def _song_sections(kind, entry):
    snippet = " / ".join(entry["lines"]).rstrip(",;:.!") if entry else ""
    lines = f" (tonight's lines would do: “{snippet}”)" if entry else ""
    return [Section(title="Progymnasmata", blocks=[
        heading("Song: " + ("fit words to music" if kind == "A" else "new words, and record")),
        para(SONG[kind].format(lines=lines)), notepages(1)])]


# Saintsbury: (first book page, part); book page n is PDF page n + OFFSET.
SAINTSBURY_OFFSET = 18
SAINTSBURY_END = 482
SAINTSBURY_PARTS = [
    (1, "Chapter I. Introductory: of prose rhythm generally"),
    (10, "Chapter II. Old English prose rhythm"),
    (43, "Chapter III. The formation of prose rhythm in Middle English before c. 1350"),
    (56, "Chapter IV. From Chaucer to Malory"),
    (102, "Interchapter I"),
    (114, "Chapter V. The first maturity: Ascham to Hooker"),
    (141, "Chapter VI. The Authorised Version and the triumph of the ornate style"),
    (201, "Chapter VII. The concurrence of the plain"),
    (217, "Interchapter II"),
    (227, "Chapter VIII. Augustan prose"),
    (288, "Interchapter III"),
    (293, "Chapter IX. The revival of rhythmical elaboration"),
    (347, "Chapter X. Miscellaneous prose, 1820–1860"),
    (391, "Chapter XI. Ruskin and later nineteenth-century prose"),
    (443, "Conclusion"),
    (467, "Appendix I. Stave-prose poetry: Ossian, Blake, Whitman, etc."),
    (473, "Appendix II. Mason on prosaic numbers"),
    (478, "Appendix III. Table of axioms, inferences, and suggestions"),
]
SAINTSBURY_CROP = (12, 26, 347, 548)      # text area of the scanned pages, in points


def _saintsbury_portions(per_night):
    """[(first, last, part)] book pages: per_night pages each, the odd page over
    at a chapter's end joining its last portion."""
    out = []
    bounds = [p for p, _ in SAINTSBURY_PARTS] + [SAINTSBURY_END + 1]
    for (start, part), end in zip(SAINTSBURY_PARTS, bounds[1:]):
        pages = list(range(start, end))
        chunks = [pages[i:i + per_night] for i in range(0, len(pages), per_night)]
        if len(chunks) > 1 and len(chunks[-1]) < per_night:
            tail = chunks.pop()
            chunks[-1] += tail
        out += [(c[0], c[-1], part) for c in chunks]
    return out


def _scan_png(src, pno, path, dpi=300):
    """Render a scanned page in greyscale with the yellowed paper levelled to white
    and the ink darkened, so it prints cleanly and saves toner."""
    pix = src[pno].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY,
                              clip=pymupdf.Rect(*SAINTSBURY_CROP))
    hist = [0] * 256
    for v in pix.samples:
        hist[v] += 1
    total, acc, ink, paper = len(pix.samples), 0, None, None
    for v, c in enumerate(hist):
        acc += c
        if ink is None and acc >= 0.02 * total:
            ink = v
        if paper is None and acc >= 0.5 * total:
            paper = v - 25                               # just below the paper tone
    lut = bytes(max(0, min(255, round((v - ink) * 255 / max(1, paper - ink)))) for v in range(256))
    pymupdf.Pixmap(pymupdf.csGRAY, pix.width, pix.height, pix.samples.translate(lut), False).save(path)


def _saintsbury_sections(span, cfg, ctx):
    if span is None:
        return []
    first, last = span
    part = next(p for s, p in reversed(SAINTSBURY_PARTS) if s <= first)
    src = pymupdf.open(cfg["saintsbury"])
    blocks = [para(f"{part}, pp. {first}–{last}.")]
    for n in range(first, last + 1):
        path = ctx.build_dir / f"saintsbury-{n}.png"
        if not path.exists():
            _scan_png(src, n + SAINTSBURY_OFFSET - 1, path)
        if n > first:
            blocks.append(pagebreak())
        blocks.append({"type": "scan", "src": "/" + path.relative_to(ctx.config.ROOT).as_posix()})
    return [Section(title="Prose rhythm", style="facsimile", blocks=blocks)]


def _next_saintsbury(history, cfg):
    if not cfg["saintsbury"].exists():
        return None
    done = {tuple(h["saintsbury"]) for h in history.values() if h.get("saintsbury")}
    return next(([a, b] for a, b, _ in _saintsbury_portions(cfg["saintsbury_pages"])
                 if (a, b) not in done), None)


def build(ctx):
    cfg = ctx.config.PROGYMNASMATA
    entries = _entries(cfg["lines"])
    state = _progress(cfg)
    day = ctx.date.isoformat()

    polti, libanius = _sources(cfg, ctx)

    if day in state["history"]:
        plan = state["history"][day]
    else:
        used = {h["lines"] for h in state["history"].values()}
        songs = [h.get("song") for h in state["history"].values() if h.get("song")]
        plan = {"lines": next((e["title"] for e in entries if e["title"] not in used), None),
                "compose": _next_compose(state["history"], polti, libanius),
                "song": "B" if songs and songs[-1] == "A" else "A",
                "saintsbury": _next_saintsbury(state["history"], cfg)}
    ctx.progymnasmata_plan = plan

    entry = next((e for e in entries if e["title"] == plan["lines"]), None)
    n = entries.index(entry) + 1 if entry else 0
    return ([Section(title="Progymnasmata", blocks=_lines_blocks(entry, n, len(entries)))]
            + _compose_sections(plan.get("compose"), polti, libanius)
            + _song_sections(plan.get("song", "A"), entry)
            + _saintsbury_sections(plan.get("saintsbury"), cfg, ctx))


def finalize(ctx):
    plan = getattr(ctx, "progymnasmata_plan", None)
    cfg = ctx.config.PROGYMNASMATA
    state = _progress(cfg)
    day = ctx.date.isoformat()
    if plan is None or day in state["history"]:
        return
    state["history"][day] = plan
    cfg["progress"].parent.mkdir(parents=True, exist_ok=True)
    cfg["progress"].write_text(json.dumps(state, indent=1, ensure_ascii=False))
