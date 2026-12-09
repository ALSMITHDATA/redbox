"""Notes to self: injects the contents of a markdown file (config.NOTES["file"]).

Lines starting with "- " or "* " become bullet points; other lines become
paragraphs. Blank or missing file = section omitted.
"""

from . import Section, bullets, para


def build(ctx):
    path = ctx.config.NOTES["file"]
    if not path.exists():
        return []

    blocks, items = [], []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line[:2] in ("- ", "* "):
            items.append(line[2:].strip())
            continue
        if items:
            blocks.append(bullets(items))
            items = []
        if line and not line.startswith("#"):
            blocks.append(para(line))
    if items:
        blocks.append(bullets(items))

    return [Section(title="Notes to self", blocks=blocks)] if blocks else []
