"""Red Box configuration: settings only, no logic.

Secrets (API keys) belong in a git-ignored .env file, read here via os.environ.
"""

from pathlib import Path

# --- Paths -------------------------------------------------------------------
ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"              # personal working files (notes, ...)
CURRICULUM_DIR = ROOT / "curriculum"   # markdown/csv learning plans (source of most content)
TEMPLATES_DIR = ROOT / "templates"
BUILD_DIR = ROOT / "build"             # generated output, git-ignored

# --- Date --------------------------------------------------------------------
# Brief is printed in the evening for the following day.
DAYS_AHEAD = 1

# --- Sections ----------------------------------------------------------------
# Ordered as they appear in the booklet. `module` is a file in sections/.
# Consecutive sections with the same `group` share pages under that heading;
# sections without a group start on a fresh page.
SECTIONS = [
    {"module": "weather", "enabled": True, "group": "Today"},
    {"module": "agenda", "enabled": True, "group": "Today"},
    {"module": "workout", "enabled": True, "group": "Today"},
    {"module": "chores", "enabled": True, "group": "Today"},
    {"module": "notes", "enabled": True, "group": "Today"},
    {"module": "precepts", "enabled": True},
    {"module": "latin", "enabled": True},
    {"module": "progymnasmata", "enabled": True},
    {"module": "reading", "enabled": True},
]

WEATHER = {
    "place": "Maidstone",
    "lat": 51.2704,
    "lon": 0.5227,
    "model": "ukmo_seamless",          # Met Office UK model via Open-Meteo
    "hours": [7, 10, 13, 16, 19, 22],  # hourly rows shown
}

# Notes last one day: after each build they move to archive_dir/<date>.md.
NOTES = {
    "file": DATA_DIR / "notes.md",
    "archive_dir": DATA_DIR / "notes_archive",
}

# The day's long reading, from the reading list. PDFs: ~40 book pages at
# ~250 words a page. Physical books: a page range plus blank pages for notes.
READING = {
    "list": CURRICULUM_DIR / "Reading" / "reading_list.csv",
    "pdf_settings": CURRICULUM_DIR / "Reading" / "pdf_settings.toml",
    "words": 10_000,
    "physical_pages": 40,
    "notes_pages": 4,
    "progress": DATA_DIR / "reading" / "progress.json",
}

# Latin drills: one new prompt a night, in order, plus reviews of earlier
# prompts at fixed expanding intervals (days after first seen), then retired.
# Each prompt gets one page with ruled lines for the answer.
LATIN = {
    "file": CURRICULUM_DIR / "Latin" / "prompts.md",
    "intervals": [1, 3, 7, 16, 35, 80],
    "progress": DATA_DIR / "latin" / "progress.json",
}

# Progymnasmata: daily composition and memory exercises. Each takes the next
# unused entry from its file; a night without a build rolls over.
PROGYMNASMATA = {
    "lines": CURRICULUM_DIR / "Progymnasmata" / "lines.md",
    "polti": CURRICULUM_DIR / "Progymnasmata" / "Raw source material"
             / "poltithirtysixdramaticsituations.pdf",
    "libanius": CURRICULUM_DIR / "Progymnasmata" / "Raw source material" / "Libanius.pdf",
    "saintsbury": CURRICULUM_DIR / "Progymnasmata" / "Raw source material"
                  / "Saintsbury - History of English Prose Rhythm.pdf",
    "saintsbury_pages": 2,          # book pages a night (~240 nights for the 482)
    "progress": DATA_DIR / "progymnasmata" / "progress.json",
}

# Daily rotations (workout, chores): lines rotate daily from start to end
# (inclusive). On dates in an AWAY range (inclusive) the last item is dropped,
# or the whole section with "away_skip": "all".
AWAY = [("2026-12-23", "2027-01-03")]

# Press-ups start at `start` and rise by `step` every 7 days, first on day
# `first_rise`.
WORKOUT = {
    "file": CURRICULUM_DIR / "Workout" / "programme.md",
    "start": "2026-12-11",
    "end": "2027-02-28",
    "pressups": {"start": 25, "step": 25, "first_rise": 4},
    "away": AWAY,
}

CHORES = {
    "file": CURRICULUM_DIR / "Chores" / "chores.md",
    "start": "2026-12-11",
    "end": "2027-02-28",
    "away": AWAY,
    "away_skip": "all",             # no chores while away
}

# Calendar names as shown in Calendar.app.
CALENDAR = {
    "include": None,                                   # None = all calendars
    "exclude": ["Birthdays", "Siri Suggestions", "Scheduled Reminders"],
}

# --- Page geometry & typography (all lengths in mm, sizes in pt) ----------------
PAGE = {
    "width": 105,             # A6
    "height": 148,
    "margin_top": 16,         # clip + running header
    "margin_bottom": 11,      # generous: survives duplex misregistration + cutting
    "margin_side": 9,
    "font": "Libertinus Serif",  # bundled with Typst
    "font_size": 9,
    "leading": 0.5,           # space between lines, in em
}

PRECEPTS = {"file": CURRICULUM_DIR / "Precepts" / "precepts.md"}

# Page styles a section can request; each overrides PAGE values.
STYLES = {
    "standard": {},
    "reading": {"font_size": 8, "margin_right": 28},   # wide right margin for notes
    "facsimile": {"margin_side": 8, "margin_bottom": 9},   # scanned book pages
    "precepts": {"font_size": 7.5, "margin_side": 8, "margin_bottom": 9},   # one dense page
}

# --- Printing ----------------------------------------------------------------
SHEET = {
    "width": 210,             # A4
    "height": 297,
    "cols": 2,
    "rows": 2,
}
PRINTER = None                # CUPS printer name; None = system default
PRINT_OPTIONS = ["-o", "sides=two-sided-long-edge"]
