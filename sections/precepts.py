"""Precepts: a fixed page of moral reminders, read from curriculum/Precepts/precepts.md.

"# " gives the page title; "- " lines are precepts; indented "- " lines are
subordinate to the precept above. Same page every day; no state.
"""

from . import Section


def build(ctx):
    path = ctx.config.PRECEPTS["file"]
    if not path.exists():
        return []
    title, items = "Precepts", []
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("- "):
            text = line[2:].strip()
            if raw[:1].isspace() and items:
                items[-1]["subs"].append(text)
            else:
                items.append({"text": text, "subs": []})
    return Section(title=title, style="precepts",
                   blocks=[{"type": "precepts", "title": title, "items": items}])
