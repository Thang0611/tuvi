"""What the four pillars say to their owner, in everyday words.

It reads the day stem, the month of birth against it, which elements have many signs and which have
none, and the Thập Thần of the current ten years and of the viewed year. It never says whether the
day stem is strong or weak and names no useful element: no set of rules for that is approved
(register B14). Texts are the project's own in tu_tru.toml.
"""

from collections.abc import Mapping
from typing import Any

from src.domain.knowledge.facts import slug
from src.domain.points import book
from src.domain.tuvi_rules import GENERATES, OVERCOMES

PILLARS_VERSION = "tu-tru-1"

_GROUPS = {
    "ty_kiep": "trùng với hành của bạn",
    "an": "là hành sinh ra bạn",
    "thuc_thuong": "là hành do bạn sinh ra",
    "tai": "là hành bạn khắc được",
    "quan_sat": "là hành khắc bạn",
}
_TOLD = frozenset(
    {"luc_hop", "luc_xung", "luc_hai", "tuong_hinh", "tu_hinh"}
    | {"thien_can_ngu_hop", "thien_can_tuong_xung"}
)


def group_of(me: str, other: str) -> str:
    """Which of the five groups of Thập Thần an element is for the element of the day stem."""
    if me == other:
        return "ty_kiep"
    if GENERATES[me] == other:
        return "thuc_thuong"
    if OVERCOMES[me] == other:
        return "tai"
    return "quan_sat" if OVERCOMES[other] == me else "an"


def _part(ident: str, told: Mapping[str, str], why: str) -> dict[str, Any]:
    return {
        "id": ident,
        "title": told["ten"],
        "text": told["loi"],
        "example": told.get("canh"),
        "tip": told["nen"],
        "watch": told.get("giu"),
        "why": why,
    }


def _ties(relations: list[dict[str, Any]]) -> list[dict[str, str]]:
    """What the bonds between pillars mean, for bonds of two pillars. Three-sided ones stay a fact."""
    told, found = book("tu_tru"), []
    for item in relations:
        key = slug(item["kind"])
        if key not in _TOLD or len(item["pillars"]) != 2:
            continue
        first, second = item["pillars"]
        natal = second != "annual"
        words = told["quan_he" if natal else "quan_he_nam"][key]
        parts = told["tru"]
        found.append(
            {
                "mark": f"{item['kind']}: {' – '.join(item['names'])}",
                "text": words.format(a=parts[first], b=parts[second])
                if natal
                else words.format(b=parts[first]),
            }
        )
    return found


def pillars_reading(found: Mapping[str, Any]) -> dict[str, Any]:
    """found is the answer of the tool bat-tu before this part is added."""
    told, master = book("tu_tru"), found["day_master"]
    me = master["element"]
    month = next(pillar for pillar in found["pillars"] if pillar["key"] == "month")
    season = group_of(me, month["branch_element"])
    counts = {item["element"]: item["visible"] + item["hidden"] for item in found["elements"]}
    # The day stem is the person, so it does not count as a sign of the person's own kind.
    others = {name: count - (name == me) for name, count in counts.items()}
    top = max(others.values())
    parts = [
        _part(
            f"chu.{slug(master['stem'])}",
            told["chu"][slug(master["stem"])],
            f"Nhật Chủ, tức Can của trụ ngày, là {master['stem']} {me} ({master['polarity']}).",
        ),
        _part(
            f"thang.{season}",
            told["thang"][season],
            f"Chi tháng sinh là {month['branch']}, hành {month['branch_element']}, "
            f"{_GROUPS[season]}.",
        ),
    ]
    leading = [name for name, count in others.items() if count == top]
    for name in leading[:2]:
        group = group_of(me, name)
        parts.append(
            _part(
                f"nhieu.{group}",
                told["nhieu"][group],
                f"Hành {name} có {top} chữ, nhiều nhất, không kể Nhật Chủ. Hành này "
                f"{_GROUPS[group]}.",
            )
        )
    missing = [name for name, count in others.items() if count == 0]
    for name in missing:
        group = group_of(me, name)
        parts.append(
            _part(
                f"thieu.{group}",
                told["thieu"][group],
                f"Không có chữ nào thuộc hành {name}, kể cả tàng can"
                f"{', ngoài chính Nhật Chủ' if name == me else ''}. Hành này "
                f"{_GROUPS[group]}.",
            )
        )
    if not missing:
        parts.append(_part("thieu.du", told["thieu"]["du"], "Hành nào cũng có ít nhất một chữ."))
    now = next((one for one in found["luck"]["pillars"] if one["current"]), None)
    annual = found["annual"]
    return {
        "version": PILLARS_VERSION,
        "origin": "template",
        "parts": parts,
        "ties": _ties(found["relations"]),
        "decade": now
        and {
            **_part(
                f"van.{slug(now['ten_god'])}",
                told["van"][slug(now["ten_god"])],
                f"Đại vận {now['stem']} {now['branch']}: Can {now['stem']} là {now['ten_god']} của "
                "Nhật Chủ.",
            ),
            "from_year": now["from_year"],
            "to_year": now["to_year"],
        },
        "year": annual
        and {
            **_part(
                f"nam.{slug(annual['ten_god'])}",
                told["nam"][slug(annual["ten_god"])],
                f"Năm {annual['year']} là {annual['stem']} {annual['branch']}: Can "
                f"{annual['stem']} là {annual['ten_god']} của Nhật Chủ.",
            ),
            "year": annual["year"],
            "ties": _ties(annual["relations"]),
        },
    }


__all__ = ["PILLARS_VERSION", "group_of", "pillars_reading"]
