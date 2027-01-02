"""What one viewing year says to the owner of one chart, in everyday words.

Three layers meet here: the ten years as the ground, the palace of the year as the main matter, and
what the year's own stars touch in each of the twelve palaces. Texts are the project's own in
nam.toml. There is no score, because no table of weights has been approved (register N06); `tone`
only says which transformations of the year stand in a palace.
"""

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from src.domain.knowledge.facts import BRANCHES, Facts, Palace, slug
from src.domain.points import book, majors, read

YEAR_VERSION = "nam-1"

# Stars of the northern and the southern group. Tử Vi belongs to both, so it gives no rhythm.
_NORTH = frozenset({"Thái Âm", "Tham Lang", "Cự Môn", "Liêm Trinh", "Vũ Khúc", "Phá Quân"})
_BRIGHT = frozenset({"Miếu", "Vượng", "Đắc"})
_HOA = ("Kỵ", "Lộc", "Quyền", "Khoa")
_YOUNG, _OLD = 18, 66


def _tone(kinds: Sequence[str]) -> str:
    good, hard = any(kind != "Kỵ" for kind in kinds), "Kỵ" in kinds
    return "hai_mat" if good and hard else "toi" if hard else "sang" if good else "yen"


def _light(palace: Palace, star: str) -> str:
    return "sang" if palace.stars[star].level in _BRIGHT else "toi"


def _natal(facts: Facts, palace: Palace) -> dict[str, str]:
    """What the chart says of this palace for a whole life: the year only colours it."""
    points = read(facts, palace.id).points
    main = next(
        (point for role in ("pair", "lead") for point in points if point.role == role), None
    )
    found = main or points[0]
    return {"title": found.title, "text": found.text}


def _point(key: str, tone: str, why: str, told: Mapping[str, str], **words: str) -> dict[str, Any]:
    return {
        "id": key,
        "title": told["ten"],
        "tone": tone,
        "text": told["loi"].format(**words),
        "tip": told.get("nen"),
        "why": why,
    }


def _stars(facts: Facts, palace: Palace) -> tuple[Palace, list[str], str]:
    """The major stars that speak for a palace: its own, or those shining in from across."""
    if palace.majors:
        return palace, majors(palace), ""
    across = facts.opposite(palace.id)
    return (
        across,
        majors(across),
        f"Cung {palace.name} không có chính tinh nên đọc theo sao ở cung {across.name} chiếu sang.",
    )


def _meets(
    facts: Facts,
    layer: Mapping[str, Any],
    palace: Palace,
    hoa: Mapping[str, Sequence[str]],
) -> Iterator[dict[str, Any]]:
    told, places = book("nam")["gap"], book("nam")["noi"]
    here, at = palace.id, f"Tiểu hạn đứng ở cung {palace.name}"

    def made(key: str, tone: str, why: str, **words: str) -> dict[str, Any]:
        return _point(f"gap.{key}", tone, why, told[key], **words)

    if layer["major"]["palace_id"] == here:
        yield made("trung_cung", "sang", f"Đại vận và tiểu hạn cùng ở cung {palace.name}.")
    for kind in _HOA:
        if kind in hoa.get(here, ()):
            tone = "toi" if kind == "Kỵ" else "sang"
            yield made(f"nam_{slug(kind)}", tone, f"{at}, Hóa {kind} của năm cũng vào đây.")
    across = facts.opposite(here)
    if "Kỵ" in hoa.get(across.id, ()):
        yield made(
            "ky_chieu",
            "toi",
            f"{at}, Hóa Kỵ của năm ở cung {across.name} đối diện.",
            doi=places[across.id],
        )
    for other in facts.palaces:
        kinds = hoa.get(other.id, ())
        if "Lộc" in kinds and "Kỵ" in kinds:
            yield made(
                "loc_ky",
                "toi",
                f"Hóa Lộc và Hóa Kỵ của năm cùng vào cung {other.name}.",
                cung=other.name,
            )
        for kind, key, tone in (("Kỵ", "ky_ky", "toi"), ("Lộc", "loc_loc", "sang")):
            if kind in kinds and facts.hoa.get(kind) is other:
                yield made(
                    key, tone, f"Cung {other.name} có Hóa {kind} lúc sinh và Hóa {kind} của năm."
                )
    horse = next(star["palace_id"] for star in layer["stars"] if star["name"] == "Lưu Thiên Mã")
    ridden = facts.palace(horse)
    if (
        "Lộc" in hoa.get(horse, ())
        or "Lộc Tồn" in ridden.stars
        or facts.hoa.get("Lộc") is ridden
        or any(s["name"] == "Lưu Lộc Tồn" and s["palace_id"] == horse for s in layer["stars"])
    ):
        yield made(
            "ma_loc",
            "sang",
            f"Lưu Thiên Mã và lộc cùng ở cung {ridden.name}.",
            cung=ridden.name,
        )
    markers = palace.markers or frozenset()
    for marker in ("Tuần", "Triệt"):
        if marker in markers:
            yield made(slug(marker), "toi", f"Cung {palace.name} có {marker} án ngữ.")
    if not palace.majors:
        yield made("trong", "toi", f"Cung {palace.name} không có chính tinh.")
    elif not markers and (first := majors(palace)[0]) != "Tử Vi":
        key = "bac_dau" if first in _NORTH else "nam_dau"
        yield made(key, "sang", f"{at}, {first} là chính tinh đứng đầu ở đó.", sao=first)


def _lines(
    layer: Mapping[str, Any], here: str, landed: Sequence[Mapping[str, str]]
) -> list[dict[str, str]]:
    """Everything the year brings to one palace, the transformations first."""
    told = book("nam")
    lines = [
        {
            "mark": f"Hóa {item['type']} ({item['star']})",
            "tone": "toi" if item["type"] == "Kỵ" else "sang",
            "text": told["hoa"][slug(item["type"])][here],
        }
        for item in sorted(landed, key=lambda item: _HOA.index(item["type"]))
    ]
    for star in layer["stars"]:
        if star["palace_id"] != here:
            continue
        key = slug(star["name"].removeprefix("Lưu "))
        lines.append(
            {
                "mark": star["name"],
                "tone": "sang" if key in {"loc_ton", "thien_ma"} else "yen",
                "text": told["luu"][key][here],
            }
        )
    return lines


def _headline(
    facts: Facts, layer: Mapping[str, Any], where: Mapping[str, Palace], title: str
) -> dict[str, str]:
    places = book("nam")["noi"]
    minor, major = facts.palace(layer["minor"]["palace_id"]), layer["major"]
    ground = (
        "và cũng là chuyện của cả chặng"
        if major["palace_id"] == minor.id
        else f"trên nền chặng {major['start_age']}–{major['end_age']} tuổi nghiêng về "
        f"{places[major['palace_id']]}"
    )
    easy, hard = where["Lộc"], where["Kỵ"]
    both = (
        f"Chỗ vừa mở vừa vướng là {places[easy.id]}."
        if easy is hard
        else f"Dễ thở nhất ở {places[easy.id]}; cần canh nhất ở {places[hard.id]}."
    )
    return {
        "title": title,
        "text": f"Năm {layer['can_chi']}, chuyện chính của bạn là {places[minor.id]}, {ground}. "
        f"{both}",
    }


def _limits(age: int) -> str | None:
    if age < _YOUNG:
        return (
            "Người xem còn nhỏ: phần nói về nghề hãy hiểu là chuyện học, phần tiền là nếp tiêu "
            "tiền, phần hai người là chuyện bạn bè."
        )
    if age >= _OLD:
        return (
            "Ở tuổi này, phần nói về nghề hãy hiểu là những việc bạn còn muốn làm và muốn truyền "
            "lại."
        )
    return None


def year_reading(
    chart: Mapping[str, Any], layer: Mapping[str, Any], months: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """layer is the period of the year for this chart. months are its lunar months with the index of
    the palace each stands in."""
    facts, told = Facts(chart), book("nam")
    landed: dict[str, list[Mapping[str, str]]] = {}
    for item in layer["hoa"]:
        landed.setdefault(item["palace_id"], []).append(item)
    hoa = {ident: [item["type"] for item in items] for ident, items in landed.items()}
    where = {item["type"]: facts.palace(item["palace_id"]) for item in layer["hoa"]}

    major, minor = layer["major"], facts.palace(layer["minor"]["palace_id"])
    ground = facts.palace(major["palace_id"])
    ten, one = told["muoi_nam"][ground.id], told["nam"][minor.id]
    source, ruling, _ = _stars(facts, ground)
    points = []
    seat, stars, note = _stars(facts, minor)
    for star in stars:
        tone = _light(seat, star)
        points.append(
            _point(
                f"sao.{slug(star)}.{tone}",
                tone,
                f"Tiểu hạn đứng ở cung {minor.name}. {facts.text(f'{seat.id}.sao.{slug(star)}')}. "
                f"{note}".strip(),
                told["sao"][slug(star)][tone],
            )
        )
    points += _meets(facts, layer, minor, hoa)
    return {
        "version": YEAR_VERSION,
        "origin": "template",
        "year": layer["year"],
        "headline": _headline(facts, layer, where, one["ten"]),
        "decade": {
            "palace": ground.id,
            "name": ground.name,
            "start_age": major["start_age"],
            "end_age": major["end_age"],
            "title": ten["ten"],
            "text": ten["loi"],
            "stars": [told["sao_muoi_nam"][slug(star)][_light(source, star)] for star in ruling],
            "tip": ten["nen"],
            "watch": ten["giu"],
        },
        "main": {
            "palace": minor.id,
            "name": minor.name,
            "title": one["ten"],
            "text": one["loi"],
            "example": one["canh"],
            "tip": one["nen"],
            "watch": one["giu"],
        },
        "points": points,
        "palaces": [
            {
                "id": palace.id,
                "name": palace.name,
                "branch": BRANCHES[palace.branch],
                "tone": _tone(hoa.get(palace.id, ())),
                "about": told["noi"][palace.id],
                "natal": _natal(facts, palace),
                "lines": _lines(layer, palace.id, landed.get(palace.id, ())),
            }
            # In the order the palaces are named, Mệnh first.
            for palace in (facts.palace(ident) for ident in told["noi"])
        ],
        "months": [
            _month(
                facts.palaces[month["seat"] % 12],
                month,
                hoa.get(facts.palaces[month["seat"] % 12].id, ()),
            )
            for month in months
        ],
        "limits": _limits(layer["age"]),
    }


def _month(palace: Palace, month: Mapping[str, Any], kinds: Sequence[str]) -> dict[str, Any]:
    told = book("nam")
    more = [told["thang_hoa"][slug(kind)] for kind in _HOA if kind in kinds]
    return {
        "month": month["month"],
        "leap": month["leap"],
        "from": month["from"],
        "to": month["to"],
        "palace": palace.id,
        "name": palace.name,
        "tone": _tone(kinds),
        "text": " ".join((told["thang"][palace.id], *more)),
    }


__all__ = ["YEAR_VERSION", "year_reading"]
