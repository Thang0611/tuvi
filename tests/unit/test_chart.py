"""FR-10–14. Synthetic S03 contract and invariants only, no expert answers."""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from src.domain import chart


@pytest.fixture
def birth() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "contracts/examples/preview-solar.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def test_supports_solar_example_without_profile_metadata(birth: dict[str, Any]) -> None:
    assert chart.supports(birth) is True
    assert chart.supports(dict(birth, nickname="Mẫu", context={"work": "other"})) is True


@pytest.mark.parametrize(
    "change",
    [
        {"date": "2023-01-23"},
        {"calendar": "lunar"},
        {"is_leap_month": True},
        {"is_leap_month": 0},
        {"zone": "UTC"},
        {"sex": "male"},
        {"time": {"kind": "unknown"}},
        {"time": {"kind": "branch", "branch": "suu"}},
        {"time": {"kind": "estimated", "local": "01:00"}},
        {"time": {"kind": "exact", "local": "01:00", "extra": 1}},
        {"target_year": 2028},
        {"target_year": 2027.0},
        {"system": "other"},
        {"extra": 1},
    ],
)
def test_only_exact_calculation_input(birth: dict[str, Any], change: dict[str, Any]) -> None:
    altered = birth | change
    assert chart.supports(altered) is False
    with pytest.raises(ValueError):
        chart.build_chart(altered)


@pytest.mark.parametrize("clock", ["22:59", "23:00", "00:00", "00:59", "01:00"])
def test_only_example_clock(birth: dict[str, Any], clock: str) -> None:
    birth["time"]["local"] = clock
    assert chart.supports(birth) is (clock == "01:00")


def test_missing_input_is_never_inferred(birth: dict[str, Any]) -> None:
    for field in birth:
        incomplete = {k: v for k, v in birth.items() if k != field}
        assert chart.supports(incomplete) is False
        with pytest.raises(ValueError):
            chart.build_chart(incomplete)


def test_example_is_versioned_and_detached_from_profile(birth: dict[str, Any]) -> None:
    original = deepcopy(birth)
    facts = chart.build_chart(birth)
    assert birth == original
    assert set(facts) == {
        "is_example",
        "rules_version",
        "calendar_version",
        "target_year",
        "heaven",
        "palaces",
    }
    assert facts["is_example"] is True
    assert facts["rules_version"] == chart.RULES_VERSION == "fixture-s03-v1"
    assert facts["calendar_version"] == "vn-fixture-2000-2023-v1"
    assert type(facts["target_year"]) is int and facts["target_year"] == 2027
    assert facts["heaven"].keys() == {
        "can_chi",
        "polarity",
        "nap_am",
        "cuc",
        "menh_lord",
        "than_lord",
        "menh_cuc",
        "age",
    }
    for key, value in facts["heaven"].items():
        if key == "age":
            assert type(value) is int and value > 0
        else:
            assert isinstance(value, str) and value.strip()
    for nickname, work in (("Mẫu A", "working"), ("Mẫu B", "other")):
        assert chart.build_chart(dict(birth, nickname=nickname, context={"work": work})) == facts


def test_palaces_and_relations_in_branch_order(birth: dict[str, Any]) -> None:
    palaces = chart.build_chart(birth)["palaces"]
    assert isinstance(palaces, list) and len(palaces) == 12
    assert [
        p["branch"] for p in palaces
    ] == "Tý Sửu Dần Mão Thìn Tỵ Ngọ Mùi Thân Dậu Tuất Hợi".split()
    assert {p["id"]: p["name"] for p in palaces} == {
        "menh": "Mệnh",
        "phu_mau": "Phụ Mẫu",
        "phuc_duc": "Phúc Đức",
        "dien_trach": "Điền Trạch",
        "quan_loc": "Quan Lộc",
        "no_boc": "Nô Bộc",
        "thien_di": "Thiên Di",
        "tat_ach": "Tật Ách",
        "tai_bach": "Tài Bạch",
        "tu_tuc": "Tử Tức",
        "phu_the": "Phu Thê",
        "huynh_de": "Huynh Đệ",
    }
    assert all(type(p["body"]) is bool for p in palaces)
    assert sum(p["body"] for p in palaces) == 1
    for i, p in enumerate(palaces):
        assert set(p) == {"id", "name", "branch", "body", "stars", "markers", "trine", "opposite"}
        assert isinstance(p["trine"], list) and len(p["trine"]) == 2
        assert set(p["trine"]) == {palaces[(i + d) % 12]["id"] for d in (4, 8)}
        assert p["opposite"] == palaces[(i + 6) % 12]["id"]
        if p["id"] == "menh":
            assert set(p["trine"]) == {"quan_loc", "tai_bach"}
            assert p["opposite"] == "thien_di"


def test_star_kinds_brightness_and_markers(birth: dict[str, Any]) -> None:
    majors = []
    kinds = set()
    markers = set()
    for palace in chart.build_chart(birth)["palaces"]:
        assert isinstance(palace["markers"], list)
        assert all(isinstance(m, str) and m.strip() for m in palace["markers"])
        markers.update(palace["markers"])
        assert isinstance(palace["stars"], list)
        for star in palace["stars"]:
            assert set(star) == {"name", "kind", "brightness"}
            assert all(isinstance(s, str) and s.strip() for s in star.values())
            kinds.add(star["kind"])
            if star["kind"] == "major":
                majors.append(star["name"])
        has_major = any(s["kind"] == "major" for s in palace["stars"])
        assert ("Vô chính diệu" in palace["markers"]) is not has_major
    assert kinds == {"major", "minor", "transit"}
    assert len(majors) == 14
    assert set(majors) == {
        "Tử Vi",
        "Thiên Cơ",
        "Thái Dương",
        "Vũ Khúc",
        "Thiên Đồng",
        "Liêm Trinh",
        "Thiên Phủ",
        "Thái Âm",
        "Tham Lang",
        "Cự Môn",
        "Thiên Tướng",
        "Thiên Lương",
        "Thất Sát",
        "Phá Quân",
    }
    assert {
        "Tuần",
        "Triệt",
        "Tràng Sinh",
        "Thái Tuế",
        "Lộc Tồn",
        "Vô chính diệu",
        "Hóa Lộc",
        "Hóa Quyền",
        "Hóa Khoa",
        "Hóa Kỵ",
    } <= markers


def test_read_snapshot_after_json_round_trip(birth: dict[str, Any]) -> None:
    raw = json.dumps(chart.build_chart(birth), sort_keys=True)
    restored = json.loads(raw)
    chart.validate_chart(restored)
    assert json.dumps(restored, sort_keys=True) == raw


def test_each_call_owns_nested_facts(birth: dict[str, Any]) -> None:
    changed = chart.build_chart(birth)
    changed["heaven"].clear()
    changed["palaces"][0]["stars"][0].clear()
    changed["palaces"][0]["trine"].clear()
    changed["palaces"][0]["markers"].clear()
    fresh = chart.build_chart(birth)
    assert fresh["heaven"]["age"] == 5
    assert fresh["palaces"][0]["stars"][0]["name"] == "Tử Vi"
    assert set(fresh["palaces"][0]["trine"]) == {"quan_loc", "tai_bach"}
    assert "Tràng Sinh" in fresh["palaces"][0]["markers"]


@pytest.mark.parametrize(
    ("path", "bad"),
    [
        (("is_example",), 1),
        (("rules_version",), "pending-d03"),
        (("calendar_version",), "unknown"),
        (("target_year",), 2027.0),
        (("target_year",), 2028),
        (("nickname",), "Mẫu riêng"),
        (("heaven",), None),
        (("heaven", "age"), 5.0),
        (("heaven", "age"), True),
        (("heaven", "can_chi"), ""),
        (("heaven", "extra"), "Mẫu riêng"),
        (("palaces",), {}),
        (("palaces", 0), []),
        (("palaces", 0, "id"), "phu_mau"),
        (("palaces", 0, "branch"), "Sửu"),
        (("palaces", 0, "body"), 0),
        (("palaces", 0, "body"), True),
        (("palaces", 4, "body"), False),
        (("palaces", 0, "extra"), "Mẫu riêng"),
        (("palaces", 0, "trine"), ["quan_loc", "quan_loc"]),
        (("palaces", 0, "trine"), ("quan_loc", "tai_bach")),
        (("palaces", 0, "opposite"), "phu_the"),
        (("palaces", 0, "markers"), []),
        (("palaces", 0, "markers"), [None]),
        (("palaces", 0, "stars"), []),
        (("palaces", 0, "stars", 0, "name"), "Thiên Cơ"),
        (("palaces", 0, "stars", 0, "kind"), "transit"),
        (("palaces", 0, "stars", 0, "brightness"), " "),
        (("palaces", 0, "stars", 0, "extra"), "Mẫu riêng"),
    ],
)
def test_invalid_snapshot_rejected(
    birth: dict[str, Any], path: tuple[str | int, ...], bad: object
) -> None:
    facts = chart.build_chart(birth)
    parent: Any = facts
    for part in path[:-1]:
        parent = parent[part]
    parent[path[-1]] = bad
    with pytest.raises(ValueError) as error:
        chart.validate_chart(facts)
    assert "Mẫu riêng" not in str(error.value)


def test_missing_fields_and_swapped_stars_rejected(birth: dict[str, Any]) -> None:
    facts = chart.build_chart(birth)
    first, second = facts["palaces"][:2]
    for item in (facts, facts["heaven"], first, first["stars"][0]):
        for key in list(item):
            value = item.pop(key)
            with pytest.raises(ValueError):
                chart.validate_chart(facts)
            item[key] = value
    first["stars"][0], second["stars"][0] = second["stars"][0], first["stars"][0]
    with pytest.raises(ValueError):
        chart.validate_chart(facts)


def test_relations_follow_branch_even_if_the_input_order_or_palace_changes() -> None:
    # Independent example, not a chart or a golden answer. Mệnh is on Hợi.
    positions = dict(
        zip(
            "Hợi Tuất Dậu Thân Mùi Ngọ Tỵ Thìn Mão Dần Sửu Tý".split(),
            "menh tuat dau than quan_loc ngo thien_di thin tai_bach dan suu ty".split(),
            strict=True,
        )
    )
    related = chart.relations(positions)
    assert related["menh"] == (["tai_bach", "quan_loc"], "thien_di")
    assert related["tai_bach"] == (["quan_loc", "menh"], "dau")
    assert len(related) == 12
    for invalid in (dict(positions, Tý="menh"), dict(positions, other="abc"), {}):
        with pytest.raises(ValueError):
            chart.relations(invalid)
