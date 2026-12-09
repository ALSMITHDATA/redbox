"""Notes to self: injects whatever is in data/notes.md (config.NOTES).

Lines starting with "- " or "* " become bullet points; lines starting with "#"
are skipped; other lines become paragraphs. Nothing to show = section omitted.

Notes last one day. After a successful build, finalize() moves them into the
archive file for that date and empties notes.md. Rebuilding the same date
re-reads its archive, so nothing is lost; anything for a later day must be
written into notes.md again.
"""

from . import Section, bullets, para


def _archive(ctx):
    return ctx.config.NOTES["archive_dir"] / f"{ctx.date.isoformat()}.md"


def _read(path):
    return path.read_text().strip() if path.exists() else ""


def _parse(text):
    blocks, items = [], []
    for line in text.splitlines():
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
    return blocks


def build(ctx):
    text = "\n".join(t for t in (_read(_archive(ctx)), _read(ctx.config.NOTES["file"])) if t)
    blocks = _parse(text)
    return [Section(title="Notes to self", blocks=blocks)] if blocks else []


def finalize(ctx):
    """Move today's notes into the dated archive and empty notes.md."""
    src = ctx.config.NOTES["file"]
    new = _read(src)
    if not new:
        return
    dest = _archive(ctx)
    dest.parent.mkdir(parents=True, exist_ok=True)
    old = _read(dest)
    dest.write_text((old + "\n" if old else "") + new + "\n")
    src.write_text("")
