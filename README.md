# Red Box

A personal daily briefing booklet, generated in the evening and printed for the next day.
The emphasis is self-education more than decision-making.

## Physical format

- **Page:** A6 portrait (105 × 148 mm), about 100 pages a day.
- **Print:** A4 portrait, both sides, on a laser printer. Four A6 pages per side, so 8 per sheet and about 13 sheets a day.
- **Finishing:** two cuts on the guillotine, then the four piles are stacked. No folding and no two-page spreads.
- **Binding:** a bulldog clip at the **top** edge. The top margin is deeper on both sides of each page and holds the running header.
- **Imposition:** cut and stack. After the cut, pile *p* (p = 0..3) holds a consecutive run of pages, and piles are stacked in order 0, 1, 2, 3. With N sheets, leaf *s* of pile *p* carries pages `2(pN + s) + 1` (front) and `2(pN + s) + 2` (back). The total is padded with blank pages to a multiple of 8. The back side's columns are mirrored for long-edge duplex.
- Front-to-back registration on a home duplex printer can be 1–2 mm out, so nothing prints to the page edge.

## Typography

- **Engine:** [Typst](https://typst.app) (scriptable, fast, with good defaults for small pages).
- **Body text:** about 9 pt, giving roughly 250–300 words per page.
- **Long reading section:** smaller type (about 8 pt) with a wide margin on one side for notes.
- Writing space for exercises (drills, Progymnasmata, the maths problem) sits on the A6 page itself: a paragraph or two of handwriting.

## Contents

**Getting situated:** weather, calendar, call sheet, workout, notes to self, menu, maintenance and chores (from the housekeeping checklist).

**Short readings:** a one-page news summary, one page of the previous day's industry news, an English poem, a few lines to memorise, a piece of classical music chosen to show a musical concept, one essay or Substack post, one page extracted from a research paper.

**Intellectual work:** Latin drills, a maths problem (currently from Euclid), three Progymnasmata exercises, and the long reading: about 40 printed-book pages a day (about 14k words) from the reading list.

**Bedtime:** a short summary of the day's contents, and a bedtime story to read aloud.

### Physical vs digital sources

The long reading and the bedtime story can each come from a digital or a physical source. The reading list will say which.

- **Digital:** the text is typeset into the booklet.
- **Physical:** 3–5 blank note-taking pages, headed with the title, author and page range to read.

## Curriculum

The long reading follows `curriculum/Reading/reading_list.csv`, in order:

| column | |
|---|---|
| `author`, `work` | identify the book |
| `source_type` | `pdf` (typeset into the booklet, ~10k words a day) or `physical` (page range + 4 ruled note pages); blank = physical |
| `file` | optional PDF file name; if blank, matched from the work title |
| `pages` | total pages of a physical book, so its end is known |

PDF layout settings (start/end page, columns, header margins) go in `curriculum/Reading/pdf_settings.toml`.
Progress is kept by the app in `data/reading/progress.json` (one entry per date); the CSV is never written to.

Most non-live content (readings, drills, exercises) will come from markdown and CSV files in `curriculum/` that set out the year's learning goals.

## Usage

```
brew install typst
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
source .venv/bin/activate
python print.py                     # build tomorrow's brief into build/<date>/
python print.py --date 2026-12-25 --open
python print.py --only weather      # one section only
python print.py --print             # send the A4 PDF to the default printer
```

The first run needs calendar access: run it from Terminal.app and accept the macOS prompt.
(Processes started inside VS Code's extension host can't show that prompt.)

Outputs in `build/<date>/`: `booklet.pdf` (A6, for screen), `print-a4.pdf` (imposed, for a duplex printer),
and `fronts.pdf` / `backs.pdf` for manual duplex.

### Nightly print (manual duplex)

1. Print `fronts.pdf`. Sheets come out face down.
2. Turn the whole stack over sideways (like turning a book page; not end over end), keeping its order.
3. Load it back in the tray as tested: printed side up, page tops feeding in first.
4. Print `backs.pdf` (already in reverse order, so no Odd/Even or Reverse settings).
5. Guillotine across and down the middle at the tick marks; stack the piles top-left, top-right,
   bottom-left, bottom-right; clip at the top.

## Architecture

```
config.py      settings only
print.py       orchestrator
sections/      one file per booklet section, each owning its data source (created as needed)
templates/     Typst: booklet.typ (A6), impose.typ (A4)
curriculum/    markdown/csv learning plans
```

1. **Sections:** one module per section that fetches its own data and returns it in a standard structured form.
2. **Typesetting:** Typst templates render the A6 booklet PDF.
3. **Imposition:** `templates/impose.typ` lays the A6 pages onto A4 sheets in cut-and-stack order, producing the print PDF.
