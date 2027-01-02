"""What one report says, as plain data for the template: the frozen content and its articles.

It says what the site says, in the same words, and leaves out what rests on a statement withdrawn
since. Sentences that depend on the chart are chosen here. The template has those that never change,
and how everything looks.
"""

import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import date
from typing import Any, NamedTuple
from unicodedata import normalize

from src.application.reading import evidence_view, reader_article, subject, units_of
from src.application.report import Content
from src.application.report_bat_tu import bat_tu_pages, compare_pages
from src.application.report_templates import BOTH_FIRST
from src.application.topics import TOPICS
from src.domain.knowledge.tone import CUT

NOTICE = (
    "Bản phát triển: quy tắc an sao chưa được chuyên gia đối chứng. "
    "Thấy sai, hãy báo lại kèm ngày giờ sinh."
)
# Column and row of the seats from Tý to Hợi, as in palaceSlots of apps/web/lib/chart-layout.ts.
_SEATS = ((2, 3), (1, 3), (0, 3), (0, 2), (0, 1), (0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2),
          (3, 3))  # fmt: skip
# Letters, digits and marks that the font of the template has. A name is typed by its owner and may
# hold any other, and one missing letter must not cost them the report.
_UNPRINTED = re.compile("[^\x20-\x7e\xa0-\u024f\u0300-\u036f\u1e00-\u1eff\u2010-\u2027]+")
_MISSING = "□"
_NO_MAJOR = "Vô chính diệu"
_BOOK = ("title", "author", "authorship", "edition", "school")

_KINDS = {"exact": "Chính xác", "estimated": "Ước lượng", "branch": "Khung giờ"}
_CALENDARS = {"solar": "Dương lịch", "lunar": "Âm lịch"}
_SEXES = {"male": "Nam", "female": "Nữ"}
_WAYS = {"forward": "Thuận", "reverse": "Nghịch"}
_BRANCHES = ("Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi")
_HEAVEN = {
    "can_chi": "Can Chi",
    "polarity": "Âm dương",
    "nap_am": "Nạp âm",
    "cuc": "Cục",
    "menh_lord": "Chủ Mệnh",
    "than_lord": "Chủ Thân",
    "menh_cuc": "Mệnh và Cục",
}
_TABLES = {"vn": "Bảng Việt Nam", "trung_chau": "Bảng Trung Châu"}
_FIRE = {"vn": "Theo giới tính và âm dương năm sinh", "forward": "Cùng đếm thuận"}
_LATE = {"next_day": "Tính sang ngày hôm sau"}
_LEAP = {"same_month": "Theo tháng cùng số"}
_OVERVIEW = {"menh": "Cung Mệnh", "than": "Cung Thân", "menh_cuc": "Mệnh và Cục"}
_AUTHORSHIPS = {"co_ten": "có tên tác giả", "gan_ten": "gán tên", "khong_ro": "không rõ tác giả"}
_EDITIONS = {
    "trang_in": "Ảnh trang in",
    "go_lai": "Bản gõ lại",
    "ocr": "Máy đọc từ ảnh",
    "dich": "Bản dịch",
    "dich_may": "Máy dịch",
}
# Why a section has no article.
_UNREAD = {
    "thin": "Các cuốn sách đang dùng nói quá ít về phần này ở lá số của bạn. Viết thêm sẽ là đoán, "
    "nên báo cáo để trống.",
    "silent": "Trang này không luận cung Tật Ách, vì chương sách về cung ấy nói về thương tích và "
    "bệnh tật. Chuyện sức khỏe xin hỏi bác sĩ.",
    "closed": "Phần này chưa được mở cho lá số lúc làm báo cáo.",
}


class Misfit(ValueError):
    """Articles and content that do not belong to each other. Says which check, and no more."""


class Written(NamedTuple):
    """One article as it is stored, and what it was written from."""

    section: str
    pack: Mapping[str, Any]
    article: Mapping[str, Any]
    model: str
    reader: str | None
    simulated: bool


class Pages(NamedTuple):
    data: dict[str, Any]
    # The chapters in the order they have to be found in the file.
    chapters: list[str]
    # Every statement of a book that is printed, or that something printed rests on.
    units: list[str]


def quoted(whole: Content, found: Iterable[Written]) -> set[str]:
    """Every statement that may be printed. Which of them were withdrawn has to be asked first."""
    units = {row["id"] for part in whole.overview["sections"] for row in part["statements"]}
    return units.union(*(units_of(one.pack) for one in found))


def pages(whole: Content, code: str, found: Sequence[Written], gone: Collection[str]) -> Pages:
    """found: the articles in the order of their sections. gone: statements withdrawn since."""
    _fitting(whole, found)
    read = [_article(one, gone) for one in found]
    told = _overview(whole.overview, gone)
    name, name_cut = named_in(whole.name)
    unread = [
        {"name": _called(row["id"], row["name"]), "why": _UNREAD[row["kind"]]}
        for row in whole.sections
        if row["kind"] != "article"
    ]
    units = sorted({ident for part in (told, *read) for ident in part.pop("units")})
    printed = {ident for part in (told, *read) for ident in part.pop("sources")}
    shelf = {
        book["id"]: book
        for books in (whole.overview["sources"], *(one.pack["sources"] for one in found))
        for book in books
    }
    chart, period = whole.chart, whole.period
    names = {palace["id"]: palace["name"] for palace in chart["palaces"]}
    data: dict[str, Any] = {
        "code": code,
        "made_on": _day(whole.made_on),
        "name": name,
        "name_cut": name_cut,
        "notice": NOTICE if chart["status"] == "unverified" else None,
        "simulated": any(one.simulated for one in found),
        "birth": _birth(chart),
        "chart": _chart(chart, period, names),
        "overview": told,
        "articles": read,
        "unread": unread,
        "year": _year(period, names),
        "versions": _versions(whole, found),
        "books": [_book(shelf[ident]) for ident in shelf if ident in printed],
    }
    data["cut"] = _any_cut(told, read)
    chapters = ["la_so", "tong_quan", *(one.section for one in found)]
    chapters += [*(["khong_luan"] if unread else []), "nam_xem", "gioi_han"]
    if whole.template == BOTH_FIRST:
        if whole.bat_tu is None:
            raise Misfit("bat_tu")
        data["bat_tu"], data["compare"] = bat_tu_pages(whole), compare_pages(whole)
        data["versions"].append(_row("Bộ tính Bát Tự", whole.bat_tu["version"]))
        chapters[-1:] = ["bat_tu", "bat_tu_van", "doi_chieu", "gioi_han"]
    data = {name: _printable(value) for name, value in data.items()}
    return Pages(data, chapters, units)


def _fitting(whole: Content, found: Sequence[Written]) -> None:
    if [one.section for one in found] != whole.articles():
        raise Misfit("sections")
    for one in found:
        if one.pack["chart_version_id"] != whole.chart["chart_version_id"]:
            raise Misfit("chart")
        if (subject(one.pack) or {}).get("id") != one.section:
            raise Misfit("subject")


def named_in(name: str) -> tuple[str, bool]:
    """The name as it can be printed, and whether letters are missing from it."""
    printed, missing = _UNPRINTED.subn(_MISSING, name)
    return printed, missing > 0


def _printable(value: Any) -> Any:
    """One letter that the font lacks would cost the whole file. The check of articles lets a few of
    them pass, and a finished article is never written again."""
    if isinstance(value, str):
        return _UNPRINTED.sub(_letter, value)
    if isinstance(value, Mapping):
        return {name: _printable(one) for name, one in value.items()}
    if isinstance(value, list | tuple):
        return [_printable(one) for one in value]
    return value


def _letter(found: re.Match[str]) -> str:
    """As plain letters when it is only another way to write them."""
    if not found[0].strip():
        return found[0]
    plain = normalize("NFKC", found[0])
    return _MISSING if _UNPRINTED.search(plain) else plain


def _day(value: str) -> str:
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def _called(ident: str, name: str) -> str:
    return f"{'Chuyên đề' if ident in TOPICS else 'Cung'} {name}"


# --- The chart


def _row(label: str, text: str) -> dict[str, str]:
    return {"label": label, "text": text}


def _birth(chart: Mapping[str, Any]) -> list[dict[str, str]]:
    birth = chart["birth"]
    lunar, asked = birth["lunar"], birth["input"]
    leap = " nhuận" if lunar["is_leap_month"] else ""
    local = asked["time"].get("local")
    entered = [_CALENDARS[asked["calendar"]], *([local] if local else [])]
    return [
        _row("Dương lịch", _day(birth["solar"])),
        _row("Âm lịch", f"{lunar['day']:02}/{lunar['month']:02}/{lunar['year']}{leap}"),
        _row("Giờ sinh", f"{birth['hour_branch']} · {_KINDS[birth['time_precision']]}"),
        _row("Giới tính", _SEXES[chart["basis"]["sex"]]),
        _row("Đã nhập", " · ".join(entered)),
    ]


def _chart(
    chart: Mapping[str, Any], period: Mapping[str, Any], names: Mapping[str, str]
) -> dict[str, Any]:
    birth, basis, heaven = chart["birth"], chart["basis"], chart["heaven"]
    pillars, natal = birth["pillars"], chart["tu_hoa"]
    rules = birth["conventions"]
    return {
        "year": f"Năm {period['year']} · {period['can_chi']} · {period['age']} tuổi",
        "birth": _birth(chart),
        "pillars": [
            _row(f"Trụ {name}", pillars[key])
            for key, name in (("year", "năm"), ("month", "tháng"), ("day", "ngày"), ("hour", "giờ"))
        ],
        "basis": [
            _row(
                "An sao theo",
                f"Ngày {basis['day']} tháng {basis['month']} năm {basis['lunar_year']} âm lịch · "
                f"giờ {_BRANCHES[basis['hour']]}",
            ),
            *(_row("Ghi chú", note) for note in birth["notes"]),
        ],
        "heaven": [
            *(_row(label, heaven[key]) for key, label in _HEAVEN.items()),
            _row("Chiều đại vận", _WAYS[heaven["direction"]]),
        ],
        "hoa": _landings(natal["natal"], names),
        "origin": [
            _row("Cung Lai Nhân", names[natal["origin"]]),
            _row("Bảng tứ hóa", _TABLES.get(natal["table"], natal["table"])),
        ],
        "rules": [
            _row("Hỏa Tinh, Linh Tinh", _choice(_FIRE, chart["options"]["hoa_linh"])),
            _row("Múi giờ", rules["zone"]),
            _row("Giờ Tý muộn", _choice(_LATE, rules["late_ty"])),
            _row("Tháng nhuận", _choice(_LEAP, rules["leap_month"])),
        ],
        "palaces": [
            _palace(palace, _SEATS[_BRANCHES.index(palace["branch"])])
            for palace in chart["palaces"]
        ],
    }


def _choice(names: Mapping[str, str], value: str) -> str:
    """One the site has no name for is shown as it is."""
    return names.get(value, value)


def _palace(palace: Mapping[str, Any], seat: tuple[int, int]) -> dict[str, Any]:
    stars = palace["stars"]
    small = [star for star in stars if star["kind"] == "minor"]

    def some(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
        return [{key: star[key] for key in ("name", "brightness", "hoa")} for star in rows]

    return {
        "column": seat[0],
        "row": seat[1],
        "name": palace["name"],
        "seat": f"{palace['stem']} {palace['branch']}",
        "body": palace["body"],
        "years": "{start_age}–{end_age}".format_map(palace["major_period"]),
        "major": some(star for star in stars if star["kind"] == "major"),
        **{
            nature: some(star for star in small if not star["ring"] and star["nature"] == nature)
            for nature in ("good", "bad")
        },
        **{
            ring: some(star for star in small if star["ring"] == ring)
            for ring in ("thai_tue", "bac_si")
        },
        "marks": [mark for mark in palace["markers"] if mark != _NO_MAJOR],
        "stage": palace["life_stage"],
    }


def _landings(rows: Iterable[Mapping[str, Any]], names: Mapping[str, str]) -> list[dict[str, str]]:
    return [
        {"type": row["type"], "star": row["star"], "palace": names[row["palace_id"]]}
        for row in rows
    ]


def _year(period: Mapping[str, Any], names: Mapping[str, str]) -> dict[str, Any]:
    major, stars = period["major"], period["stars"]
    return {
        "year": period["year"],
        "can_chi": period["can_chi"],
        "age": period["age"],
        "way": _WAYS[period["direction"]],
        "major": {
            "palace": names[major["palace_id"]],
            "years": f"{major['start_age']}–{major['end_age']}",
        },
        "minor": names[period["minor"]["palace_id"]],
        "hoa": _landings(period["hoa"], names),
        "stars": [
            {"palace": name, "stars": here}
            for ident, name in names.items()
            if (here := [_bright(star) for star in stars if star["palace_id"] == ident])
        ],
    }


def _bright(star: Mapping[str, Any]) -> str:
    return f"{star['name']} ({star['brightness']})" if star["brightness"] else star["name"]


# --- What the books say


def _where(titles: Mapping[str, str], row: Mapping[str, Any]) -> str:
    first, last = row["pages"]
    return f"{titles[row['source']]}, trang {first if first == last else f'{first}–{last}'}"


def _titles(books: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    return {book["id"]: book["title"] for book in books}


def _overview(told: Mapping[str, Any], gone: Collection[str]) -> dict[str, Any]:
    sections = [evidence_view({"evidence": part}, gone) for part in told["sections"]]
    titles = _titles(told["sources"])
    shown = {row["id"]: _OVERVIEW[part["id"]] for part in sections for row in part["statements"]}
    verified = [
        row["id"]
        for part in sections
        for row in part["statements"]
        if (row["expert"] or {}).get("verdict") == "verified"
    ]
    return {
        "gap": _gap(told),
        "verified": len(verified),
        "parts": [_part(part, titles, shown) for part in sections],
        "units": list(shown),
        "sources": {row["source"] for part in sections for row in part["statements"]},
    }


def _gap(told: Mapping[str, Any]) -> str | None:
    if told["knowledge_version"] is None:
        return "Chưa có tài liệu nào được dùng, nên phần này chỉ có dữ kiện của lá số."
    if not told["sources"]:
        return (
            "Sách đang dùng an sao khác lá số này, nên máy không áp câu nào. Phần này chỉ có dữ "
            "kiện của lá số."
        )
    return None


def _part(
    part: Mapping[str, Any], titles: Mapping[str, str], shown: Mapping[str, str]
) -> dict[str, Any]:
    groups: list[dict[str, Any]] = []
    for row in part["statements"]:
        # They come sorted by what they are about, so neighbours belong together.
        about = row["about"] or ("" if part["id"] == "menh_cuc" else "Vị trí cung và các sao chiếu")
        if not groups or groups[-1]["about"] != about:
            groups.append({"about": about, "items": []})
        groups[-1]["items"].append(
            {
                "text": row["quote"],
                "where": _where(titles, row) + (". Trường hợp chung" if row["general"] else ""),
                "basis": [fact["text"] for fact in row["facts"]],
                "notes": " ".join(_notes(row, part, shown)),
            }
        )
    return {
        "title": _OVERVIEW[part["id"]],
        "facts": [line["text"] for line in part["facts"]],
        "links": [line["text"] for line in part["links"]],
        "groups": groups,
        "empty": _empty(part) if titles and not groups else None,
        "shared": part["id"] == "than" and bool(groups),
        "hidden": part["hidden"],
        "open": len(part["open"]) + part["open_hidden"],
    }


def _empty(part: Mapping[str, Any]) -> str:
    if part["id"] == "than" and part["palace"] == "menh":
        return "Thân đóng ngay cung Mệnh, nên đọc chung với mục Cung Mệnh ở trên."
    if part["hidden"]:
        return "Các câu sách khớp với mục này đều không hiện."
    return "Chưa có câu sách nào khớp với mục này."


def _notes(
    row: Mapping[str, Any], part: Mapping[str, Any], shown: Mapping[str, str]
) -> Iterable[str]:
    if row["borrowed"]:
        yield "Cung không có chính tinh nên câu này xét theo sao ở cung xung chiếu."
    if row["partial"]:
        yield (
            "Câu này còn nhắc tới sao, tuổi hoặc vị trí khác mà máy chưa đối chiếu, nên có thể chỉ "
            "một phần của câu đúng với bạn."
        )
    here = {item["id"] for item in part["statements"]}
    others = [ident for ident in row["opposed"] if ident not in here]
    if len(others) < len(row["opposed"]):
        yield "Có câu nói ngược lại ở cùng mục này."
    if titles := dict.fromkeys(shown[ident] for ident in others if ident in shown):
        yield f"Có câu nói ngược lại ở mục {', '.join(titles)}."
    if any(ident not in shown for ident in others):
        yield "Có câu nói ngược lại nhưng không hiện vì lời nặng nề."


def _article(one: Written, gone: Collection[str]) -> dict[str, Any]:
    told = _as_claims(reader_article(one.pack, one.article, gone))
    evidence = evidence_view(one.pack, gone)
    rows = {
        row["id"]: row for part in (evidence, *evidence["related"]) for row in part["statements"]
    }
    titles = _titles(one.pack["sources"])
    about = subject(one.pack)
    assert about
    used = {ident for claim in told["claims"] for ident in claim["statements"]}
    summary = told["summary"]
    return {
        "id": one.section,
        "title": _called(one.section, about["name"]),
        "status": _status(one),
        "summary": summary and summary["text"],
        "facts": [line["text"] for line in evidence["facts"]],
        "links": [line["text"] for line in evidence["links"]],
        "withdrawn": told["withdrawn"],
        "claims": [
            {key: claim[key] for key in ("title", "interpretation", "insight", "advice")}
            | {
                "basis": [fact["text"] for fact in claim["facts"]],
                # In the order of the book, as on the site.
                "quotes": [
                    {"text": row["quote"], "where": _where(titles, row)}
                    for ident, row in rows.items()
                    if ident in claim["statements"]
                ],
            }
            for claim in told["claims"]
        ],
        "limitations": told["limitations"],
        "question": told["next_question"],
        "units": used | set(summary["statements"] if summary else ()),
        "sources": {rows[ident]["source"] for ident in used},
    }


def _as_claims(told: dict[str, Any]) -> dict[str, Any]:
    """An essay in the shape the first templates print: one of them may get it when it is made again."""
    if told["version"] == 1:
        return told
    return {
        "claims": [
            {
                "title": part["title"],
                "interpretation": " ".join(part["paragraphs"]),
                "insight": "",
                "advice": "",
                "facts": part["facts"],
                "statements": [],
            }
            for part in told["sections"]
        ],
        "summary": {"text": told["summary"], "statements": []},
        "limitations": [told["limits"]] if told["limits"] else [],
        "next_question": told["follow_ups"][0] if told["follow_ups"] else "",
        "withdrawn": told["withdrawn"],
    }


def _status(one: Written) -> str:
    if one.simulated:
        return "Bài do mô hình giả lập viết để thử. Nội dung không có giá trị luận giải."
    if one.reader:
        return (
            "Bài do AI viết, máy kiểm câu dẫn và từ ngữ, một AI khác đọc lại. Chưa có người có "
            "chuyên môn đọc lại."
        )
    return (
        "Bài do AI viết. Máy chỉ kiểm được câu dẫn và từ ngữ, không kiểm được lời giải có sát ý "
        "sách. Chưa có người có chuyên môn đọc lại."
    )


def _any_cut(told: Mapping[str, Any], read: Iterable[Mapping[str, Any]]) -> bool:
    """Whether a quotation shows the mark of something left out."""
    texts = [
        item["text"] for part in told["parts"] for row in part["groups"] for item in row["items"]
    ]
    texts += [quote["text"] for one in read for claim in one["claims"] for quote in claim["quotes"]]
    return any(CUT in text for text in texts)


# --- The last page


def _versions(whole: Content, found: Iterable[Written]) -> list[dict[str, str]]:
    known = [whole.overview["knowledge_version"], *(one.pack["knowledge_version"] for one in found)]
    writers = [f"{one.model} (giả lập)" if one.simulated else one.model for one in found]
    readers = [one.reader for one in found if one.reader]
    return [
        _row(label, ", ".join(dict.fromkeys(texts)))
        for label, texts in (
            ("Bản mẫu", [whole.template]),
            ("Quy tắc an sao", [whole.chart["rules_version"]]),
            ("Lịch", [whole.chart["calendar_version"]]),
            ("Bản tri thức", [version for version in known if version]),
            ("Mô hình viết", writers),
            ("Mô hình đọc lại", readers),
        )
        if texts
    ]


def _book(book: Mapping[str, Any]) -> str:
    title, author, authorship, edition, school = (book[key] for key in _BOOK)
    return f"{title}, {author} ({_AUTHORSHIPS[authorship]}). {_EDITIONS[edition]}, {school}."
