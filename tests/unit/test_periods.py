"""FR-15. Period layer of a viewing year.

The expected layer is worked by hand from the published rules for the example chart
(female, Quý Mão 2023, lunar 1/1, Sửu hour, Mệnh at Sửu, Kim tứ cục, forward):
ten-year periods start at age 4 in Mệnh, the yearly period of a Mão-year woman starts
at Sửu and runs backwards, and transit stars follow the stem and branch of the viewing year.
"""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from src.domain import chart
from src.domain.periods import VERSION, for_year

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def chart_facts() -> dict[str, Any]:
    path = ROOT / "contracts/examples/chart.json"
    facts: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    del facts["chart_version_id"]
    return facts


def stars(*palaces: str) -> list[dict[str, Any]]:
    names = (
        "Lưu Thái Tuế",
        "Lưu Tang Môn",
        "Lưu Bạch Hổ",
        "Lưu Thiên Khốc",
        "Lưu Thiên Hư",
        "Lưu Lộc Tồn",
        "Lưu Kình Dương",
        "Lưu Đà La",
        "Lưu Thiên Mã",
    )
    return [
        {"palace_id": palace, "name": name, "kind": "transit", "brightness": None}
        for name, palace in zip(names, palaces, strict=True)
    ]


def test_layer_of_2027_worked_by_hand(chart_facts: dict[str, Any]) -> None:
    # Đinh Mùi: Thái Tuế at Mùi, Tang Môn at Dậu, Bạch Hổ at Mão, Khốc at Hợi, Hư at Sửu,
    # Lộc Tồn at Ngọ with Kình Dương at Mùi and Đà La at Tỵ, Thiên Mã at Tỵ.
    assert for_year(chart_facts, 2027) == {
        "year": 2027,
        "age": 5,
        "period_id": f"{VERSION}-2027",
        "version": VERSION,
        "is_example": False,
        "can_chi": "Đinh Mùi",
        "direction": "forward",
        "major": {"palace_id": "menh", "start_age": 4, "end_age": 13},
        "minor": {"palace_id": "tai_bach"},
        "stars": stars(
            "thien_di",
            "tai_bach",
            "phuc_duc",
            "phu_the",
            "menh",
            "no_boc",
            "thien_di",
            "quan_loc",
            "quan_loc",
        ),
        # Đinh: Thái Âm, Thiên Đồng, Thiên Cơ, Cự Môn.
        "hoa": [
            {"type": "Lộc", "star": "Thái Âm", "palace_id": "no_boc"},
            {"type": "Quyền", "star": "Thiên Đồng", "palace_id": "no_boc"},
            {"type": "Khoa", "star": "Thiên Cơ", "palace_id": "tu_tuc"},
            {"type": "Kỵ", "star": "Cự Môn", "palace_id": "tat_ach"},
        ],
    }


@pytest.mark.parametrize(
    ("year", "age", "can_chi", "major", "minor"),
    [
        # Before the first ten-year period the Mệnh palace applies.
        (2023, 1, "Quý Mão", ("menh", 1, 3), "menh"),
        (2025, 3, "Ất Tỵ", ("menh", 1, 3), "phu_the"),
        (2026, 4, "Bính Ngọ", ("menh", 4, 13), "tu_tuc"),
        (2035, 13, "Ất Mão", ("menh", 4, 13), "menh"),
        (2036, 14, "Bính Thìn", ("phu_mau", 14, 23), "huynh_de"),
        (2100, 78, "Canh Thân", ("tat_ach", 74, 83), "tat_ach"),
    ],
)
def test_periods_follow_age(
    chart_facts: dict[str, Any],
    year: int,
    age: int,
    can_chi: str,
    major: tuple[str, int, int],
    minor: str,
) -> None:
    layer = for_year(chart_facts, year)
    assert (layer["year"], layer["age"], layer["can_chi"]) == (year, age, can_chi)
    assert layer["major"] == dict(zip(("palace_id", "start_age", "end_age"), major, strict=True))
    assert layer["minor"] == {"palace_id": minor}
    assert layer["period_id"] == f"{VERSION}-{year}"
    assert [star["name"] for star in layer["stars"]] == [star["name"] for star in stars(*"x" * 9)]
    palaces = {palace["id"] for palace in chart_facts["palaces"]}
    assert {star["palace_id"] for star in layer["stars"]} <= palaces
    assert [item["type"] for item in layer["hoa"]] == ["Lộc", "Quyền", "Khoa", "Kỵ"]


def test_male_yearly_period_runs_forward() -> None:
    # Male, Giáp Tý year: the yearly period starts at Tuất and moves forward.
    birth = {
        "calendar": "lunar",
        "lunar": {"year": 1984, "month": 8, "day": 15, "is_leap_month": False},
        "zone": "Asia/Ho_Chi_Minh",
        "sex": "male",
        "time": {"kind": "branch", "branch": "ngo"},
        "target_year": 1984,
        "system": "tuvi",
    }
    facts = chart.build_chart(birth)
    branches = {palace["id"]: palace["branch"] for palace in facts["palaces"]}
    for year, branch in ((1984, "Tuất"), (1985, "Hợi"), (1986, "Tý"), (1996, "Tuất")):
        assert branches[for_year(facts, year)["minor"]["palace_id"]] == branch


def test_switching_years_preserves_the_chart(chart_facts: dict[str, Any]) -> None:
    original = deepcopy(chart_facts)
    expected = for_year(chart_facts, 2027)
    for year in (2026, 2028, 2027):
        layer = for_year(chart_facts, year)
        layer["stars"][0].clear()
        layer["major"].clear()
        layer["hoa"].clear()
    assert for_year(chart_facts, 2027) == expected
    assert chart_facts == original


@pytest.mark.parametrize("year", [1899, 2022, 2101, 2143])
def test_year_outside_the_life_span_is_rejected(chart_facts: dict[str, Any], year: int) -> None:
    with pytest.raises(ValueError):
        for_year(chart_facts, year)


def test_life_span_ends_at_120_years_of_age() -> None:
    preview = json.loads((ROOT / "contracts/examples/preview-solar.json").read_text("utf-8"))
    facts = chart.build_chart(preview | {"date": "1950-06-15", "target_year": 1990})
    assert for_year(facts, 1950)["age"] == 1
    assert for_year(facts, 2069)["age"] == 120
    for year in (1949, 2070):
        with pytest.raises(ValueError):
            for_year(facts, year)


def test_altered_snapshot_is_rejected(chart_facts: dict[str, Any]) -> None:
    chart_facts["palaces"][0]["stars"][0]["kind"] = "Mẫu sửa"
    with pytest.raises(ValueError) as error:
        for_year(chart_facts, 2027)
    assert "Mẫu sửa" not in str(error.value)
