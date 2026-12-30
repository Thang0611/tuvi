"""FR-10–14. Shape and invariants of a chart snapshot.

Star placement is checked against hand-worked charts in test_tuvi_engine.py. The pillars
asserted here are public almanac facts for Tết 2023, not engine output.
"""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from src.domain import chart
from src.domain.calendar import CALENDAR_VERSION

MAJORS = {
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
PALACE_KEYS = {
    "id",
    "name",
    "branch",
    "stem",
    "body",
    "stars",
    "markers",
    "trine",
    "opposite",
    "life_stage",
    "major_period",
    "flights",
}


@pytest.fixture
def birth() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "contracts/examples/preview-solar.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def test_supports_any_valid_birth_with_a_known_hour(birth: dict[str, Any]) -> None:
    assert chart.supports(birth) is True
    assert chart.supports(dict(birth, nickname="Mẫu", context={"work": "other"})) is True


@pytest.mark.parametrize(
    "change",
    [
        {"date": "2023-01-23"},
        {"date": "1900-01-31", "target_year": 1960},
        {"date": "2100-12-31", "target_year": 2100},
        {"sex": "male"},
        {"time": {"kind": "branch", "branch": "suu"}},
        {"time": {"kind": "estimated", "local": "01:00"}},
        {"time": {"kind": "exact", "local": "00:00"}},
        {"time": {"kind": "exact", "local": "23:59"}},
        {"target_year": 2028},
        {"target_year": 2100},
    ],
)
def test_supported_inputs_build_a_valid_snapshot(
    birth: dict[str, Any], change: dict[str, Any]
) -> None:
    altered = birth | change
    assert chart.supports(altered) is True
    facts = chart.build_chart(altered)
    chart.validate_chart(json.loads(json.dumps(facts)))
    assert facts["target_year"] == altered["target_year"]


def test_lunar_input_gives_the_same_chart_as_its_solar_date(birth: dict[str, Any]) -> None:
    solar = chart.build_chart(birth)
    lunar = {k: v for k, v in birth.items() if k not in ("date", "is_leap_month")} | {
        "calendar": "lunar",
        "lunar": {"year": 2023, "month": 1, "day": 1, "is_leap_month": False},
    }
    other = chart.build_chart(lunar)
    assert other["birth"]["input"]["calendar"] == "lunar"
    assert "date" not in other["birth"]["input"]
    solar["birth"].pop("input")
    other["birth"].pop("input")
    assert other == solar


@pytest.mark.parametrize(
    "change",
    [
        {"calendar": "lunar"},
        {"is_leap_month": True},
        {"is_leap_month": 0},
        {"zone": "UTC"},
        {"sex": "other"},
        {"date": "2023-02-29"},
        {"date": "2101-01-01"},
        {"time": {"kind": "unknown"}},
        {"time": {"kind": "exact", "local": "01:00", "extra": 1}},
        {"time": {"kind": "exact", "local": "24:00"}},
        {"target_year": 2022},
        {"target_year": 2027.0},
        {"system": "other"},
    ],
)
def test_unsupported_input_is_refused(birth: dict[str, Any], change: dict[str, Any]) -> None:
    altered = birth | change
    assert chart.supports(altered) is False
    with pytest.raises(ValueError):
        chart.build_chart(altered)


def test_missing_input_is_never_inferred(birth: dict[str, Any]) -> None:
    for field in birth:
        incomplete = {k: v for k, v in birth.items() if k != field}
        assert chart.supports(incomplete) is False
        with pytest.raises(ValueError):
            chart.build_chart(incomplete)


def test_snapshot_is_versioned_and_detached_from_profile(birth: dict[str, Any]) -> None:
    original = deepcopy(birth)
    facts = chart.build_chart(birth)
    assert birth == original
    assert set(facts) == {
        "is_example",
        "status",
        "rules_version",
        "calendar_version",
        "target_year",
        "options",
        "basis",
        "birth",
        "heaven",
        "palaces",
        "tu_hoa",
    }
    assert facts["is_example"] is False
    # Rules stay marked as unverified until an expert has checked them (QA-01).
    assert facts["status"] == "unverified"
    assert facts["rules_version"] == chart.RULES_VERSION
    assert facts["calendar_version"] == CALENDAR_VERSION
    assert type(facts["target_year"]) is int and facts["target_year"] == 2027
    assert facts["options"] == {"tu_hoa": "vn", "hoa_linh": "vn"}
    assert facts["basis"] == {
        "lunar_year": 2023,
        "month": 1,
        "day": 1,
        "hour": 1,
        "sex": "female",
    }
    assert facts["heaven"].keys() == {
        "can_chi",
        "polarity",
        "nap_am",
        "cuc",
        "menh_lord",
        "than_lord",
        "menh_cuc",
        "direction",
        "age",
    }
    for key, value in facts["heaven"].items():
        if key == "age":
            assert type(value) is int and value == 5
        else:
            assert isinstance(value, str) and value.strip()
    for nickname, work in (("Mẫu A", "working"), ("Mẫu B", "other")):
        assert chart.build_chart(dict(birth, nickname=nickname, context={"work": work})) == facts
    stored = json.dumps(facts, ensure_ascii=False)
    assert "Mẫu A" not in stored and "working" not in stored and "context" not in stored


def test_birth_block_reports_what_was_entered_and_what_was_used(birth: dict[str, Any]) -> None:
    block = chart.build_chart(birth)["birth"]
    assert block == {
        "input": {k: v for k, v in birth.items() if k != "target_year"},
        "solar": "2023-01-22",
        "lunar": {"year": 2023, "month": 1, "day": 1, "is_leap_month": False},
        "hour_branch": "Sửu",
        "time_precision": "exact",
        # Tết Quý Mão: 22/01/2023 is the day Canh Thìn of the month Giáp Dần.
        "pillars": {"year": "Quý Mão", "month": "Giáp Dần", "day": "Canh Thìn", "hour": "Đinh Sửu"},
        "conventions": {"zone": "UTC+7", "late_ty": "next_day", "leap_month": "same_month"},
        "notes": [],
    }


def test_late_ty_uses_the_next_day_and_says_so(birth: dict[str, Any]) -> None:
    eve = birth | {"date": "2023-01-21", "time": {"kind": "exact", "local": "23:30"}}
    facts = chart.build_chart(eve)
    block = facts["birth"]
    assert block["solar"] == "2023-01-21"
    assert block["lunar"] == {"year": 2022, "month": 12, "day": 30, "is_leap_month": False}
    assert facts["basis"] == {"lunar_year": 2023, "month": 1, "day": 1, "hour": 0, "sex": "female"}
    assert facts["heaven"]["can_chi"] == "Quý Mão"
    assert block["hour_branch"] == "Tý"
    assert block["pillars"] == {
        "year": "Quý Mão",
        "month": "Giáp Dần",
        "day": "Canh Thìn",
        "hour": "Bính Tý",
    }
    assert any("Giờ Tý muộn" in note for note in block["notes"])


def test_palaces_and_relations_in_branch_order(birth: dict[str, Any]) -> None:
    palaces = chart.build_chart(birth)["palaces"]
    assert isinstance(palaces, list) and len(palaces) == 12
    assert [
        p["branch"] for p in palaces
    ] == "Tý Sửu Dần Mão Thìn Tỵ Ngọ Mùi Thân Dậu Tuất Hợi".split()
    names = {p["id"]: p["name"] for p in palaces}
    assert names == {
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
    periods = sorted(
        (p["major_period"]["start_age"], p["major_period"]["end_age"]) for p in palaces
    )
    assert all(end - start == 9 for start, end in periods)
    assert all(b[0] == a[1] + 1 for a, b in zip(periods, periods[1:], strict=False))
    for i, p in enumerate(palaces):
        assert set(p) == PALACE_KEYS
        assert isinstance(p["trine"], list) and len(p["trine"]) == 2
        assert set(p["trine"]) == {palaces[(i + d) % 12]["id"] for d in (4, 8)}
        assert p["opposite"] == palaces[(i + 6) % 12]["id"]
        assert [f["type"] for f in p["flights"]] == ["Lộc", "Quyền", "Khoa", "Kỵ"]
        assert all(f["to"] in names and f["star"].strip() for f in p["flights"])
        if p["id"] == "menh":
            assert set(p["trine"]) == {"quan_loc", "tai_bach"}
            assert p["opposite"] == "thien_di"


def test_star_kinds_brightness_and_markers(birth: dict[str, Any]) -> None:
    facts = chart.build_chart(birth)
    majors = []
    names = []
    marked = {"Tuần": 0, "Triệt": 0}
    for palace in facts["palaces"]:
        assert set(palace["markers"]) <= {"Tuần", "Triệt", "Vô chính diệu"}
        assert len(set(palace["markers"])) == len(palace["markers"])
        for marker in marked:
            marked[marker] += marker in palace["markers"]
        assert isinstance(palace["stars"], list) and palace["stars"]
        for star in palace["stars"]:
            assert set(star) == {"name", "kind", "brightness", "nature", "ring", "hoa"}
            assert isinstance(star["name"], str) and star["name"].strip()
            assert star["kind"] in ("major", "minor")
            assert star["nature"] in ("good", "bad")
            assert star["ring"] in (None, "thai_tue", "bac_si")
            assert star["hoa"] in (None, "Lộc", "Quyền", "Khoa", "Kỵ")
            assert star["brightness"] is None or star["brightness"].strip()
            names.append(star["name"])
            if star["kind"] == "major":
                majors.append(star["name"])
                assert star["brightness"] is not None and star["ring"] is None
        has_major = any(s["kind"] == "major" for s in palace["stars"])
        assert ("Vô chính diệu" in palace["markers"]) is not has_major
    assert len(majors) == 14 and set(majors) == MAJORS
    assert len(names) == len(set(names))
    # Tuần and Triệt each cover two adjacent palaces.
    assert marked == {"Tuần": 2, "Triệt": 2}
    natal = facts["tu_hoa"]["natal"]
    assert [item["type"] for item in natal] == ["Lộc", "Quyền", "Khoa", "Kỵ"]
    by_name = {
        star["name"]: (palace["id"], star["hoa"])
        for palace in facts["palaces"]
        for star in palace["stars"]
    }
    for item in natal:
        assert by_name[item["star"]] == (item["palace_id"], item["type"])
    assert sum(hoa is not None for _, hoa in by_name.values()) == 4
    assert facts["tu_hoa"]["origin"] in {p["id"] for p in facts["palaces"]}


def test_read_snapshot_after_json_round_trip(birth: dict[str, Any]) -> None:
    raw = json.dumps(chart.build_chart(birth), sort_keys=True)
    restored = json.loads(raw)
    chart.validate_chart(restored)
    assert json.dumps(restored, sort_keys=True) == raw


def test_each_call_owns_nested_facts(birth: dict[str, Any]) -> None:
    pristine = deepcopy(chart.build_chart(birth))
    changed = chart.build_chart(birth)
    changed["heaven"].clear()
    changed["birth"]["pillars"].clear()
    changed["birth"]["conventions"].clear()
    changed["options"].clear()
    changed["tu_hoa"]["natal"][0].clear()
    changed["palaces"][0]["stars"][0].clear()
    changed["palaces"][0]["trine"].clear()
    changed["palaces"][0]["markers"].clear()
    changed["palaces"][0]["flights"].clear()
    changed["palaces"][0]["major_period"].clear()
    assert chart.build_chart(birth) == pristine


@pytest.mark.parametrize(
    ("path", "bad"),
    [
        (("is_example",), 0),
        (("is_example",), True),
        (("status",), "approved"),
        (("rules_version",), ""),
        (("rules_version",), "tam hợp"),
        (("calendar_version",), None),
        (("target_year",), 2027.0),
        # The age shown must belong to the viewing year.
        (("target_year",), 2028),
        (("nickname",), "Mẫu riêng"),
        # The natal table must be the one named in the options.
        (("options",), {"tu_hoa": "trung_chau", "hoa_linh": "vn"}),
        (("options", "hoa_linh"), "other"),
        (("basis", "day"), 31),
        (("basis", "hour"), 12),
        (("basis", "sex"), "other"),
        (("birth", "input", "nickname"), "Mẫu riêng"),
        (("birth", "input", "calendar"), "lunar"),
        (("birth", "solar"), "22/01/2023"),
        (("birth", "hour_branch"), "suu"),
        (("birth", "pillars", "day"), ""),
        (("birth", "notes"), [5]),
        (("heaven",), None),
        (("heaven", "age"), 5.0),
        (("heaven", "age"), True),
        (("heaven", "age"), 6),
        (("heaven", "can_chi"), ""),
        (("heaven", "direction"), "sideways"),
        (("heaven", "extra"), "Mẫu riêng"),
        (("tu_hoa", "origin"), "khong_co"),
        (("tu_hoa", "natal", 0, "star"), "Tử Vi"),
        (("tu_hoa", "natal", 0, "palace_id"), "menh"),
        (("palaces",), {}),
        (("palaces", 0), []),
        (("palaces", 0, "id"), "phu_mau"),
        (("palaces", 0, "name"), "Mệnh"),
        (("palaces", 0, "branch"), "Sửu"),
        (("palaces", 0, "stem"), "X"),
        (("palaces", 0, "body"), 0),
        (("palaces", 0, "body"), True),
        (("palaces", 3, "body"), False),
        (("palaces", 0, "extra"), "Mẫu riêng"),
        (("palaces", 0, "trine"), ["quan_loc", "quan_loc"]),
        (("palaces", 0, "trine"), ("no_boc", "tat_ach")),
        (("palaces", 0, "opposite"), "phu_the"),
        # Tý has no major star, so it must keep the "Vô chính diệu" marker.
        (("palaces", 0, "markers"), []),
        (("palaces", 0, "markers"), [None]),
        (("palaces", 0, "markers"), ["Tràng Sinh"]),
        (("palaces", 0, "life_stage"), ""),
        (("palaces", 0, "major_period", "start_age"), 4),
        (("palaces", 0, "flights", 0, "to"), "khong_co"),
        (("palaces", 0, "flights", 0, "type"), "Kỵ"),
        (("palaces", 0, "stars"), []),
        (("palaces", 3, "stars", 0, "name"), "Thiên Cơ"),
        (("palaces", 3, "stars", 0, "kind"), "transit"),
        (("palaces", 3, "stars", 0, "brightness"), " "),
        (("palaces", 3, "stars", 0, "nature"), "neutral"),
        (("palaces", 3, "stars", 0, "hoa"), "Kỵ"),
        (("palaces", 3, "stars", 0, "extra"), "Mẫu riêng"),
    ],
)
def test_invalid_snapshot_rejected(
    birth: dict[str, Any], path: tuple[str | int, ...], bad: object
) -> None:
    facts = chart.build_chart(birth)
    parent: Any = facts
    for part in path[:-1]:
        parent = parent[part]
    key = path[-1]
    unchanged = isinstance(parent, list) or key in parent
    if unchanged:
        unchanged = type(parent[key]) is type(bad) and parent[key] == bad
    assert not unchanged, "The case must change the snapshot"
    parent[key] = bad
    with pytest.raises(ValueError) as error:
        chart.validate_chart(facts)
    assert "Mẫu riêng" not in str(error.value)


def test_missing_fields_and_misplaced_stars_rejected(birth: dict[str, Any]) -> None:
    facts = chart.build_chart(birth)
    first = facts["palaces"][0]
    items = (
        facts,
        facts["heaven"],
        facts["basis"],
        facts["options"],
        facts["birth"],
        facts["birth"]["input"],
        facts["birth"]["pillars"],
        facts["tu_hoa"],
        facts["tu_hoa"]["natal"][0],
        first,
        first["major_period"],
        first["stars"][0],
        first["flights"][0],
    )
    for item in items:
        for key in list(item):
            value = item.pop(key)
            with pytest.raises(ValueError):
                chart.validate_chart(facts)
            item[key] = value
    chart.validate_chart(facts)
    # A major star moved to another palace leaves its old palace without one.
    home = next(p for p in facts["palaces"] if sum(s["kind"] == "major" for s in p["stars"]) == 1)
    major = next(s for s in home["stars"] if s["kind"] == "major")
    home["stars"].remove(major)
    first["stars"].append(major)
    with pytest.raises(ValueError):
        chart.validate_chart(facts)


def test_snapshot_cast_with_other_rules_stays_readable(birth: dict[str, Any]) -> None:
    # Snapshots are immutable: a change of the rule tables must not make stored charts
    # unreadable. Reading checks the shape only and never runs the engine again.
    facts = chart.build_chart(birth)
    facts["rules_version"] = "tamhop-vn-0.0-old"
    minor = [s for s in facts["palaces"][0]["stars"] if s["kind"] == "minor" and not s["ring"]]
    facts["palaces"][0]["stars"].remove(minor[0])
    facts["palaces"][1]["stars"].append(minor[0])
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
