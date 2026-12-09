"""Calendar: the day's events from Calendar.app.

(Named agenda.py to avoid shadowing Python's stdlib `calendar` module.)
"""

from sources.mac_calendar import events_on

from . import Section, para, rows


def _when(e):
    if e.all_day:
        return "All day"
    return f"{e.start:%H:%M}–{e.end:%H:%M}"


def _what(e):
    return f"{e.title} — {e.location}" if e.location else e.title


def build(ctx):
    cfg = ctx.config.CALENDAR
    events = events_on(ctx.date, include=cfg["include"], exclude=cfg["exclude"])
    blocks = [rows([(_when(e), _what(e)) for e in events])] if events else [para("No events.")]
    return Section(title="Calendar", blocks=blocks)
