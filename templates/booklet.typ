// A6 booklet. Data comes from the JSON written by print.py:
//   typst compile --root <project> --input data=/build/content.json templates/booklet.typ
#let data = json(sys.inputs.at("data"))
#let base = data.page

#let mm-of(x) = x * 1mm

#let page-setup(style) = {
  let p = base + data.styles.at(style, default: (:))
  (
    width: mm-of(p.width),
    height: mm-of(p.height),
    margin: (
      top: mm-of(p.margin_top),
      bottom: mm-of(p.margin_bottom),
      left: mm-of(p.at("margin_left", default: p.margin_side)),
      right: mm-of(p.at("margin_right", default: p.margin_side)),
    ),
    font: p.font,
    size: p.font_size * 1pt,
    leading: p.leading * 1em,
  )
}

#let render-block(b) = {
  if b.type == "heading" {
    block(above: 1em, below: 0.6em, text(weight: "bold", size: 1.1em, b.text))
  } else if b.type == "para" {
    par(b.text)
  } else if b.type == "verse" {
    let lead = b.at("leading", default: none)
    block(inset: (left: 1em), above: 0.8em, below: 0.8em, {
      set par(leading: lead * 1em, spacing: lead * 1em) if lead != none
      b.lines.map(l => par(first-line-indent: 0pt, justify: false, l)).join()
    })
  } else if b.type == "scansion" {
    // Each line: a grid with stress marks above syllables; feet split by rules.
    for l in b.lines {
      let cells = ()
      for it in l {
        if "t" in it {
          cells.push(align(center, text(size: 1em, fill: luma(60), it.m)))
        } else { cells.push([]) }
      }
      for it in l {
        if "t" in it { cells.push(it.t) }
        else if it.sep == "|" {
          cells.push(box(height: 0.8em, inset: (x: 0.12em),
            line(angle: 90deg, length: 0.8em, stroke: 0.4pt + luma(130))))
        } else { cells.push(h(0.3em)) }
      }
      block(above: 0.9em, below: 0.9em,
        grid(columns: l.len(), row-gutter: 0.25em, align: bottom, ..cells))
    }
  } else if b.type == "bullets" {
    list(spacing: 0.6em, ..b.items.map(i => par(justify: false, i)))
  } else if b.type == "writing" {
    for _ in range(b.lines) {
      block(above: 0pt, below: 0pt, height: 6mm, width: 100%,
        align(bottom, line(length: 100%, stroke: 0.3pt + luma(160))))
    }
  } else if b.type == "rows" {
    block(above: 0.6em, below: 0.6em, grid(
      columns: (auto, 1fr), column-gutter: 1em, row-gutter: 0.7em,
      ..b.rows.flatten().map(c => par(justify: false, c))))
  } else if b.type == "table" {
    block(above: 0.8em, below: 0.8em, table(
      columns: b.header.len(),
      align: b.align.map(a => if a == "right" { right } else if a == "center" { center } else { left }),
      stroke: (x, y) => if y == 0 { (bottom: 0.4pt + luma(120)) } else { none },
      inset: (x: 0.35em, y: 0.3em),
      ..b.header.map(c => text(size: 0.85em, fill: luma(80), c)),
      ..b.rows.flatten(),
    ))
  } else if b.type == "notepages" {
    let ruled = block(width: 100%, height: 1fr, above: 0.8em,
      fill: tiling(size: (10mm, 6mm),
        place(bottom, line(length: 10mm, stroke: 0.3pt + luma(170)))))
    ruled
    for _ in range(b.pages - 1) { pagebreak(); ruled }
  } else if b.type == "scan" {
    // A scanned page image, scaled to fill the rest of the page.
    block(width: 100%, height: 1fr, above: 0.4em,
      align(center, image(b.src, width: 100%, height: 100%, fit: "contain")))
  } else if b.type == "precepts" {
    // Fixed reminder page: centred title, numbered precepts, dashed sub-points.
    block(below: 1em, width: 100%, align(center,
      text(size: 1.35em, style: "italic", b.title)))
    set par(justify: false, leading: 0.4em)
    set text(hyphenate: false)
    for (i, it) in b.items.enumerate() {
      block(above: 0.8em, below: 0.3em, sticky: true, grid(
        columns: (2.2em, 1fr),
        align(right, text(weight: "bold", numbering("I.", i + 1) + h(0.5em))),
        text(weight: "bold", it.text)))
      block(above: 0pt, below: 0pt, inset: (left: 2.2em),
        list(marker: [–], spacing: 0.4em, tight: true, ..it.subs))
    }
  } else if b.type == "pagebreak" {
    pagebreak(weak: true)
  }
}

// Total page count, read by print.py via `typst query`.
#context [#metadata(counter(page).final().first()) <pagecount>]

#set document(title: "Red Box " + data.date_long)
#set par(justify: true)
#set text(lang: "en", hyphenate: true)

#for section in data.sections {
  let s = page-setup(section.style)
  set page(
    width: s.width, height: s.height, margin: s.margin,
    header: context {
      set text(size: 7pt, fill: luma(90))
      grid(columns: (auto, 1fr, auto), column-gutter: 1em,
        data.date_short,
        align(center, smallcaps(section.title)),
        counter(page).display())
      v(-0.6em)
      line(length: 100%, stroke: 0.3pt + luma(140))
    },
    header-ascent: 25%,
  )
  set text(font: s.font, size: s.size)
  set par(leading: s.leading, spacing: s.leading * 1.6)
  for b in section.blocks { render-block(b) }
  pagebreak(weak: true)
}
