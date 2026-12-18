"""Calendar: the day's events from the local macOS calendar store
(everything Calendar.app syncs).

Named agenda.py to avoid shadowing Python's stdlib `calendar` module.

Calendar access belongs to the app running Python, not the script: run from
Terminal.app (VS Code's extension host can't show the permission prompt).
Manage under System Settings › Privacy & Security › Calendars.
"""

import threading
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import EventKit
from Foundation import NSDate

from . import Section, para, rows


# --- Data: EventKit ----------------------------------------------------------

@dataclass
class Event:
    title: str
    start: datetime
    end: datetime
    all_day: bool
    calendar: str
    location: str = ""
    notes: str = ""


def _store():
    store = EventKit.EKEventStore.alloc().init()
    status = EventKit.EKEventStore.authorizationStatusForEntityType_(EventKit.EKEntityTypeEvent)
    if status == EventKit.EKAuthorizationStatusFullAccess:
        return store

    done, result = threading.Event(), {}

    def callback(granted, error):
        result["granted"] = granted
        done.set()

    store.requestFullAccessToEventsWithCompletion_(callback)
    done.wait(120)
    if not result.get("granted"):
        raise PermissionError(
            "No calendar access. Run from Terminal.app, or allow it in "
            "System Settings › Privacy & Security › Calendars."
        )
    return store


def _dt(nsdate):
    return datetime.fromtimestamp(nsdate.timeIntervalSince1970())


def _ns(dt):
    return NSDate.dateWithTimeIntervalSince1970_(dt.timestamp())


def events_on(day: date, include=None, exclude=()):
    """Events overlapping `day`, sorted all-day first then by start time.

    include: calendar names to keep (None = all); exclude: calendar names to drop.
    """
    store = _store()
    start = datetime.combine(day, time.min)
    end = start + timedelta(days=1)
    predicate = store.predicateForEventsWithStartDate_endDate_calendars_(_ns(start), _ns(end), None)

    events = []
    for ev in store.eventsMatchingPredicate_(predicate) or []:   # None when no events
        cal = ev.calendar().title()
        if (include is not None and cal not in include) or cal in exclude:
            continue
        events.append(Event(
            title=ev.title() or "(untitled)",
            start=_dt(ev.startDate()),
            end=_dt(ev.endDate()),
            all_day=bool(ev.isAllDay()),
            calendar=cal,
            location=ev.location() or "",
            notes=ev.notes() or "",
        ))
    events.sort(key=lambda e: (not e.all_day, e.start))
    return events


# --- Section -----------------------------------------------------------------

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
