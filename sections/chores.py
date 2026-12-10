"""Basic chores: the day's list from curriculum/Chores/chores.md, rotating
daily (see sections/rotation.py; no chores at all on away days)."""

from . import rotation


def build(ctx):
    return rotation.build(ctx, ctx.config.CHORES, "Basic chores")
