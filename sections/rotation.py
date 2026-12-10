"""Shared helper for daily-rotation sections (workout, chores); not a section.

A rotation file's "- " lines are one day each, cycling in file order from
cfg["start"] (day 1) to cfg["end"]. Items on a line are comma-separated. On
dates inside a cfg["away"] range the last item is dropped, or with
cfg["away_skip"] == "all" the whole section is omitted.
"""

from datetime import date

from . import Section, bullets, para


def _lines(path):
    return [l[2:].strip() for l in path.read_text().splitlines() if l.startswith("- ")]


def build(ctx, cfg, title, fill=lambda item, day: item):
    """Section for ctx.date, [] before start. `fill(item, day)` edits each item."""
    start, end = date.fromisoformat(cfg["start"]), date.fromisoformat(cfg["end"])
    if ctx.date < start:
        return []
    if ctx.date > end:
        return Section(title=title, blocks=[para(
            f"Rotation ended {end:%-d %b}. Set new dates in config.")])

    away = any(date.fromisoformat(a) <= ctx.date <= date.fromisoformat(b) for a, b in cfg["away"])
    if away and cfg.get("away_skip") == "all":
        return []

    day = (ctx.date - start).days + 1
    lines = _lines(cfg["file"])
    items = [fill(s.strip(), day) for s in lines[(day - 1) % len(lines)].split(",")]
    intro = f"Day {day} of {(end - start).days + 1}."
    if away:
        intro += f" Away: {items.pop()} skipped."
    return Section(title=title, blocks=[para(intro), bullets(items)])
