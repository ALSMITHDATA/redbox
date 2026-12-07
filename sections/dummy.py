"""Placeholder section exercising every block type and page style.

Useful as a test print; disable in config.SECTIONS once real sections exist.
"""

from . import Section, heading, para, verse, writing, pagebreak

LOREM = (
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod "
    "tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, "
    "quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo "
    "consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse "
    "cillum dolore eu fugiat nulla pariatur."
)


def build(ctx):
    return [
        Section(
            title="Specimen",
            blocks=[
                heading("Standard page"),
                *[para(LOREM) for _ in range(5)],
                pagebreak(),
                heading("Verse"),
                verse([
                    "Shall I compare thee to a summer’s day?",
                    "Thou art more lovely and more temperate:",
                    "Rough winds do shake the darling buds of May,",
                    "And summer’s lease hath all too short a date;",
                ]),
                heading("Exercise"),
                para("Write a paragraph imitating the lines above."),
                writing(12),
            ],
        ),
        Section(
            title="Reading (specimen)",
            style="reading",
            blocks=[para(LOREM) for _ in range(30)],
        ),
    ]
