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
    {"module": "notes", "enabled": True, "group": "Today"},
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

# The day's long reading. ~40 book pages at ~250 words a page.
READING = {
    "file": CURRICULUM_DIR / "Reading" / "Adam Smith - Wealth of Nations.pdf",
    "title": "The Wealth of Nations",
    "author": "Adam Smith",
    "words": 10_000,
    "state_dir": DATA_DIR / "reading",          # progress per book
    # PDF layout: first page of the text proper, columns per page, and points
    # to ignore at the top/bottom (running header, page numbers).
    "pdf": {"start_page": 8, "columns": 2, "skip_top": 25, "skip_bottom": 25},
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
    "margin_bottom": 8,
    "margin_side": 9,
    "font": "Libertinus Serif",  # bundled with Typst
    "font_size": 9,
    "leading": 0.5,           # space between lines, in em
}

# Page styles a section can request; each overrides PAGE values.
STYLES = {
    "standard": {},
    "reading": {"font_size": 8, "margin_right": 28},   # wide right margin for notes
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
