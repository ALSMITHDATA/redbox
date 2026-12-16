"""Latin: drill prompts from curriculum/Latin/prompts.md, each on its own page
with ruled lines to write the answer from memory.

Prompts are the lines starting "- ". Each night introduces the next prompt not
yet seen (file order), plus any earlier prompts due for review. Reviews follow
a fixed expanding schedule (config.LATIN["intervals"]: days after a prompt was
introduced); after the last interval a prompt retires. No self-grading.

State (config.LATIN["progress"]) tracks prompts by their text, so inserting
new prompts anywhere in the file is safe:
  items:   text -> {"intro": date, "step": reviews done}
  history: date -> {"new": text | None, "reviews": [text, ...]}
Rebuilding a date shows the same pages; a review missed because no brief was
built that night is shown at the next build.
"""

import json
from datetime import date, timedelta

from . import Section, notepages, pagebreak, para


def _prompts(path):
    return [l[2:].strip() for l in path.read_text().splitlines() if l.startswith("- ")]


def _progress(cfg):
    path = cfg["progress"]
    return json.loads(path.read_text()) if path.exists() else {"items": {}, "history": {}}


def _due(cfg, items, day):
    """Reviews due on `day`, longest-waiting first."""
    due = []
    for text, it in items.items():
        if it["step"] < len(cfg["intervals"]):
            when = date.fromisoformat(it["intro"]) + timedelta(days=cfg["intervals"][it["step"]])
            if when <= day:
                due.append((when, text))
    return [t for _, t in sorted(due)]


def _ordinal(n):
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def build(ctx):
    cfg = ctx.config.LATIN
    prompts = _prompts(cfg["file"])
    state = _progress(cfg)
    items, day = state["items"], ctx.date.isoformat()

    if day in state["history"]:
        plan = state["history"][day]
    else:
        new = next((p for p in prompts if p not in items), None)
        plan = {"new": new, "reviews": _due(cfg, items, ctx.date)}
    ctx.latin_plan = plan

    blocks = []

    def page(*b):                       # each prompt gets its own ruled page
        if blocks:
            blocks.append(pagebreak())
        blocks.extend(b)

    if plan["new"]:
        n = prompts.index(plan["new"]) + 1 if plan["new"] in prompts else "?"
        page(para(f"New: prompt {n} of {len(prompts)}."), para(plan["new"]), notepages(1))
    for text in plan["reviews"]:
        it = items[text]
        ago = (ctx.date - date.fromisoformat(it["intro"])).days
        nth = 1 + sum(text in h["reviews"] for d, h in state["history"].items() if d < day)
        page(para(f"Review, {_ordinal(nth)} time (first seen {ago} days ago)."),
             para(text), notepages(1))
    if not plan["new"]:
        blocks.insert(0, para(f"No new prompt tonight: all {len(prompts)} in "
                              f"{cfg['file'].name} have been introduced. Add more."))
    return Section(title="Latin", blocks=blocks)


def finalize(ctx):
    plan = getattr(ctx, "latin_plan", None)
    cfg = ctx.config.LATIN
    state = _progress(cfg)
    day = ctx.date.isoformat()
    if plan is None or day in state["history"]:
        return                          # rebuilds don't advance the schedule
    state["history"][day] = plan
    if plan["new"]:
        state["items"][plan["new"]] = {"intro": day, "step": 0}
    for text in plan["reviews"]:
        state["items"][text]["step"] += 1
    cfg["progress"].parent.mkdir(parents=True, exist_ok=True)
    cfg["progress"].write_text(json.dumps(state, indent=1, ensure_ascii=False))
