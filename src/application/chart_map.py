"""The free map: what the chart says about each of the twelve palaces, in everyday words.

Code puts it together from the points a chart satisfies, so it needs neither the book library nor
the AI and reads the same every time. No palace is ever empty: one whose points rest on general
knowledge alone says so in `coverage` and `limits`, and always keeps the facts it was read from.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from src.domain import tuvi_rules as rules
from src.domain.knowledge.facts import Facts, Palace, slug
from src.domain.points import DEEP, POINTS_VERSION, Point, Reading, read

_LIMITS = {
    "first": "Cung này mới được đọc ở lớp đầu: chính tinh, Tứ Hóa, Tuần và Triệt. "
    "Các sao nhỏ trong cung chưa được tính vào.",
    "general": "Dữ kiện của cung đã đủ. Một phần lời giải nghĩa dựa trên tính chất chung của sao, "
    "chưa có căn cứ riêng cho cung này.",
    "tat_ach": "Cung này nói về sức chịu đựng và nếp sống, không thay cho khám chữa bệnh.",
}


def chart_map(chart: Mapping[str, Any]) -> dict[str, Any]:
    facts = Facts(chart)
    readings = [read(facts, ident) for ident, _ in rules.PALACES]
    return {
        "chart_version_id": chart["chart_version_id"],
        "rules_version": chart["rules_version"],
        "points_version": POINTS_VERSION,
        "origin": "template",
        "highlights": _highlights(facts, readings),
        "palaces": [_palace(facts, reading) for reading in readings],
    }


def _palace(facts: Facts, reading: Reading) -> dict[str, Any]:
    palace, coverage = reading.palace, reading.coverage
    limits = [
        _LIMITS["first"] if palace.id not in DEEP else "",
        _LIMITS["general"] if palace.id in DEEP and coverage != "ready" else "",
        _LIMITS["tat_ach"] if palace.id == "tat_ach" else "",
    ]
    return {
        "id": palace.id,
        "name": palace.name,
        "question": reading.question,
        "about": reading.about,
        "coverage": coverage,
        "limits": " ".join(filter(None, limits)) or None,
        "facts": _lines(facts, seats(facts, palace)),
        "points": [_point(facts, point) for point in reading.points],
    }


def seats(facts: Facts, palace: Palace) -> list[str]:
    """What a reader checks first: the branch, the major stars, transformations and markers."""
    here = palace.id
    named = [f"{here}.chi", f"{here}.chinh_tinh"]
    named += [f"{here}.sao.{slug(star)}" for star in palace.majors]
    named += [f"{here}.hoa.{slug(name)}" for name, seat in facts.hoa.items() if seat is palace]
    named += [f"{here}.{slug(marker)}" for marker in sorted(palace.markers or ())]
    return [ident for ident in named if ident in facts]


def _lines(facts: Facts, idents: Iterable[str]) -> list[dict[str, str]]:
    return [{"id": ident, "text": facts.text(ident)} for ident in idents]


def _point(facts: Facts, point: Point) -> dict[str, Any]:
    return {
        "id": point.key,
        "title": point.title,
        "tone": point.tone,
        "text": point.text,
        "example": point.scene or None,
        "why": " ".join(filter(None, (point.why, point.when))) or None,
        "tip": point.tip or None,
        "facts": _lines(facts, point.facts),
    }


def _highlights(facts: Facts, readings: list[Reading]) -> list[dict[str, str]]:
    """Up to three: who the reader is, where things come easily and where they weigh."""
    chosen: list[tuple[Reading, Point]] = []
    menh = readings[0]
    if menh.points:
        # An empty Mệnh says first how it takes its colour, then which colour.
        leads = [point for point in menh.points if point.role == "lead"] or menh.points
        chosen.append((menh, leads[0]))
    for name in ("loc", "ky"):
        for reading in readings:
            for point in reading.points:
                if point.key.split(".")[1] == f"hoa_{name}":
                    chosen.append((reading, point))
    return [
        {
            "palace": reading.palace.id,
            "name": reading.palace.name,
            "title": point.title,
            "text": point.text,
        }
        for reading, point in chosen
    ]
