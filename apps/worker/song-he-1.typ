// The report of one chart in both systems: Tử Vi as in bao-cao-1, then Bát Tự and the two side by
// side. Every heading of a chapter and every line about Bát Tự names its system. What it says comes
// in as JSON and is only ever printed, never run.
// A template that has made a file is never changed, only followed by another.
//
// Every chapter leaves a mark <moc> with its page. The worker looks for all of them, in their
// order, and for the last one on the last page, before anybody is told that the file is there.

#let data = json(bytes(sys.inputs.data))

#let ink = rgb("#172f37")
#let muted = rgb("#4a5d63")
#let accent = rgb("#075c57")
#let pale = rgb("#eef4f1")
#let hair = 0.5pt + rgb("#b2c4bc")

#set document(title: "Báo cáo song hệ " + data.code, author: "Tử Vi AI", date: none)
#set text(font: "Libertinus Serif", size: 11pt, fill: ink, lang: "vi", fallback: false, hyphenate: false)
#set par(leading: 0.72em, spacing: 1.05em)
#set list(marker: text(accent)[•], indent: 0.2em, body-indent: 0.6em, spacing: 0.7em)
#set page(
  paper: "a4",
  margin: (x: 25mm, top: 24mm, bottom: 24mm),
  footer: context if here().page() > 1 {
    set text(8.5pt, fill: muted)
    grid(
      columns: (1fr, auto),
      [Báo cáo #data.code · Chỉ để tham khảo],
      [Trang #here().page() / #counter(page).final().first()],
    )
  },
)

// A name or a word without a space would run over the margin. It may break anywhere then. A space of
// no width would do too, but it shares a glyph with the real one, and that doubles the file.
#show regex("\S{24,}"): it => it.text.clusters().map(box).join()

#show heading: set text(fill: accent, weight: "semibold")
#show heading.where(level: 1): it => block(below: 1.5em, {
  text(22pt, it.body)
  v(0.75em, weak: true)
  line(length: 18mm, stroke: 1.2pt + accent)
})
#show heading.where(level: 2): it => block(above: 2em, below: 0.9em, text(14pt, it.body))
#show heading.where(level: 3): it => block(above: 1.6em, below: 0.75em, text(12pt, fill: ink, it.body))
#show quote.where(block: true): it => block(
  inset: (left: 11pt, y: 1pt),
  stroke: (left: 1.4pt + rgb("#9fbfb7")),
  above: 0.9em,
  below: 0.5em,
  text(style: "italic", it.body),
)

#let small(body) = text(9.5pt, fill: muted, body)
#let note(body) = block(
  width: 100%, inset: (x: 11pt, y: 9pt), radius: 3pt, fill: pale, above: 1.1em, below: 1.3em, body,
)
// A dozen short lines at most, of which none should stand alone on the next page.
#let together(body) = block(breakable: false, body)
#let mark(id) = context [#metadata((id: id, page: here().page())) <moc>]
#let chapter(id, title, body, turn: true) = {
  if turn { pagebreak(weak: true) } else { v(3.2em, weak: true) }
  heading(level: 1, title)
  mark(id)
  body
}
#let pairs(rows, width: 38mm) = grid(
  columns: (width, 1fr),
  row-gutter: 0.85em,
  ..rows.map(row => (text(fill: muted, row.label), row.text)).flatten()
)
// A quotation stays with its page number, unless it is as long as a page itself.
#let quotation(item, after: none) = block(breakable: item.text.len() > 1800, width: 100%, {
  quote(block: true, item.text)
  pad(left: 12.4pt, small(item.where + after))
})

// A line of facts with the system it comes from.
#let tag(system) = box(
  inset: (x: 3pt), outset: (y: 1.8pt), radius: 1.5pt, stroke: 0.5pt + accent,
  text(8pt, fill: accent, weight: "semibold", system),
)
#let tagged(rows) = grid(
  columns: (auto, 34mm, 1fr),
  column-gutter: 7pt,
  row-gutter: 0.95em,
  ..rows.map(row => (tag(row.system), text(fill: muted, row.label), row.text)).flatten()
)

// --- Cover

// As in apps/web/app/symbols.tsx.
#let emblem = box(width: 26pt, height: 26pt, {
  let at(x, y) = ((x + 22) / 44 * 26pt, (y + 22) / 44 * 26pt)
  place(dx: 3.5pt, dy: 3.5pt, circle(radius: 9.5pt, stroke: 0.6pt + accent))
  for side in (-12, 12) {
    place(line(start: at(-12, side), end: at(12, -side), stroke: 0.6pt + accent))
  }
  place(curve(
    fill: accent,
    curve.move(at(0, -22)),
    curve.quad(at(2, -2), at(22, 0)),
    curve.quad(at(2, 2), at(0, 22)),
    curve.quad(at(-2, 2), at(-22, 0)),
    curve.quad(at(-2, -2), at(0, -22)),
  ))
})

#block(height: 100%, width: 100%, {
  v(8mm)
  grid(
    columns: (auto, auto), column-gutter: 8pt, align: horizon,
    emblem, text(15pt, fill: accent, weight: "semibold")[Tử Vi AI],
  )
  v(52mm)
  block(text(34pt, fill: accent, weight: "semibold")[Báo cáo Tử Vi và Bát Tự])
  v(3mm)
  block(text(20pt, data.name))
  v(4mm)
  line(length: 26mm, stroke: 1.2pt + accent)
  v(9mm)
  pairs(data.birth.slice(0, 4) + (
    (label: "Năm xem", text: str(data.year.year) + " · " + data.year.can_chi),
    (label: "Ngày lập báo cáo", text: data.made_on),
    (label: "Mã báo cáo", text: data.code),
  ))
  if data.name_cut {
    v(3mm)
    small[Dấu □ thay cho ký tự trong tên mà phông chữ của tệp không có.]
  }
  v(1fr)
  set par(leading: 0.62em)
  if data.simulated {
    note[*Bản thử.* Bài luận trong tệp này do mô hình giả lập viết để thử. Nội dung không có giá
      trị luận giải.]
  }
  if data.notice != none { note(data.notice) }
  small[Báo cáo này chỉ để tham khảo. Tệp có ngày giờ sinh của bạn, nên hãy cân nhắc trước khi gửi
    cho người khác.]
})

// --- Contents

#pagebreak(weak: true)
#heading(level: 1, outlined: false)[Mục lục]
#mark("muc_luc")
#{
  set outline.entry(fill: text(fill: rgb("#b2c4bc"), repeat(gap: 0.35em)[.]))
  show outline.entry: set block(spacing: 0.95em)
  outline(title: none, depth: 1)
}

// --- Chart

#let hoa(kind) = box(
  inset: (x: 2pt), outset: (y: 1.6pt), radius: 1.5pt, stroke: 0.5pt + accent,
  text(fill: accent, weight: "semibold", kind),
)
#let star(item, whole: false) = {
  item.name
  if item.brightness != none {
    text(fill: muted, weight: "regular")[ (#if whole { item.brightness } else { item.brightness.first() })]
  }
  if item.hoa != none { [ ]; hoa(item.hoa) }
}
#let lines(items, whole: false) = items.map(item => star(item, whole: whole)).join(linebreak())
#let cell-width = 46.5mm
#let cell-height = 56mm
#let seat(cell) = {
  set text(8.3pt)
  set par(leading: 0.42em, spacing: 0.45em)
  grid(
    columns: (1fr, auto),
    text(fill: muted, cell.seat), text(weight: "semibold", cell.years),
  )
  align(center, text(11pt, fill: accent, weight: "semibold", cell.name) + if cell.body {
    h(3pt) + box(
      inset: (x: 3pt), outset: (y: 2pt), radius: 5pt, fill: accent,
      text(7pt, fill: white, weight: "semibold")[Thân],
    )
  })
  text(9.4pt, weight: "semibold", if cell.major.len() > 0 { lines(cell.major, whole: true) } else {
    text(fill: muted, weight: "regular", style: "italic")[Vô chính diệu]
  })
  grid(columns: (1fr, 1fr), column-gutter: 3pt, lines(cell.good), lines(cell.bad))
  v(1fr)
  grid(
    columns: (1fr, 1fr), column-gutter: 3pt, row-gutter: 3pt,
    grid.hline(stroke: 0.4pt + rgb("#cfdad5")),
    grid.cell(inset: (top: 3pt), text(fill: muted, lines(cell.thai_tue))),
    grid.cell(inset: (top: 3pt), text(fill: muted, lines(cell.bac_si))),
    cell.stage,
    text(fill: accent, weight: "semibold", cell.marks.join(" · ")),
  )
}
// Stars that do not fit would be printed over the next palace. Better no file than such a one.
#let fitted(width, height, body) = context {
  assert(measure(block(width: width, body)).height <= height, message: "a palace is too full")
  block(width: width, height: height, body)
}
#let facts(rows) = grid(
  columns: (auto, 1fr), column-gutter: 5pt, row-gutter: 4.2pt,
  ..rows.map(row => (text(fill: muted, row.label), align(right, row.text))).flatten()
)
#let tiles(items) = grid(columns: (1fr,) * 4, column-gutter: 4pt, ..items)
#let part(title) = block(above: 8.5pt, below: 4.5pt, text(9.6pt, fill: accent, weight: "semibold", title))
#let heaven(chart) = {
  set text(8.8pt)
  set par(leading: 0.45em, spacing: 0.55em)
  align(center)[
    #text(13pt, fill: accent, weight: "semibold")[Thiên bàn] \
    #v(1pt)
    #text(10pt, weight: "semibold", chart.year)
  ]
  grid(
    columns: (1fr, 1.04fr), column-gutter: 11pt,
    part[Thông tin sinh] + facts(chart.birth) + part[Căn cứ an sao] + chart.basis.map(row =>
      par(text(fill: muted, row.label + ": ") + row.text)).join(),
    part[Mệnh bàn] + facts(chart.heaven) + v(4.2pt) + facts(chart.origin),
  )
  v(1fr)
  part[Bốn trụ]
  tiles(chart.pillars.map(row => text(fill: muted, row.label) + linebreak() + strong(row.text)))
  v(1fr)
  part[Tứ hóa năm sinh]
  tiles(chart.hoa.map(row => text(fill: accent, weight: "semibold", "Hóa " + row.type) + linebreak()
    + strong(row.star) + linebreak() + text(fill: muted, row.palace)))
}

#page(margin: (x: 12mm, top: 15mm, bottom: 19mm), {
  chapter("la_so", "Lá số (Tử Vi)", turn: false, {
    if data.notice != none { small(data.notice) }
    v(1mm)
    let inset = 5pt
    grid(
      columns: (cell-width,) * 4,
      rows: (cell-height,) * 4,
      stroke: hair,
      grid.cell(x: 1, y: 1, colspan: 2, rowspan: 2, fill: pale, inset: 9pt, fitted(
        2 * cell-width - 18pt, 2 * cell-height - 18pt, heaven(data.chart),
      )),
      ..data.chart.palaces.map(cell => grid.cell(
        x: cell.column, y: cell.row, inset: inset,
        fitted(cell-width - 2 * inset, cell-height - 2 * inset, seat(cell)),
      ))
    )
    set text(8.5pt, fill: muted)
    set par(leading: 0.5em)
    [Số ở góc phải trên là tuổi của đại vận. Chữ trong ngoặc là độ sáng: M là Miếu, V là Vượng, Đ là
      Đắc, B là Bình, H là Hãm. Chữ trong khung là tứ hóa năm sinh. Phụ tinh cát ở cột trái, phụ
      tinh hung ở cột phải. Dưới vạch là vòng Thái Tuế, vòng Bác Sĩ, rồi tới vòng Tràng Sinh và
      Tuần, Triệt nếu có.]
  })
})

// --- Overview

#chapter("tong_quan", "Tổng quan (Tử Vi)", {
  let told = data.overview
  if told.gap != none { note(told.gap) } else {
    [Máy ghép phần này từ lá số và câu trích trong sách, không dùng AI. Mỗi câu đi cùng dữ kiện của
      lá số làm nó khớp, tên sách và số trang.]
    note[Câu trích giữ nguyên lời sách#if data.cut [, trừ chỗ có dấu (…). Ở chỗ ấy lời sách quá
        nặng, hoặc chỉ dành cho giới tính kia, nên báo cáo không in].
      #if told.verified > 0 [#told.verified câu đã được người có chuyên môn xác minh.] else [Chưa có
        câu nào được người có chuyên môn xác minh.]]
  }
  for part in told.parts {
    heading(level: 2, part.title)
    heading(level: 3)[Lá số có gì]
    together(list(..part.facts, ..part.links))
    if told.gap == none {
      heading(level: 3)[Sách nói gì]
      if part.empty != none { par(part.empty) }
      if part.shared {
        small[Sách viết chung cho Mệnh và Thân. Câu có chữ “cung Mệnh” ở mục này là nói về cung
          Thân.]
      }
      for group in part.groups {
        if group.about != "" {
          block(above: 1.4em, below: 0.7em, sticky: true, text(weight: "semibold", fill: accent, group.about))
        }
        for item in group.items {
          quotation(item, after: ". Lá số có: " + item.basis.join("; ") + ".")
          if item.notes != "" { pad(left: 12.4pt, small(item.notes)) }
        }
      }
      if part.hidden > 0 {
        small[Còn #part.hidden câu khớp với lá số nhưng không in, vì lời nặng nề, như nói về cái
          chết, bệnh tật, tù tội hoặc chê bai.]
        parbreak()
      }
      if part.open > 0 {
        small[Còn #part.open câu sách máy chưa xét được vì thiếu dữ kiện hoặc chưa hiểu hết câu. Đó
          không phải nhận định về lá số, nên báo cáo không in. Bạn đọc được chúng trên trang.]
      }
    }
  }
})

// --- Articles

#for article in data.articles {
  chapter(article.id, article.title + " (Tử Vi)", {
    small(article.status)
    if article.summary != none { note[*Tóm lại:* #article.summary] }
    heading(level: 2)[Lá số có gì]
    set list(spacing: 0.55em)
    together(text(10pt, list(..article.facts, ..article.links)))
    if article.withdrawn > 0 {
      note[#article.withdrawn ý đã được gỡ vì câu sách làm căn cứ không còn được dùng.]
    }
    if article.claims.len() > 0 { heading(level: 2)[Có thể hiểu thế nào] }
    for claim in article.claims {
      if claim.title != "" { heading(level: 3, claim.title) }
      par[#if claim.insight != "" [*Sách nói:* ]#claim.interpretation]
      if claim.insight != "" { par[*AI suy ra:* #claim.insight] }
      if claim.advice != "" { par[*Bạn có thể thử:* #claim.advice] }
      block(sticky: true, small[*Căn cứ.* Lá số có: #claim.basis.join("; "). Sách viết:])
      for item in claim.quotes { quotation(item) }
    }
    if article.limitations.len() > 0 {
      heading(level: 2)[Giới hạn của bài]
      list(..article.limitations)
    }
    if article.question != "" {
      block(above: 1.8em, breakable: false, {
        small[Một câu để bạn tự ngẫm]
        block(above: 0.7em, text(13pt, fill: accent, article.question))
      })
    }
  })
}

#if data.unread.len() > 0 {
  chapter("khong_luan", "Phần không có bài luận (Tử Vi)", {
    [Báo cáo kể đủ mọi phần của lá số. Những phần dưới đây không có bài, kèm lý do.]
    for row in data.unread {
      block(breakable: false, above: 2.1em, {
        heading(level: 2, row.name)
        row.why
      })
    }
  })
}

// --- Viewing year

// A chapter of a few lines shares its page with this one.
#chapter("nam_xem", "Năm xem " + str(data.year.year) + " (Tử Vi)", turn: data.unread.len() not in (1, 2), {
  let year = data.year
  note[Phần này chỉ có dữ kiện do máy tính. Kho sách chưa có cuốn nào nói về vận hạn, nên báo cáo
    không luận năm này tốt hay xấu.]
  pairs((
    (label: "Năm", text: str(year.year) + " · " + year.can_chi),
    (label: "Tuổi", text: str(year.age) + " tuổi"),
    (label: "Đại vận", text: "Cung " + year.major.palace + ", từ " + year.major.years + " tuổi"),
    (label: "Chiều đại vận", text: year.way),
    (label: "Tiểu hạn", text: "Cung " + year.minor),
  ))
  show table.cell.where(y: 0): set text(fill: accent, weight: "semibold")
  set table(stroke: (x: none, y: hair), inset: (x: 0pt, y: 6.5pt))
  heading(level: 2)[Lưu tứ hóa]
  table(
    columns: (1fr, 1fr, 1fr),
    table.header[Hóa][Sao][Cung],
    ..year.hoa.map(row => ("Hóa " + row.type, row.star, row.palace)).flatten()
  )
  heading(level: 2)[Lưu tinh]
  table(
    columns: (1fr, 2fr),
    table.header[Cung][Sao lưu trong năm],
    ..year.stars.map(row => (row.palace, row.stars.join(", "))).flatten()
  )
})

// --- Bát Tự

#chapter("bat_tu", "Bốn trụ (Bát Tự)", {
  let four = data.bat_tu
  note[Phần này chỉ có dữ kiện do máy tính theo tiết khí. Không có lời luận của AI hay của sách.]
  heading(level: 2)[Bốn trụ và Nhật Chủ]
  tagged(four.pillars + four.master + four.terms)
  heading(level: 2)[Thập Thần và Tàng Can]
  tagged(four.gods)
  heading(level: 2)[Ngũ hành]
  tagged(four.elements)
  heading(level: 2)[Quan hệ giữa các trụ]
  tagged(four.relations)
  heading(level: 2)[Chưa kết luận]
  tagged(four.strength + four.warnings)
})

#chapter("bat_tu_van", "Đại vận và năm xem (Bát Tự)", {
  let four = data.bat_tu
  heading(level: 2)[Khởi vận]
  tagged(four.start)
  heading(level: 2)[Các đại vận]
  tagged(four.luck)
  heading(level: 2)[Năm xem]
  tagged(four.annual)
})

#chapter("doi_chieu", "Điểm chung và khác biệt", {
  note(data.compare.note)
  for group in data.compare.groups {
    block(breakable: false, above: 1.7em, {
      block(below: 0.8em, text(weight: "semibold", fill: accent, group.title))
      grid(
        columns: (17mm, 1fr),
        column-gutter: 7pt,
        row-gutter: 0.85em,
        ..group.rows.map(row => (tag(row.system), row.text)).flatten()
      )
    })
  }
})

// --- Limits, versions, books

#chapter("gioi_han", "Giới hạn và nguồn", {
  heading(level: 2)[Đọc báo cáo này thế nào]
  list(
    [Báo cáo chỉ để tham khảo và tự suy ngẫm. Đây không phải lời khuyên về y tế, pháp lý hay tài
      chính. Việc quan trọng xin hỏi người có chuyên môn.],
    [Bài luận do AI viết từ câu trích trong sách. Máy kiểm câu dẫn có thật, chữ trích đúng nguyên
      văn và từ ngữ. Chưa có người nào đọc lại, nên bài có thể sai hoặc sót ý.],
    [Khi bài luận và câu sách không khớp nhau, hãy tin câu sách in cạnh đó hơn.],
    [Bài luận và câu sách chỉ thuộc hệ Tử Vi. Quy tắc Bát Tự chưa được chuyên gia đối chứng.],
    [Tử Vi và Bát Tự nói về xu hướng. Không hệ nào quyết định thay bạn điều gì.],
  )
  if data.notice != none { note(data.notice) }
  if data.simulated {
    note[*Bản thử.* Trong tệp này có bài do mô hình giả lập viết. Nội dung không có giá trị luận
      giải.]
  }
  heading(level: 2)[Quy ước và phiên bản]
  pairs(data.chart.rules + data.versions, width: 46mm)
  heading(level: 2)[Sách đã trích]
  if data.books.len() == 0 [Báo cáo này không trích câu sách nào.] else {
    list(..data.books)
    small[Số trang theo bản đã nhập, có thể lệch với bản in.]
  }
  v(2.2em)
  align(center, text(fill: accent, weight: "semibold")[Hết báo cáo #data.code])
  mark("het")
})
