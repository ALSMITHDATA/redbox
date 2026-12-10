"""Workout: the day's session from curriculum/Workout/programme.md, rotating
daily (see sections/rotation.py; on away days the gym lift is dropped).

"{pressups}" is replaced by the press-up count, which rises by "step" every
7 days, the first rise on day "first_rise". Purely date-driven: no saved state.
"""

from . import rotation


def build(ctx):
    cfg = ctx.config.WORKOUT
    p = cfg["pressups"]

    def fill(item, day):
        rises = 0 if day < p["first_rise"] else (day - p["first_rise"]) // 7 + 1
        return item.replace("{pressups}", str(p["start"] + rises * p["step"]))

    return rotation.build(ctx, cfg, "Workout", fill)
