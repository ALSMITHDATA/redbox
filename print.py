"""Build tomorrow's Red Box: collect sections, typeset A6 booklet, impose onto A4.

    python print.py                     # build for tomorrow
    python print.py --date 2026-12-25   # build for a given date
    python print.py --only weather      # build a single section
    python print.py --skip weather      # leave a section out of this build
    python print.py --days 17           # build 17 consecutive days from --date
    python print.py --open              # open the PDFs when done
    python print.py --print             # send the A4 PDF to the printer
"""

import argparse
import importlib
import json
import subprocess
import sys
import traceback
from datetime import date, timedelta

import pymupdf

import config
from sections import Context, Section, heading, para

BOOKLET = "booklet.pdf"
PRINT = "print-a4.pdf"


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", type=date.fromisoformat,
                    default=date.today() + timedelta(days=config.DAYS_AHEAD))
    ap.add_argument("--only", help="build only this section module")
    ap.add_argument("--skip", action="append", default=[],
                    help="leave this section module out (repeatable)")
    ap.add_argument("--days", type=int, default=1,
                    help="build this many consecutive days, starting at --date")
    ap.add_argument("--open", action="store_true", help="open PDFs when done")
    ap.add_argument("--print", action="store_true", help="send to printer")
    return ap.parse_args()


def build_sections(ctx, only=None, skip=()):
    """Run each enabled section module. A failing module yields a placeholder page.

    Returns (sections, modules that built successfully)."""
    out, built = [], []
    for entry in config.SECTIONS:
        name = entry["module"]
        if only and name != only:
            continue
        if name in skip:
            continue
        if not only and not entry.get("enabled", True):
            continue
        try:
            module = importlib.import_module(f"sections.{name}")
            result = module.build(ctx)
            result = result if isinstance(result, list) else [result]
            built.append(module)
        except Exception:
            traceback.print_exc()
            result = [Section(title=name, blocks=[
                para(f"{name}: this section failed to build; see the console log."),
            ])]
        out.extend((entry.get("group"), s) for s in result)
    return group_sections(out), built


def finalize(ctx, modules):
    """After a successful render, let modules update their state (optional
    `finalize(ctx)` hook, e.g. notes are archived and cleared)."""
    for module in modules:
        if hasattr(module, "finalize"):
            try:
                module.finalize(ctx)
            except Exception:
                traceback.print_exc()


def group_sections(tagged):
    """Merge consecutive sections sharing a config `group` into one run of pages:
    the group name heads the pages, each section's title becomes a subheading."""
    out = []
    prev = None
    for group, s in tagged:
        if group is None:
            out.append(s)
        else:
            if group != prev:
                out.append(Section(title=group, style=s.style))
            out[-1].blocks += [heading(s.title), *s.blocks]
        prev = group
    return out


def typst(*args):
    cmd = ["typst", *args]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def rel(path):
    """Path as Typst sees it: absolute from the project root."""
    return "/" + str(path.relative_to(config.ROOT))


def render(ctx, sections):
    data = {
        "date_long": ctx.date.strftime("%A %-d %B %Y"),
        "date_short": ctx.date.strftime("%a %-d %b"),
        "page": config.PAGE,
        "styles": config.STYLES,
        "sections": [s.to_dict() for s in sections],
    }
    content = ctx.build_dir / "content.json"
    content.write_text(json.dumps(data, ensure_ascii=False, indent=1))

    root = str(config.ROOT)
    template = str(config.TEMPLATES_DIR / "booklet.typ")
    booklet = ctx.build_dir / BOOKLET
    inputs = ["--root", root, "--input", f"data={rel(content)}"]
    typst("compile", *inputs, template, str(booklet))

    pages = json.loads(typst("query", *inputs, template, "<pagecount>",
                             "--field", "value", "--one"))

    a4 = ctx.build_dir / PRINT
    typst("compile", "--root", root,
          "--input", f"src={rel(booklet)}",
          "--input", f"pages={pages}",
          "--input", f"sheet={json.dumps(config.SHEET)}",
          str(config.TEMPLATES_DIR / "impose.typ"), str(a4))
    split_for_manual_duplex(a4)
    return booklet, a4, pages


def split_for_manual_duplex(a4):
    """fronts.pdf = odd A4 pages; backs.pdf = even pages in reverse order, so
    the flipped stack of fronts feeds back in last-sheet-first."""
    for name, reverse, first in (("fronts.pdf", False, 0), ("backs.pdf", True, 1)):
        doc = pymupdf.open(a4)
        sel = list(range(first, doc.page_count, 2))
        doc.select(sel[::-1] if reverse else sel)
        doc.save(a4.with_name(name))


def main():
    args = parse_args()
    for i in range(args.days):
        build_day(args, args.date + timedelta(days=i))


def build_day(args, day):
    build_dir = config.BUILD_DIR / day.isoformat()
    build_dir.mkdir(parents=True, exist_ok=True)
    ctx = Context(date=day, config=config, build_dir=build_dir)

    sections, built = build_sections(ctx, args.only, args.skip)
    if not sections:
        sys.exit("Nothing to print: no enabled sections produced content"
                 + (f" (--only {args.only!r})" if args.only else "") + ".")

    try:
        booklet, a4, pages = render(ctx, sections)
    except subprocess.CalledProcessError as e:
        sys.exit(f"Typst failed:\n{e.stderr}")
    finalize(ctx, built)

    per_sheet = 2 * config.SHEET["cols"] * config.SHEET["rows"]
    sheets = -(-pages // per_sheet)
    print(f"{ctx.date:%a %d %b %Y}: {len(sections)} sections, "
          f"{pages} pages, {sheets} A4 sheets")
    print(f"  {booklet}\n  {a4}\n  manual duplex: fronts.pdf, then flip and backs.pdf")

    if args.open:
        subprocess.run(["open", booklet, a4])
    if args.print:
        cmd = ["lp", *(["-d", config.PRINTER] if config.PRINTER else []),
               *config.PRINT_OPTIONS, str(a4)]
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
