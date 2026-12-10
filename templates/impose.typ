// Cut-and-stack imposition: A6 booklet pages onto A4 sheets, 2x2, duplex long-edge.
//   typst compile --root <project> --input src=/build/booklet.pdf --input pages=N
//                 --input sheet=<json> templates/impose.typ
//
// With N sheets, leaf s of pile p carries pages 2(pN+s)+1 (front) and +2 (back).
// Piles p = 0..3 are read left-to-right, top-to-bottom on the front; the back
// mirrors columns so each leaf's two sides line up after a long-edge flip.
#let src = sys.inputs.at("src")
#let total = int(sys.inputs.at("pages"))
#let sheet = json(bytes(sys.inputs.at("sheet")))
#let cols = sheet.cols
#let rows = sheet.rows
#let per-side = cols * rows
#let n-sheets = calc.ceil(total / (2 * per-side))
#let cell-w = sheet.width * 1mm / cols
#let cell-h = sheet.height * 1mm / rows

#set page(width: sheet.width * 1mm, height: sheet.height * 1mm, margin: 0pt)

#let cell(pg) = box(width: cell-w, height: cell-h,
  if pg <= total { image(src, page: pg, width: cell-w, height: cell-h) })

#let crop-marks = {
  // Short ticks at the cut lines, at the sheet edges.
  let tick = 4mm
  let st = 0.3pt + luma(120)
  for i in range(1, cols) {
    place(top + left, dx: cell-w * i, line(start: (0pt, 0pt), end: (0pt, tick), stroke: st))
    place(bottom + left, dx: cell-w * i, line(start: (0pt, 0pt), end: (0pt, -tick), stroke: st))
  }
  for j in range(1, rows) {
    place(top + left, dy: cell-h * j, line(start: (0pt, 0pt), end: (tick, 0pt), stroke: st))
    place(top + right, dy: cell-h * j, line(start: (0pt, 0pt), end: (-tick, 0pt), stroke: st))
  }
  // Faint dotted guide along each full cut line (falls in the page margins).
  let dots = (paint: luma(110), thickness: 0.4pt, dash: "dotted")
  for i in range(1, cols) {
    place(top + left, dx: cell-w * i, line(start: (0pt, 0pt), end: (0pt, sheet.height * 1mm), stroke: dots))
  }
  for j in range(1, rows) {
    place(top + left, dy: cell-h * j, line(start: (0pt, 0pt), end: (sheet.width * 1mm, 0pt), stroke: dots))
  }
}

#for s in range(n-sheets) {
  for side in (0, 1) {
    crop-marks
    grid(columns: cols,
      ..range(per-side).map(pos => {
        let r = calc.quo(pos, cols)
        let c = calc.rem(pos, cols)
        // On the back, column c holds the leaf that was in column (cols-1-c) on the front.
        let fc = if side == 0 { c } else { cols - 1 - c }
        let p = r * cols + fc
        cell(2 * (p * n-sheets + s) + 1 + side)
      }))
    if not (s == n-sheets - 1 and side == 1) { pagebreak() }
  }
}
