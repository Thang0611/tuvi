"""What a seasoned reader would say about one palace of one chart.

The texts are the project's own words in the TOML files next to this module. Each carries the
condition it needs: a star and its light, a transformation, a marker, two stars together. This
module only matches conditions, so the same chart always gives the same points.

`basis` says what stands behind a point: a book of the library agrees with it, or only general
knowledge. Readers see neither a book nor this grade, only how far a palace is covered.
"""

import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any, Literal

from src.domain.knowledge.facts import Facts, Palace, related, slug

POINTS_VERSION = "luan-diem-2"
# The palaces with a file of their own.
DEEP = ("menh", "phu_the", "tai_bach", "quan_loc", "tat_ach")
# Palaces where the library itself tells how two major stars share the seat.
_PAIRS_TOLD = ("phu_the", "tai_bach", "quan_loc")
BOOK, GENERAL = "sach", "kinh_nghiem"

Tone = Literal["sang", "toi"]
Role = Literal["lead", "pair", "hoa", "marker", "group", "link"]

_BRIGHT = frozenset({"Miếu", "Vượng", "Đắc"})
# The order in which two major stars of one palace are named in ghep.toml.
_ORDER = (
    "Tử Vi",
    "Liêm Trinh",
    "Vũ Khúc",
    "Thiên Đồng",
    "Thái Dương",
    "Thiên Cơ",
    "Thiên Phủ",
    "Thái Âm",
    "Tham Lang",
    "Cự Môn",
    "Thiên Tướng",
    "Thiên Lương",
    "Thất Sát",
    "Phá Quân",
)
_KINDS = {
    "tru": ("Tử Vi", "Thiên Phủ", "Vũ Khúc", "Thiên Tướng", "Liêm Trinh"),
    "dong": ("Thất Sát", "Phá Quân", "Tham Lang"),
    "tinh": ("Thiên Cơ", "Thái Âm", "Thiên Đồng", "Thiên Lương"),
    "sang": ("Thái Dương", "Cự Môn"),
}
_HOA = (("Kỵ", "toi"), ("Lộc", "sang"), ("Quyền", "sang"), ("Khoa", "sang"))
# Minor stars that say one thing together. The order is the order of weight.
_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("kinh_duong", ("Kình Dương",)),
    ("da_la", ("Đà La",)),
    ("khong_kiep", ("Địa Không", "Địa Kiếp")),
    ("hoa_linh", ("Hỏa Tinh", "Linh Tinh")),
    ("giai_than", ("Thiên Giải", "Địa Giải", "Giải Thần")),
    ("ta_huu", ("Tả Phù", "Hữu Bật")),
    ("khoi_viet", ("Thiên Khôi", "Thiên Việt")),
    ("xuong_khuc", ("Văn Xương", "Văn Khúc")),
    ("loc_ton", ("Lộc Tồn",)),
    ("thien_ma", ("Thiên Mã",)),
    ("dao_hong", ("Đào Hoa", "Hồng Loan")),
    ("thien_hinh", ("Thiên Hình",)),
    ("co_qua", ("Cô Thần", "Quả Tú")),
    ("tang_ho", ("Tang Môn", "Bạch Hổ")),
    ("khoc_hu", ("Thiên Khốc", "Thiên Hư")),
    ("song_hao", ("Đại Hao", "Tiểu Hao")),
    ("quang_quy", ("Ân Quang", "Thiên Quý")),
    ("thien_rieu", ("Thiên Riêu",)),
    ("long_phuong", ("Long Trì", "Phượng Các")),
    ("thai_tue", ("Thái Tuế",)),
    ("phuc_binh", ("Phục Binh",)),
)
# Groups that reach a palace from its trine and the palace across.
_REACHING = ("ta_huu", "khoi_viet", "xuong_khuc", "loc_ton", "kinh_duong", "khong_kiep")
# What the palace asks, met by the person that Mệnh tells of.
_MEETS = {
    "menh": "Bạn lúc ở nhà và bạn khi ra ngoài",
    "phu_the": "Tính bạn và người đi cùng",
    "tai_bach": "Tính bạn và đồng tiền",
    "quan_loc": "Con người bạn và việc bạn làm",
    "tat_ach": "Tính bạn và sức chịu của bạn",
}
# What Mệnh makes together with its trine and the palace across: every star named here is there.
_FRAMES: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("the_sat_pha_tham", ("Thất Sát", "Phá Quân", "Tham Lang"), ()),
    ("the_tu_phu_vu_tuong", ("Tử Vi", "Thiên Phủ"), ("Vũ Khúc", "Thiên Tướng")),
    ("the_co_nguyet_dong_luong", ("Thiên Cơ", "Thái Âm", "Thiên Đồng", "Thiên Lương"), ()),
    ("the_cu_nhat", ("Cự Môn", "Thái Dương"), ()),
)
_STAGES = {"Đế Vượng": "vong_ben", "Tràng Sinh": "vong_ben", "Dưỡng": "vong_dai"}


@dataclass(frozen=True)
class Point:
    key: str
    title: str
    tone: Tone
    role: Role
    text: str
    facts: tuple[str, ...]
    basis: str
    why: str = ""
    when: str = ""
    scene: str = ""
    tip: str = ""


@dataclass(frozen=True)
class Reading:
    palace: Palace
    question: str
    about: str
    points: tuple[Point, ...]

    @property
    def coverage(self) -> str:
        """ready: a book agrees with what the palace mainly says."""
        if not self.points:
            return "insufficient"
        main = [point for point in self.points if point.role in {"lead", "pair"}]
        settled = [point for point in main or self.points if point.basis == BOOK]
        return "ready" if settled and self.palace.id in DEEP else "partial"


@cache
def _book(name: str) -> dict[str, Any]:
    with Path(__file__).with_name(f"{name}.toml").open("rb") as file:
        return tomllib.load(file)


def _tone(palace: Palace, star: str) -> Tone:
    return "sang" if palace.stars[star].level in _BRIGHT else "toi"


def _seat(palace: Palace, star: str) -> str:
    return f"{palace.id}.sao.{slug(star)}"


def kind(star: str) -> str:
    return next(name for name, stars in _KINDS.items() if star in stars)


def majors(palace: Palace) -> list[str]:
    return sorted(palace.majors, key=_ORDER.index)


def nature(star: str) -> str:
    return str(_book("chinh_tinh")[slug(star)]["net"])


def _deep(
    here: str, key: str, tone: str, role: Role, facts: tuple[str, ...], note: str = ""
) -> Point | None:
    """A point of a palace that has its own file, or None when nobody wrote it."""
    found = _book(here).get(key, {}).get(tone)
    if found is None:
        return None
    return Point(
        f"{here}.{key}.{tone}",
        found["ten"],
        "sang" if tone == "sang" else "toi",
        role,
        found["nhan"],
        facts,
        found["can_cu"],
        f"{found['vi']} {note}".strip(),
        found["khi"],
        found["canh"],
        found["meo"],
    )


def _major(here: str, palace: Palace, star: str, more: tuple[str, ...], note: str) -> Point:
    """palace is where the star sits: the palace read, or the one across from it."""
    tone, facts = _tone(palace, star), (_seat(palace, star), *more)
    if here in DEEP:
        point = _deep(here, slug(star), tone, "lead", facts, note)
        assert point is not None
        return point
    told = _book("chinh_tinh")[slug(star)]
    light = "sáng" if tone == "sang" else "kém sáng"
    why = f"{star} {light}: {told['net']}. {note}".strip()
    return Point(
        f"{here}.{slug(star)}.{tone}",
        told[here]["ten"],
        tone,
        "lead",
        told[here][tone],
        facts,
        GENERAL,
        why,
    )


def _leads(facts: Facts, palace: Palace) -> Iterator[Point]:
    here, source, note = palace.id, palace, ""
    more: tuple[str, ...] = ()
    if not palace.majors:
        source = facts.opposite(here)
        across = f"{here}.xung_chieu.{source.id}"
        yield from _overlay(here, "vo_chinh_dieu", "marker", (f"{here}.chinh_tinh",))
        more = (across,)
        note = f"Cung này không có chính tinh nên đọc theo sao ở cung {source.name} chiếu sang."
    stars = majors(source)
    if len(stars) == 2 and here in DEEP:
        pair = _book("ghep")[here]["-".join(slug(star) for star in stars)]
        yield Point(
            f"{here}.{slug(stars[0])}-{slug(stars[1])}",
            pair["ten"],
            "sang" if all(_tone(source, star) == "sang" for star in stars) else "toi",
            "pair",
            pair["loi"],
            (*(_seat(source, star) for star in stars), *more),
            BOOK if here in _PAIRS_TOLD else GENERAL,
            f"{stars[0]}: {nature(stars[0])}. {stars[1]}: {nature(stars[1])}. {note}".strip(),
        )
    for star in stars:
        yield _major(here, source, star, more, note)


def _overlay(here: str, key: str, role: Role, facts: tuple[str, ...]) -> Iterator[Point]:
    if here in DEEP:
        for light in ("sang", "toi"):
            point = _deep(here, key, light, role, facts)
            if point:
                yield point
        return
    told = _book("lien")[key]
    tone: Tone = "sang" if key in {"hoa_loc", "hoa_quyen", "hoa_khoa"} else "toi"
    yield Point(f"{here}.{key}", told["ten"], tone, role, told[here], facts, GENERAL)


def _overlays(facts: Facts, palace: Palace) -> Iterator[Point]:
    here = palace.id
    for name, _ in _HOA:
        if facts.hoa.get(name) is palace:
            carrier = _seat(palace, facts.carrier[name])
            named = f"{here}.hoa.{slug(name)}"
            yield from _overlay(
                here, f"hoa_{slug(name)}", "hoa", tuple(i for i in (named, carrier) if i in facts)
            )
    for marker in ("Tuần", "Triệt"):
        if palace.markers and marker in palace.markers:
            yield from _overlay(here, slug(marker), "marker", (f"{here}.{slug(marker)}",))


def _groups(facts: Facts, palace: Palace) -> Iterator[Point]:
    here = palace.id
    for key, stars in _GROUPS:
        seated = [star for star in stars if star in palace.stars]
        if seated:
            point = _group(here, palace, key, seated)
            if point:
                yield point
    stage = _STAGES.get(palace.stage or "")
    if stage:
        told = _deep(
            here,
            stage,
            "sang" if stage == "vong_ben" else "toi",
            "group",
            (f"{here}.trang_sinh",),
        )
        if told:
            yield told


def _group(here: str, palace: Palace, key: str, seated: list[str]) -> Point | None:
    """A text is written for one light, or for both when there is only one of it. It names the stars
    that are really there, and of two with a different light the brighter."""
    told = _book(here).get(key, {})
    bright = [star for star in seated if _tone(palace, star) == "sang"]
    if len(told) == 2:
        seated = bright or seated
    tone = "sang" if bright and "sang" in told or "toi" not in told else "toi"
    point = _deep(here, key, tone, "group", tuple(_seat(palace, star) for star in seated))
    names = " và ".join(filter(None, (", ".join(seated[:-1]), seated[-1])))
    return point and replace(point, why=point.why.replace("{sao}", names))


def _reaching(facts: Facts, palace: Palace, told: set[str]) -> Iterator[Point]:
    """Groups that do not sit here but shine in from the trine or from across."""
    here = palace.id
    for key, stars in _GROUPS:
        if key not in _REACHING or key in told:
            continue
        for star in stars:
            source = facts.where.get(star)
            if source is None or not any(
                related(palace.branch, source.branch, relation)
                for relation in ("trine", "opposite")
            ):
                continue
            point = _group(here, source, key, [star])
            if point:
                yield replace(
                    point,
                    key=f"{point.key}.chieu",
                    facts=(*point.facts, facts.link(palace, source)),
                    why=f"{point.why} {star} không đóng ở đây mà chiếu về từ cung {source.name}, "
                    "nên nét này có mà nhẹ hơn.",
                )
                break


def _link(facts: Facts, palace: Palace) -> Iterator[Point]:
    """How the person, told by Mệnh, meets what this palace asks."""
    here, menh = palace.id, facts.palace("menh")
    if here == "menh":
        yield from _whole(facts, palace)
        there = facts.opposite("menh")
        if not menh.majors or not there.majors:
            return  # One of them borrows the other's stars: nothing to compare.
        own, name = menh, "cung Thiên Di"
    else:
        own = menh if menh.majors else facts.opposite("menh")
        there = palace if palace.majors else facts.opposite(here)
        name = "cung này"
    mine, theirs = majors(own)[0], majors(there)[0]
    yield Point(
        f"{here}.noi.{kind(mine)}-{kind(theirs)}",
        _MEETS[here],
        "sang",
        "link",
        _book("noi")[here][kind(mine)][kind(theirs)],
        (_seat(own, mine), _seat(there, theirs)),
        GENERAL,
        f"Mệnh của bạn có nét {nature(mine)}, còn {name} có nét {nature(theirs)}.",
    )
    if here == "tat_ach":
        phuc = facts.palace("phuc_duc")
        for star in majors(phuc)[:1]:
            tone = _tone(phuc, star)
            yield Point(
                f"{here}.phuc_duc.{slug(star)}.{tone}",
                "Nơi bạn lấy lại sức",
                tone,
                "link",
                _book("chinh_tinh")[slug(star)]["phuc_duc"][tone],
                (_seat(phuc, star),),
                BOOK,
                "Phúc Đức là chỗ dựa bên trong. Cung ấy tốt thì chuyện khó ở đây nhẹ đi.",
            )


def _whole(facts: Facts, menh: Palace) -> Iterator[Point]:
    """Mệnh only: where the second half of the person leans, and what the four palaces make."""
    if facts.body:
        point = _deep("menh", f"than_{facts.body.id}", "sang", "link", ("than_cu",))
        if point:
            yield point
    around = {
        star: palace
        for palace in facts.palaces
        if any(related(menh.branch, palace.branch, way) for way in ("here", "trine", "opposite"))
        for star in palace.majors
    }
    for key, needed, either in _FRAMES:
        also = [star for star in either if star in around]
        if all(star in around for star in needed) and (also or not either):
            named = [*needed, *also]
            point = _deep(
                "menh", key, "sang", "link", tuple(_seat(around[star], star) for star in named)
            )
            if point:
                yield point


def read(facts: Facts, here: str) -> Reading:
    """Every point the chart satisfies for one palace, the main ones first."""
    palace = facts.palace(here)
    about = _book("cung")[palace.id]
    points = [*_leads(facts, palace), *_overlays(facts, palace)]
    if palace.id in DEEP:
        groups = list(_groups(facts, palace))
        points += groups
        if len(groups) < 2:
            told = {point.key.split(".")[1] for point in points}
            points += list(_reaching(facts, palace, told))[: 2 - len(groups)]
        points += _link(facts, palace)
    return Reading(palace, about["hoi"], about["nghia"], tuple(points))


def book(name: str) -> Mapping[str, Any]:
    """The raw texts, for the checks of their wording."""
    return _book(name)


__all__ = [
    "BOOK",
    "DEEP",
    "GENERAL",
    "POINTS_VERSION",
    "Point",
    "Reading",
    "book",
    "kind",
    "majors",
    "nature",
    "read",
]
