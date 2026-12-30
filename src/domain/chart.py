"""S03 synthetic fixture for local/test only. No approved D03/D04 rules."""

from copy import deepcopy
from typing import Any, Literal

from src.domain.calendar import CALENDAR_VERSION

RULES_VERSION = "fixture-s03-v1"

# Calculation fields from contracts/examples/preview-solar.json.
_BIRTH = {
    "calendar": "solar",
    "date": "2023-01-22",
    "is_leap_month": False,
    "zone": "Asia/Ho_Chi_Minh",
    "sex": "female",
    "time": {"kind": "exact", "local": "01:00"},
    "target_year": 2027,
    "system": "tuvi",
}


_BRANCHES = "Tý Sửu Dần Mão Thìn Tỵ Ngọ Mùi Thân Dậu Tuất Hợi".split()


def relations(positions: dict[str, str]) -> dict[str, tuple[list[str], str]]:
    """For each palace ID, return its two trine peers and the opposite palace."""
    if positions.keys() != set(_BRANCHES) or len(set(positions.values())) != 12:
        raise ValueError("Expected one distinct palace per branch")
    ring = [positions[branch] for branch in _BRANCHES]
    return {
        ident: ([ring[(i + 4) % 12], ring[(i + 8) % 12]], ring[(i + 6) % 12])
        for i, ident in enumerate(ring)
    }


def _star(name: str, kind: Literal["major", "minor", "transit"], brightness: str) -> dict[str, str]:
    return {"name": name, "kind": kind, "brightness": brightness}


def _palace(
    code: str,
    name: str,
    branch: str,
    stars: list[dict[str, str]],
    markers: list[str],
    *,
    body: bool = False,
) -> dict[str, Any]:
    return {
        "id": code,
        "name": name,
        "branch": branch,
        "body": body,
        "stars": stars,
        "markers": markers,
    }


# Illustrative labels and positions for UI/QA only. No school, effective date or
# verified chart. Neither the birth fields nor a clock determine these positions.
_NATAL = (
    _palace(
        "menh",
        "Mệnh",
        "Tý",
        [_star("Tử Vi", "major", "Miếu"), _star("Văn Xương", "minor", "Đắc")],
        ["Tràng Sinh", "Hóa Khoa"],
    ),
    _palace(
        "phu_mau",
        "Phụ Mẫu",
        "Sửu",
        [_star("Thiên Cơ", "major", "Vượng"), _star("Thái Âm", "major", "Đắc")],
        ["Tuần"],
    ),
    _palace(
        "phuc_duc",
        "Phúc Đức",
        "Dần",
        [_star("Thái Dương", "major", "Vượng")],
        ["Thái Tuế"],
    ),
    _palace(
        "dien_trach",
        "Điền Trạch",
        "Mão",
        [_star("Tả Phù", "minor", "Bình")],
        ["Vô chính diệu"],
    ),
    _palace(
        "quan_loc",
        "Quan Lộc",
        "Thìn",
        [_star("Vũ Khúc", "major", "Miếu"), _star("Thiên Phủ", "major", "Vượng")],
        ["Hóa Quyền"],
        body=True,
    ),
    _palace(
        "no_boc",
        "Nô Bộc",
        "Tỵ",
        [_star("Thiên Đồng", "major", "Bình")],
        ["Triệt"],
    ),
    _palace(
        "thien_di",
        "Thiên Di",
        "Ngọ",
        [_star("Liêm Trinh", "major", "Đắc"), _star("Thiên Tướng", "major", "Vượng")],
        [],
    ),
    _palace(
        "tat_ach",
        "Tật Ách",
        "Mùi",
        [_star("Cự Môn", "major", "Hãm")],
        ["Hóa Kỵ"],
    ),
    _palace(
        "tai_bach",
        "Tài Bạch",
        "Thân",
        [_star("Tham Lang", "major", "Vượng")],
        ["Lộc Tồn", "Hóa Lộc"],
    ),
    _palace(
        "tu_tuc",
        "Tử Tức",
        "Dậu",
        [_star("Thiên Lương", "major", "Bình")],
        [],
    ),
    _palace(
        "phu_the",
        "Phu Thê",
        "Tuất",
        [_star("Thất Sát", "major", "Đắc")],
        [],
    ),
    _palace(
        "huynh_de",
        "Huynh Đệ",
        "Hợi",
        [_star("Phá Quân", "major", "Hãm")],
        [],
    ),
)

_TRANSITS_2027 = {
    "menh": [_star("Lưu Thái Tuế", "transit", "Bình")],
    "thien_di": [_star("Lưu Lộc Tồn", "transit", "Đắc")],
}

_LINKS = relations({p["branch"]: p["id"] for p in _NATAL})

_FACTS: dict[str, Any] = {
    "is_example": True,
    "rules_version": RULES_VERSION,
    "calendar_version": "vn-fixture-2000-2023-v1",
    "target_year": 2027,
    "heaven": {
        "can_chi": "Quý Mão",
        "polarity": "Âm nữ",
        "nap_am": "Kim Bạch Kim",
        "cuc": "Thủy nhị cục",
        "menh_lord": "Vũ Khúc",
        "than_lord": "Thiên Đồng",
        "menh_cuc": "Mệnh sinh Cục",
        "age": 5,
    },
    "palaces": [
        {
            **p,
            "trine": _LINKS[p["id"]][0],
            "opposite": _LINKS[p["id"]][1],
            "stars": p["stars"] + _TRANSITS_2027.get(p["id"], []),
        }
        for p in _NATAL
    ],
}


def _matches(value: object, expected: object) -> bool:
    """Compare JSON exactly, including scalar types (False != 0, 5 != 5.0)."""
    if type(value) is not type(expected):
        return False
    if isinstance(value, dict) and isinstance(expected, dict):
        return value.keys() == expected.keys() and all(
            _matches(value[key], item) for key, item in expected.items()
        )
    if isinstance(value, list) and isinstance(expected, list):
        return len(value) == len(expected) and all(
            _matches(a, b) for a, b in zip(value, expected, strict=True)
        )
    return value == expected


def supports(birth: dict[str, Any]) -> bool:
    """Only the S02 example is eligible. The application handles opt-in and metadata."""
    if type(birth) is not dict or CALENDAR_VERSION != _FACTS["calendar_version"]:
        return False
    fields = {k: v for k, v in birth.items() if k not in ("nickname", "context")}
    return _matches(fields, _BIRTH)


def build_chart(birth: dict[str, Any]) -> dict[str, Any]:
    if not supports(birth):
        raise ValueError("Unsupported S03 fixture input")
    return deepcopy(_FACTS)


def validate_chart(facts: dict[str, Any]) -> None:
    """This version permits a single snapshot, including exact star and relation positions."""
    if not _matches(facts, _FACTS):
        raise ValueError("Invalid S03 fixture snapshot")
