"""Extract source texts for the Progymnasmata composition prompt; not a section.

libanius(pdf) -> {"forms": [{"name", "intro": [para]}],
                  "examples": [{"form", "n", "title", "paras": [para]}]}
    Gibson's translation (SBL 2008): English on odd pages facing the Greek.
    Body text is 10.5pt; footnotes (9pt), running heads and superscript
    markers are dropped. Form introductions are Gibson's, before each form's
    first example; refutation/confirmation and encomium/invective share one.

polti(pdf) -> [{"n", "name", "paras": [para]}]   the 36 situations
    Lucille Ray's 1921 translation, an OCR scan: running heads, page numbers
    and the translator's asterisked glosses are dropped, OCR slips mended.

Both are cached in build/cache, keyed on the PDF's size and mtime, since
extraction takes a few seconds. The Libanius text is copyright: it lives only
in the git-ignored PDF and cache, never in the repo.
"""

import json
import re
import statistics

import pymupdf

VERSION = 1

FORMS = ["Fable", "Narration", "Anecdote", "Maxim", "Refutation", "Confirmation",
         "Common Topics", "Encomium", "Invective", "Comparison", "Speech in Character",
         "Description", "Thesis", "Introduction of a Law"]
EXAMPLE = re.compile(r"^(%s) (\d+):\s*(.*)$" % "|".join(FORMS))
GREEK = re.compile(r"[Ͱ-Ͽἀ-῿]")


def _cached(pdf, cache_dir, name, fn):
    st = pdf.stat()
    path = cache_dir / f"{name}.{VERSION}.{st.st_size}.{int(st.st_mtime)}.json"
    if path.exists():
        return json.loads(path.read_text())
    data = fn(pdf)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False))
    return data


def _join(lines):
    """Join wrapped lines into one paragraph, mending end-of-line hyphenation."""
    out = ""
    for l in lines:
        l = re.sub(r"\s+", " ", l).strip()
        if not l:
            continue
        if out.endswith("-") and l[:1].islower():
            out = out[:-1] + l
        else:
            out = (out + " " + l) if out else l
    return out


# --- Libanius ----------------------------------------------------------------

def _lib_lines(doc):
    """Body lines of the English pages: (text, x0, x1, size)."""
    lines = []
    for page in doc:
        text = page.get_text()
        letters = [c for c in text if c.isalpha()]
        if not letters or sum(bool(GREEK.match(c)) for c in letters) > 0.2 * len(letters):
            continue                                    # Greek facing page
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                spans = [s for s in l["spans"] if s["size"] >= 10]   # drop markers
                if not spans or l["bbox"][1] < 135:                  # running head
                    continue
                if max(s["size"] for s in l["spans"]) < 10:          # footnote
                    continue
                t = "".join(s["text"] for s in spans).strip()
                if t and not re.fullmatch(r"[-–\s\d]*", t):
                    lines.append((t, l["bbox"][0], l["bbox"][2], max(s["size"] for s in spans)))
    return lines


def _extract_libanius(pdf):
    lines = _lib_lines(pymupdf.open(pdf))
    left = statistics.mode(round(x0) for _, x0, _, s in lines if s < 11)

    forms, examples = [], []
    cur, paras, buf, title_open = None, None, [], False

    def end_para():
        nonlocal buf
        if buf and paras is not None:
            paras.append(_join(buf))
        buf = []

    started = False
    last = {}                                            # form -> last example number
    for t, x0, x1, size in lines:
        if size >= 13:                                   # form heading
            end_para()
            if t.startswith("The Exercise"):
                started = True
                cur = {"name": re.sub(r"^The Exercises? in ", "", t), "intro": []}
                forms.append(cur)
                paras, title_open = cur["intro"], False
            else:
                started, paras = False, None             # index etc.
            continue
        if not started:
            continue
        m = EXAMPLE.match(t)
        if m and int(m[2]) == last.get(m[1], 0) + 1:     # next example in sequence
            end_para()
            last[m[1]] = int(m[2])
            ex = {"form": m[1], "n": int(m[2]), "title": re.sub(r"\d+$", "", m[3]).strip(),
                  "intro": len(forms) - 1, "paras": []}
            examples.append(ex)
            paras = ex["paras"]
            title_open = (not re.search(r"[.?!”]$", ex["title"])
                          and (len(ex["title"]) > 35 or ex["title"].startswith(("What", "In support"))))
            continue
        if re.fullmatch(r"The Exercise in [A-Z][a-z]+", t):   # sub-heading of a shared intro
            end_para()
            paras, title_open = None, False
            continue
        if title_open and not t.startswith("(") and len(t) < 75:    # long title runs on
            ex = examples[-1]
            ex["title"] = _join([ex["title"], re.sub(r"\d+$", "", t)])
            title_open = not re.search(r"[.?!”]$", ex["title"])
            continue
        title_open = False
        if x0 > left + 5 and buf:                        # indented: new paragraph
            end_para()
        buf.append(t)
    end_para()
    return {"forms": forms, "examples": examples}


def libanius(pdf, cache_dir):
    return _cached(pdf, cache_dir, "libanius", _extract_libanius)


# --- Polti -------------------------------------------------------------------

ORDINALS = ["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH",
            "NINTH", "TENTH", "ELEVENTH", "TWELFTH", "THIRTEENTH", "FOURTEENTH",
            "FIFTEENTH", "SIXTEENTH", "SEVENTEENTH", "EIGHTEENTH", "NINETEENTH",
            "TWENTIETH", "TWENTY-FIRST", "TWENTY-SECOND", "TWENTY-THIRD",
            "TWENTY-FOURTH", "TWENTY-FIFTH", "TWENTY-SIXTH", "TWENTY-SEVENTH",
            "TWENTY-EIGHTH", "TWENTY-NINTH", "THIRTIETH", "THIRTY-FIRST",
            "THIRTY-SECOND", "THIRTY-THIRD", "THIRTY-FOURTH", "THIRTY-FIFTH",
            "THIRTY-SIXTH"]
OCR_FIXES = {"(Edipus": "Œdipus", "CEdipus": "Œdipus", "OEdipus": "Œdipus", "CEneus": "Œneus",
             "lolas": "Iolas", "means_": "means", "Moliere": "Molière", " ;": ";", " :": ":",
             " ?": "?", " !": "!", " ,": ",", "*": ""}


NAMES = ["Supplication", "Deliverance", "Crime Pursued by Vengeance",
         "Vengeance Taken for Kindred upon Kindred", "Pursuit", "Disaster",
         "Falling Prey to Cruelty or Misfortune", "Revolt", "Daring Enterprise", "Abduction",
         "The Enigma", "Obtaining", "Enmity of Kinsmen", "Rivalry of Kinsmen",
         "Murderous Adultery", "Madness", "Fatal Imprudence", "Involuntary Crimes of Love",
         "Slaying of a Kinsman Unrecognized", "Self-Sacrifice for an Ideal",
         "Self-Sacrifice for Kindred", "All Sacrificed for a Passion",
         "Necessity of Sacrificing Loved Ones", "Rivalry of Superior and Inferior", "Adultery",
         "Crimes of Love", "Discovery of the Dishonor of a Loved One", "Obstacles to Love",
         "An Enemy Loved", "Ambition", "Conflict with a God", "Mistaken Jealousy",
         "Erroneous Judgment", "Remorse", "Recovery of a Lost One", "Loss of Loved Ones"]


def _polti_lines(doc):
    """(text, indented, page, opens) for each line; running heads and page numbers
    removed. `opens` marks the first line of a page that had no running head."""
    out = []
    for pno, page in enumerate(doc):
        rows, head = [], False
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                t = re.sub(r"\s+", " ", "".join(s["text"] for s in l["spans"])).strip()
                if (re.fullmatch(r"\d+ THIRTY-SIX DRAMATIC SITUATIONS", t)
                        or re.fullmatch(r"([A-Z-]+ SITUATION|CONCLUSION) \d+", t)):
                    head = True
                    continue
                if not t or re.fullmatch(r"[\divxl.,'\s]*", t):
                    continue
                rows.append((t, l["bbox"][0]))
        if rows:
            left = statistics.median(x0 for _, x0 in rows)
            out += [(t, x0 > left + 6, pno, i == 0 and not head) for i, (t, x0) in enumerate(rows)]
    return out


def _norm(t):
    return re.sub(r"[^A-Z]", "", t.upper())


def _polti_anchors(lines):
    """Line index where each situation starts. Prefer the heading ("FIRST
    SITUATION"); else the situation's title; else an opening page's first line
    starting "(", between the neighbouring anchors (OCR lost some headings)."""
    heads = {f"{o} SITUATION": i + 1 for i, o in enumerate(ORDINALS)}
    titles = {_norm(n): i + 1 for i, n in enumerate(NAMES)}
    by_head, by_title, opens = {}, {}, []
    for k, (t, _, _, op) in enumerate(lines):
        if t in heads:
            by_head.setdefault(heads[t], k)
        elif op and _norm(t) in titles and t == t.upper():
            by_title.setdefault(titles[_norm(t)], k)
        elif op and t.startswith("("):
            opens.append(k)
    anchors = {n: by_head.get(n, by_title.get(n)) for n in range(1, 37)}
    for n in range(1, 37):
        if anchors[n] is None:
            lo = anchors.get(n - 1) or 0
            hi = next((anchors[m] for m in range(n + 1, 37) if anchors[m] is not None), len(lines))
            anchors[n] = next((k for k in opens if lo < k < hi), None)
    missing = [n for n, k in anchors.items() if k is None]
    if missing:
        raise ValueError(f"Polti: could not find situations {missing}")
    return anchors


def _extract_polti(pdf):
    lines = _polti_lines(pymupdf.open(pdf))
    anchors = _polti_anchors(lines)
    end = next((k for k, (t, *_) in enumerate(lines) if k > anchors[36] and t.upper() == "CONCLUSION"),
               len(lines))
    bounds = [anchors[n] for n in range(1, 37)] + [end]
    situations = []
    for n in range(1, 37):
        paras, buf, note, page = [], [], False, None

        def end_para():
            if buf and not note:
                text = _join(buf)
                for a, b in OCR_FIXES.items():
                    text = text.replace(a, b)
                paras.append(text)
            buf.clear()

        for t, indented, pno, _ in lines[bounds[n - 1]:bounds[n]]:
            if pno != page:                              # glosses end with their page
                if note:
                    buf.clear()
                    note = False
                page = pno
            if not paras and not buf and t == t.upper() and not t.startswith("("):
                continue                                 # heading / title lines
            if t.startswith("*"):                        # translator's gloss: drop
                end_para()
                note = True
                continue
            if ((indented or re.match(r"^[A-F] ?\(\d\)|^\(\d\) ?—|^[A-F] ?—", t))
                    and not (buf and buf[-1].endswith("-"))):
                end_para()
            buf.append(t)
        end_para()
        merged = []                                      # rejoin text split mid-sentence
        for para in paras:
            if merged and re.search(r"[\w,-]$", merged[-1]):
                merged[-1] = _join([merged[-1], para])
            else:
                merged.append(para)
        situations.append({"n": n, "name": NAMES[n - 1], "paras": merged})
    return situations


def polti(pdf, cache_dir):
    return _cached(pdf, cache_dir, "polti", _extract_polti)
