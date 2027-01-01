"""S15 and S17: what two charts have in common, as facts. No judgement and no score.

Every table used here already has a row in docs/tuvi/knowledge-register.md (K04, B05, B06). Which
palaces are read for which of the eleven subjects is a choice of this project, row P01, unverified.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Final

from src.domain.bat_tu_rules import (
    CLASHES,
    HARMS,
    PUNISHMENTS,
    SELF_PUNISHMENTS,
    SIX_COMBINES,
    STEM_CLASHES,
    STEM_COMBINES,
    TRINES,
    nap_am,
)
from src.domain.lunar import BRANCHES, STEMS
from src.domain.tuvi_rules import GENERATES, OVERCOMES

# P01. The eleven subjects of FR-45 and the palaces read for each. "than" is the palace that holds
# Thân. The last subject depends on the context of the circle.
TOPICS: Final[dict[str, tuple[str, ...]]] = {
    "luc_hut": ("phu_the",),
    "bat_dong": ("thien_di",),
    "hoa_giai": ("phuc_duc",),
    "vai_tro": ("menh",),
    "thoi_diem": ("than",),
    "gan_bo": ("huynh_de",),
    "hop_tac": ("quan_loc", "tai_bach"),
    "song_chung": ("dien_trach",),
    "ap_luc": ("tat_ach",),
    "giao_tiep": ("no_boc",),
    "boi_canh": (),
}
CONTEXT_PALACES: Final[dict[str, tuple[str, ...]]] = {
    "tinh_yeu": ("phu_the", "phuc_duc"),
    "doi_tac": ("tai_bach",),
    "quan_ly": ("quan_loc",),
    "dong_nghiep": ("no_boc", "quan_loc"),
    "gia_dinh": ("phu_mau", "tu_tuc", "huynh_de"),
    "ban_be": ("no_boc",),
}


@dataclass(frozen=True)
class Person:
    """One seat: stem and branch of the lunar year of birth and the palaces that may be shown."""

    seat: int
    stem: int
    branch: int
    palaces: tuple[dict[str, Any], ...]


def _among(table: Sequence[tuple[int, ...]], a: int, b: int) -> bool:
    return a != b and any(a in group and b in group for group in table)


def _stems(a: int, b: int) -> list[str]:
    found = (
        ("cung_can", a == b),
        ("can_hop", _among(STEM_COMBINES, a, b)),
        ("can_xung", _among(STEM_CLASHES, a, b)),
    )
    return [code for code, holds in found if holds]


def _branches(a: int, b: int) -> list[str]:
    found = (
        ("cung_chi", a == b),
        ("luc_hop", _among(SIX_COMBINES, a, b)),
        ("tam_hop", _among([group for group, _ in TRINES], a, b)),
        ("luc_xung", _among(CLASHES, a, b)),
        ("luc_hai", _among(HARMS, a, b)),
        ("tuong_hinh", _among(PUNISHMENTS, a, b)),
        ("tu_hinh", a == b and a in SELF_PUNISHMENTS),
    )
    return [code for code, holds in found if holds]


def _elements(a: Person, b: Person) -> dict[str, Any]:
    (name_a, first), (name_b, second) = nap_am(a.stem, a.branch), nap_am(b.stem, b.branch)
    kind, by = "hoa", None
    if first != second:
        # Of two different elements one always generates or overcomes the other.
        if OVERCOMES[first] == second or OVERCOMES[second] == first:
            kind, by = "khac", "a" if OVERCOMES[first] == second else "b"
        else:
            kind, by = "sinh", "a" if GENERATES[first] == second else "b"
    return {
        "a": {"name": name_a, "element": first},
        "b": {"name": name_b, "element": second},
        "kind": kind,
        "by": by,
    }


def _palaces(person: Person, wanted: tuple[str, ...]) -> list[dict[str, Any]]:
    found = [
        palace
        for ident in wanted
        for palace in person.palaces
        if (palace["body"] if ident == "than" else palace["id"] == ident)
    ]
    return [{key: palace[key] for key in ("name", "branch", "body", "stars")} for palace in found]


def _pair(a: Person, b: Person, context: str) -> dict[str, Any]:
    topics = []
    for ident, palaces in TOPICS.items():
        wanted = palaces or CONTEXT_PALACES[context]
        topics.append({"id": ident, "a": _palaces(a, wanted), "b": _palaces(b, wanted)})
    return {
        "a": a.seat,
        "b": b.seat,
        "stem": {"a": STEMS[a.stem], "b": STEMS[b.stem], "relations": _stems(a.stem, b.stem)},
        "branch": {
            "a": BRANCHES[a.branch],
            "b": BRANCHES[b.branch],
            "relations": _branches(a.branch, b.branch),
        },
        "element": _elements(a, b),
        "topics": topics,
    }


def pairs(people: Sequence[Person], context: str) -> list[dict[str, Any]]:
    """Every unordered pair once. A is always the lower seat."""
    return [_pair(a, b, context) for a, b in combinations(sorted(people, key=lambda p: p.seat), 2)]
