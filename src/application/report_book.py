"""What a report of the newer templates says: the twelve palaces in the order of the chart, each with
its article where there is one and with the points of the map where there is none, then the topics.

Readers get reasons and facts of their own chart. Which book taught them is not printed.
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Any

from src.application.reading import PLACES, evidence_view, reader_article
from src.application.report import Content
from src.application.report_bat_tu import bat_tu_pages, compare_pages
from src.application.report_pages import (
    NOTICE,
    Misfit,
    Pages,
    Written,
    _birth,
    _called,
    _chart,
    _day,
    _fitting,
    _printable,
    _row,
    _versions,
    _year,
    named_in,
    pages,
)
from src.application.report_templates import BOTH

_OWN = (
    "Lời giải nghĩa này do máy ghép từ lá số của bạn theo bộ luận điểm của Tử Vi AI, không dùng AI."
)
# Said of a palace that has no article, by the reason.
_NO_ARTICLE = {
    "thin": "Cung này chưa đủ căn cứ cho một bài luận dài. " + _OWN,
    "closed": "Bài luận dài của cung này chưa được mở lúc làm báo cáo. " + _OWN,
    "silent": "Cung này chưa có bài luận dài lúc làm báo cáo. " + _OWN,
}
_NO_TOPIC = {
    "thin": "Lá số của bạn chưa đủ căn cứ cho chuyên đề này. Viết thêm sẽ là đoán, nên báo cáo để trống.",
    "closed": "Chuyên đề này chưa được mở cho lá số lúc làm báo cáo.",
}


def printed(whole: Content, code: str, found: Sequence[Written], gone: Collection[str]) -> Pages:
    """The pages of any template. A report keeps the one it began with."""
    return pages(whole, code, found, gone) if whole.map is None else _book(whole, code, found, gone)


def _book(whole: Content, code: str, found: Sequence[Written], gone: Collection[str]) -> Pages:
    _fitting(whole, found)
    assert whole.map is not None
    articles = {one.section: one for one in found}
    points = {palace["id"]: palace for palace in whole.map["palaces"]}
    if points.keys() != PLACES.keys():
        raise Misfit("map")
    sections = [
        _palace(points[row["id"]], row["kind"], articles.get(row["id"]), gone)
        if row["id"] in points
        else _topic(row["name"], articles[row["id"]], gone)
        for row in whole.sections
        if row["id"] in points or row["id"] in articles
    ]
    unread = [
        {"name": _called(row["id"], row["name"]), "why": _NO_TOPIC[row["kind"]]}
        for row in whole.sections
        if row["id"] not in points and row["id"] not in articles
    ]
    chart, period = whole.chart, whole.period
    names = {palace["id"]: palace["name"] for palace in chart["palaces"]}
    name, name_cut = named_in(whole.name)
    data: dict[str, Any] = {
        "code": code,
        "made_on": _day(whole.made_on),
        "name": name,
        "name_cut": name_cut,
        "notice": NOTICE if chart["status"] == "unverified" else None,
        "simulated": any(one.simulated for one in found),
        "birth": _birth(chart),
        "chart": _chart(chart, period, names),
        "highlights": [
            {
                "title": one["title"],
                "text": one["text"],
                "palace": _called(one["palace"], one["name"]),
            }
            for one in whole.map["highlights"]
        ],
        "sections": sections,
        "unread": unread,
        "year": _year(period, names),
        "versions": [*_versions(whole, found), _row("Bộ luận điểm", whole.map["points_version"])],
        "both": whole.template == BOTH,
    }
    chapters = ["la_so", "noi_bat", *(one["id"] for one in sections)]
    chapters += [*(["chuyen_de"] if unread else []), "nam_xem"]
    if data["both"]:
        if whole.bat_tu is None:
            raise Misfit("bat_tu")
        data["bat_tu"], data["compare"] = bat_tu_pages(whole), compare_pages(whole)
        data["versions"].append(_row("Bộ tính Bát Tự", whole.bat_tu["version"]))
        chapters += ["bat_tu", "bat_tu_van", "doi_chieu"]
    data = {name: _printable(value) for name, value in data.items()}
    units = sorted({unit for one in found for unit in _rests_on(one, gone)})
    return Pages(data, [*chapters, "gioi_han"], units)


def _palace(
    told: Mapping[str, Any], kind: str, one: Written | None, gone: Collection[str]
) -> dict[str, Any]:
    about = {
        "id": told["id"],
        "title": _called(told["id"], told["name"]),
        "question": told["question"],
        "facts": [fact["text"] for fact in told["facts"]],
    }
    if one:
        return about | _article(one, gone)
    return about | {
        "status": _NO_ARTICLE[kind],
        "summary": told["about"],
        "parts": [
            {
                "title": point["title"],
                "paragraphs": _kept(
                    point["text"],
                    point["why"],
                    point["example"] and f"Ví dụ: {point['example']}",
                    point["tip"] and f"Bạn có thể làm: {point['tip']}",
                ),
                "basis": [fact["text"] for fact in point["facts"]],
            }
            for point in told["points"]
        ],
        "notes": _kept(told["limits"]),
        "next": [],
        "withdrawn": 0,
    }


def _topic(name: str, one: Written, gone: Collection[str]) -> dict[str, Any]:
    evidence = evidence_view(one.pack, gone)
    facts = [line["text"] for line in (*evidence["facts"], *evidence["links"])]
    about = {"id": one.section, "title": _called(one.section, name), "question": "", "facts": facts}
    return about | _article(one, gone)


def _article(one: Written, gone: Collection[str]) -> dict[str, Any]:
    told = reader_article(one.pack, one.article, gone)
    if told["version"] == 2:
        summary, notes, asked = told["summary"], _kept(told["limits"]), told["follow_ups"]
        parts = [(part["title"], part["paragraphs"], part["facts"]) for part in told["sections"]]
    else:
        summary = told["summary"] and told["summary"]["text"]
        notes, asked = told["limitations"], _kept(told["next_question"])
        parts = [
            (
                claim["title"],
                _kept(" ".join(_kept(claim["interpretation"], claim["insight"])), claim["advice"]),
                claim["facts"],
            )
            for claim in told["claims"]
        ]
    return {
        "status": _written_by(one),
        "summary": summary,
        "parts": [
            {"title": title, "paragraphs": texts, "basis": [fact["text"] for fact in facts]}
            for title, texts, facts in parts
        ],
        "notes": notes,
        "next": asked,
        "withdrawn": told["withdrawn"],
    }


def _kept(*texts: str | None) -> list[str]:
    return [text for text in texts if text]


def _written_by(one: Written) -> str:
    if one.simulated:
        return "Bài do mô hình giả lập viết để thử. Nội dung không có giá trị luận giải."
    read = ", một AI khác đọc lại" if one.reader else ""
    return (
        f"Bài do AI viết từ dữ kiện lá số của bạn, máy kiểm căn cứ và từ ngữ{read}. Chưa có người có "
        "chuyên môn đọc lại."
    )


def _rests_on(one: Written, gone: Collection[str]) -> Iterable[str]:
    """The statements behind an article. They are not printed, and it still falls with them."""
    units = {item["id"]: item["unit"] for item in one.pack["statements"]}
    article = one.article
    if "sections" in article:
        cited = [part["note_ids"] for part in article["sections"]]
    else:
        cited = [
            part["source_ids"] for part in (article.get("summary"), *article["claims"]) if part
        ]
    for idents in cited:
        found = {units[ident] for ident in idents}
        # A part that lost one of them is not printed.
        if not found & set(gone):
            yield from found
