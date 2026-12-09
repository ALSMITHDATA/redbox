"""Read events from the local macOS calendar store (everything Calendar.app syncs).

First use triggers a macOS permission prompt for the app running Python
(Terminal, VS Code, ...). Manage it later under
System Settings › Privacy & Security › Calendars.
"""

import threading
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import EventKit
from Foundation import NSDate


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
            "No calendar access. Allow it in System Settings › Privacy & Security › Calendars."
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
    for ev in store.eventsMatchingPredicate_(predicate):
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
