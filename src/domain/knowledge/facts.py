"""Named facts of one chart.

Every statement shown to a reader points at IDs from here, so an ID must be readable, stable and
checkable against the chart by a program. The index also answers what conditions ask: where a
star sits, how two palaces relate and how bright a star is.

A key missing from the chart means "not known", never "absent". That lets the same code judge a
bare frame of major stars.
"""

import unicodedata
from collections.abc import ItemsView, Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from src.domain import tuvi_rules as rules
from src.domain.lunar import BRANCHES, STEMS

MAJORS = tuple(name for name, _ in (*rules.TU_VI_GROUP, *rules.THIEN_PHU_GROUP))
LEVEL_TEXT = {
    "Miếu": "miếu địa",
    "Vượng": "vượng địa",
    "Đắc": "đắc địa",
    "Bình": "bình hòa",
    "Hãm": "hãm địa",
}
# Two stars whose names differ only in the tone mark.
_SLUGS = {"Quan Phủ": "quan_phu_bac_si"}


def slug(name: str) -> str:
    if name in _SLUGS:
        return _SLUGS[name]
    plain = unicodedata.normalize("NFD", name.replace("Đ", "D").replace("đ", "d"))
    return "".join(ch for ch in plain if not unicodedata.combining(ch)).lower().replace(" ", "_")


def related(here: int, there: int, relation: str) -> bool:
    """Whether two palaces, given as branch indexes, stand in one relation."""
    gap = (there - here) % 12
    if relation == "pair":
        return (here + there) % 12 == 1
    return gap in {"here": (0,), "trine": (4, 8), "opposite": (6,), "flank": (1, 11)}[relation]


@dataclass(frozen=True)
class Star:
    level: str | None
    major: bool


@dataclass(frozen=True)
class Palace:
    id: str
    name: str
    branch: int
    stars: Mapping[str, Star]
    # Tuần and Triệt only. None when the facts do not say.
    markers: frozenset[str] | None
    stage: str | None

    @property
    def majors(self) -> list[str]:
        return [name for name, star in self.stars.items() if star.major]


# Relation, its part of a fact ID and its words. The order is the order of the facts.
RELATIONS = (
    ("trine", "tam_hop", "tam hợp với"),
    ("opposite", "xung_chieu", "xung chiếu"),
    ("pair", "nhi_hop", "nhị hợp với"),
    ("flank", "giap", "nằm cạnh"),
)


class Facts:
    def __init__(self, chart: Mapping[str, Any]) -> None:
        self.chart = chart
        palaces: list[Palace] = []
        self.hoa: dict[str, Palace] = {}
        # The star that carries each transformation.
        self.carrier: dict[str, str] = {}
        self.body: Palace | None = None
        for branch, item in enumerate(chart["palaces"]):
            markers = item.get("markers")
            palace = Palace(
                item["id"],
                item["name"],
                branch,
                {
                    star["name"]: Star(star["brightness"], star["kind"] == "major")
                    for star in item["stars"]
                },
                None if markers is None else frozenset(markers) & {"Tuần", "Triệt"},
                item.get("life_stage"),
            )
            palaces.append(palace)
            for star in item["stars"]:
                if star.get("hoa"):
                    self.hoa[star["hoa"]] = palace
                    self.carrier[star["hoa"]] = star["name"]
            if item.get("body"):
                self.body = palace
        self.palaces = tuple(palaces)
        self.where = {name: palace for palace in palaces for name in palace.stars}
        self._by_id = {palace.id: palace for palace in palaces}
        heaven, basis = chart.get("heaven", {}), chart.get("basis", {})
        self.stem, self.year = heaven.get("can_chi", " ").split(" ")
        self.sex: str | None = basis.get("sex")
        # Every nạp âm name ends with its element.
        self.element: str = heaven.get("nap_am", "").rpartition(" ")[2]
        self.cuc: str = heaven.get("cuc", "")
        self.menh_cuc: str = heaven.get("menh_cuc", "")

    def palace(self, ident: str) -> Palace:
        """A palace by ID. "than" is the palace that holds Thân."""
        if ident == "than" and self.body:
            return self.body
        return self._by_id[ident]

    def opposite(self, ident: str) -> Palace:
        return self.palaces[(self.palace(ident).branch + 6) % 12]

    def link(self, here: Palace, there: Palace) -> str:
        """ID of the closest relation between two different palaces."""
        for relation, part, _ in RELATIONS:
            if related(here.branch, there.branch, relation):
                return f"{here.id}.{part}.{there.id}"
        raise ValueError("Palaces without a relation")

    @cached_property
    def _texts(self) -> dict[str, str]:
        texts: dict[str, str] = {}
        if self.stem:
            texts |= {
                "tuoi.can": f"Tuổi {self.stem}",
                "tuoi.chi": f"Tuổi {self.year}",
                "ban_menh": f"Bản mệnh thuộc {self.element}",
                "cuc": self.cuc,
                "menh_cuc": self.menh_cuc,
            }
        if self.sex:
            texts["gioi_tinh"] = "Nam" if self.sex == "male" else "Nữ"
        if self.body:
            texts["than_cu"] = f"Cung Thân đóng ở {self.body.name}"
        for palace in self.palaces:
            here, name = palace.id, palace.name
            texts[f"{here}.chi"] = f"Cung {name} ở {BRANCHES[palace.branch]}"
            majors = ", ".join(palace.majors)
            texts[f"{here}.chinh_tinh"] = (
                f"Chính tinh ở cung {name}: {majors}"
                if majors
                else f"Cung {name} không có chính tinh"
            )
            for star, item in palace.stars.items():
                level = f", {LEVEL_TEXT[item.level]}" if item.level else ""
                texts[f"{here}.sao.{slug(star)}"] = f"{star} tọa thủ cung {name}{level}"
            if palace.markers is not None:
                for marker in ("Tuần", "Triệt"):
                    verb = "có" if marker in palace.markers else "không có"
                    texts[f"{here}.{slug(marker)}"] = f"Cung {name} {verb} {marker} án ngữ"
            if palace.stage:
                texts[f"{here}.trang_sinh"] = f"Cung {name} ở {palace.stage} của vòng Tràng Sinh"
            for relation, part, words in RELATIONS:
                for there in self.palaces:
                    if related(palace.branch, there.branch, relation):
                        texts[f"{here}.{part}.{there.id}"] = (
                            f"Cung {there.name} {words} cung {name}"
                        )
        for item in self.chart.get("tu_hoa", {}).get("natal", ()):
            palace = self.hoa[item["type"]]
            texts[f"{palace.id}.hoa.{slug(item['type'])}"] = (
                f"Hóa {item['type']} ở cung {palace.name}, theo {item['star']}"
            )
        return texts

    def items(self) -> ItemsView[str, str]:
        return self._texts.items()

    def text(self, ident: str) -> str:
        return self._texts[ident]

    def __contains__(self, ident: object) -> bool:
        return ident in self._texts


def frame(menh: int, tu_vi: int) -> Facts:
    """Palaces and major stars only. The 144 frames cover every chart."""
    seats = [(name, (tu_vi + gap) % 12) for name, gap in rules.TU_VI_GROUP]
    seats += [(name, (4 - tu_vi + gap) % 12) for name, gap in rules.THIEN_PHU_GROUP]
    return Facts(
        {
            "palaces": [
                {
                    "id": rules.PALACES[(branch - menh) % 12][0],
                    "name": rules.PALACES[(branch - menh) % 12][1],
                    "stars": [
                        {
                            "name": name,
                            "kind": "major",
                            "brightness": rules.BRIGHTNESS_NAMES[rules.BRIGHTNESS[name][branch]],
                        }
                        for name, seat in seats
                        if seat == branch
                    ],
                }
                for branch in range(12)
            ]
        }
    )


__all__ = ["BRANCHES", "MAJORS", "STEMS", "Facts", "Palace", "Star", "frame", "related", "slug"]
