"""Bát Tự pillars, boundaries and luck pillars.

Published charts: the two worked examples of https://zh.wikipedia.org/wiki/八字, and the test
files of 6tail/lunar-javascript, an independent library:
https://github.com/6tail/lunar-javascript/tree/master/__tests__ (EightChar.test.js, Yun.test.js).
Their clock is China time, which changes no pillar of these charts away from a term.
"""

from typing import Any

import pytest

from src.domain import bat_tu_rules as rules
from src.domain.bat_tu import relations
from src.domain.calendar import CalendarError
from src.domain.tool_error import ToolError
from src.domain.tools import TOOLS


def payload(
    day: str, clock: str | None = "12:00", sex: str = "male", **more: Any
) -> dict[str, Any]:
    time = {"kind": "unknown"} if clock is None else {"kind": "exact", "local": clock}
    base = dict(
        calendar="solar", date=day, is_leap_month=False, time=time,
        zone="Asia/Ho_Chi_Minh", sex=sex,
    )  # fmt: skip
    return base | more


def chart(*args: Any, **more: Any) -> dict[str, Any]:
    return TOOLS["bat-tu"](payload(*args, **more))


def names(result: dict[str, Any]) -> list[str]:
    return [f"{p['stem']} {p['branch']}" for p in result["pillars"]]


@pytest.mark.parametrize(
    "day, clock, expected",
    [
        ("2006-01-28", "23:50", ["Ất Dậu", "Kỷ Sửu", "Mậu Ngọ", "Nhâm Tý"]),
        ("2006-10-10", "10:10", ["Bính Tuất", "Mậu Tuất", "Nhâm Thân", "Ất Tỵ"]),
        ("2005-12-23", "08:37", ["Ất Dậu", "Mậu Tý", "Tân Tỵ", "Nhâm Thìn"]),
        ("1988-02-15", "22:30", ["Mậu Thìn", "Giáp Dần", "Canh Tý", "Đinh Hợi"]),
        # The library's first school, which is the convention of this project.
        ("1988-02-15", "23:30", ["Mậu Thìn", "Giáp Dần", "Tân Sửu", "Mậu Tý"]),
        ("1988-02-02", "22:30", ["Đinh Mão", "Quý Sửu", "Đinh Hợi", "Tân Hợi"]),
        ("2020-01-06", "11:22", ["Kỷ Hợi", "Đinh Sửu", "Mậu Thân", "Mậu Ngọ"]),
    ],
)
def test_published_charts(day: str, clock: str, expected: list[str]) -> None:
    assert names(chart(day, clock)) == expected


@pytest.mark.parametrize(
    "day, clock, sex, age, start",
    [
        # Published for 20:51 China time, and for 09:30 China time.
        ("2022-03-09", "19:51", "male", (8, 9, 2), "2030-12-11"),
        ("2018-06-11", "08:30", "female", None, "2020-03-21"),
    ],
)
def test_published_luck_start(
    day: str, clock: str, sex: str, age: tuple[int, int, int] | None, start: str
) -> None:
    luck = chart(day, clock, sex)["luck"]
    if age:
        assert (luck["years"], luck["months"], luck["days"]) == age
    # The library adds the same age to the birth date by another rule, a day apart at most.
    assert abs(int(luck["start_date"][-2:]) - int(start[-2:])) <= 1
    assert luck["start_date"][:7] == start[:7]


def test_published_first_luck_pillar() -> None:
    first = chart("2018-06-11", "08:30", "female")["luck"]["pillars"][0]
    assert (first["stem"], first["branch"]) == ("Đinh", "Tỵ")


def test_year_and_month_turn_at_lap_xuan() -> None:
    # Lập Xuân 2024: 15:26 Vietnam time.
    assert names(chart("2024-02-04", "15:20"))[:2] == ["Quý Mão", "Ất Sửu"]
    assert names(chart("2024-02-04", "15:33"))[:2] == ["Giáp Thìn", "Bính Dần"]


def test_month_turns_at_kinh_trap() -> None:
    # Kinh Trập 2024: 09:22 Vietnam time.
    assert names(chart("2024-03-05", "09:15"))[:2] == ["Giáp Thìn", "Bính Dần"]
    assert names(chart("2024-03-05", "09:30"))[:2] == ["Giáp Thìn", "Đinh Mão"]


def test_lunar_new_year_does_not_turn_the_year() -> None:
    # Tết Quý Mão was 22/01/2023, Lập Xuân came on 04/02/2023.
    assert names(chart("2023-01-25"))[:2] == ["Nhâm Dần", "Quý Sửu"]


def test_day_turns_at_23() -> None:
    before, after = chart("2024-06-10", "22:59"), chart("2024-06-10", "23:00")
    following = chart("2024-06-11", "00:30")
    assert names(before)[2] != names(after)[2]
    assert names(after)[2:] == names(following)[2:]
    assert any("Tý muộn" in warning for warning in after["warnings"])


def test_direction_depends_on_year_stem_and_sex() -> None:
    # 2024 is a Dương year, 2023 an Âm one.
    for day, male, female in [
        ("2024-06-10", "thuận", "nghịch"),
        ("2023-06-10", "nghịch", "thuận"),
    ]:
        assert chart(day)["luck"]["direction"] == male
        assert chart(day, sex="female")["luck"]["direction"] == female
    forward = chart("2024-06-10")
    backward = chart("2024-06-10", sex="female")
    assert forward["pillars"][1]["stem"] == "Canh"
    assert forward["luck"]["pillars"][0]["stem"] == "Tân"
    assert backward["luck"]["pillars"][0]["stem"] == "Kỷ"


def test_unknown_hour_gives_three_pillars() -> None:
    result = chart("2024-06-10", None)
    assert [p["key"] for p in result["pillars"]] == ["year", "month", "day"]
    assert sum(item["visible"] for item in result["elements"]) == 6
    assert result["luck"]["approximate"]
    assert any("thiếu trụ giờ" in warning for warning in result["warnings"])


@pytest.mark.parametrize(
    "time",
    [
        {"kind": "unknown"},
        {"kind": "branch", "branch": "than"},
        {"kind": "estimated", "local": "14:40"},
    ],
)
def test_rough_time_near_a_term_is_refused(time: dict[str, str]) -> None:
    with pytest.raises(ToolError) as refused:
        TOOLS["bat-tu"](payload("2024-02-04") | {"time": time})
    assert (refused.value.code, refused.value.field) == ("TERM_BOUNDARY", "time")
    assert "Lập Xuân" in refused.value.message


def test_rough_time_clear_of_the_term_is_accepted() -> None:
    request = payload("2024-02-04") | {"time": {"kind": "branch", "branch": "ngo"}}
    assert names(TOOLS["bat-tu"](request))[0] == "Quý Mão"


def test_exact_minute_beside_a_term_is_flagged() -> None:
    assert any("sát mốc" in w for w in chart("2024-02-04", "15:27")["warnings"])
    assert not any("sát mốc" in w for w in chart("2024-02-04", "15:40")["warnings"])


def test_parts_of_a_pillar() -> None:
    result = chart("2005-12-23", "08:37", target_year=2027)
    assert result["system"] == "bat_tu"
    assert result["status"] == "unverified"
    assert result["version"]
    assert result["day_master"] == {"stem": "Tân", "element": "Kim", "polarity": "Âm"}
    year, month, day, hour = result["pillars"]
    assert day["ten_god"] == "Nhật Chủ"
    assert (year["ten_god"], month["ten_god"], hour["ten_god"]) == (
        "Thiên Tài", "Chính Ấn", "Thương Quan",
    )  # fmt: skip
    assert [h["stem"] for h in hour["hidden"]] == ["Mậu", "Ất", "Quý"]
    assert year["nap_am"] == "Tuyền Trung Thủy"
    assert sum(item["visible"] for item in result["elements"]) == 8
    for item in result["elements"]:
        assert item["visible"] + item["hidden"] == len(item["sources"])
    assert "chưa có bộ quy tắc" in result["strength"]
    annual = result["annual"]
    assert (annual["stem"], annual["branch"], annual["year"]) == ("Đinh", "Mùi", 2027)
    assert annual["starts"].startswith("2027-02-04")
    assert [p["current"] for p in result["luck"]["pillars"]].count(True) == 1


def test_no_viewed_year() -> None:
    result = chart("2005-12-23")
    assert result["annual"] is None
    assert not any(p["current"] for p in result["luck"]["pillars"])


def test_ten_gods_of_giap() -> None:
    # The list of 渊海子平 for a Giáp day, Giáp to Quý.
    assert [rules.ten_god(0, stem) for stem in range(10)] == [
        "Tỷ Kiên", "Kiếp Tài", "Thực Thần", "Thương Quan", "Thiên Tài",
        "Chính Tài", "Thất Sát", "Chính Quan", "Thiên Ấn", "Chính Ấn",
    ]  # fmt: skip


def test_relations() -> None:
    found = relations({"year": (0, 2), "month": (5, 5), "day": (6, 8), "hour": (0, 8)})
    kinds = {(item["kind"], tuple(item["pillars"])) for item in found}
    assert ("Thiên can ngũ hợp", ("year", "month")) in kinds
    assert ("Thiên can tương xung", ("year", "day")) in kinds
    assert ("Lục xung", ("year", "day")) in kinds
    assert ("Lục hại", ("year", "month")) in kinds
    assert ("Tương hình", ("month", "hour")) in kinds
    assert ("Lục hợp", ("month", "day")) in kinds
    trine = relations({"year": (0, 8), "month": (0, 0), "day": (0, 4)})
    assert {"Tam hợp cục Thủy"} <= {item["kind"] for item in trine}
    assert [i["kind"] for i in relations({"year": (0, 6), "day": (1, 6)})] == ["Tự hình"]


def test_lunar_input_is_the_same_birth() -> None:
    request = payload("2024-06-10", "09:00")
    del request["date"], request["is_leap_month"]
    request |= {
        "calendar": "lunar",
        "lunar": {"year": 2024, "month": 5, "day": 5, "is_leap_month": False},
    }
    assert names(TOOLS["bat-tu"](request)) == names(chart("2024-06-10", "09:00"))


def test_supported_range() -> None:
    assert names(chart("1900-02-01"))[0] == "Kỷ Hợi"
    assert len(chart("2100-12-31")["pillars"]) == 4
    with pytest.raises(ToolError) as refused:
        chart("1900-01-31")
    assert refused.value.field == "date"


@pytest.mark.parametrize("target", [1899, 2101, "2027", 1990, True])
def test_wrong_viewed_year(target: Any) -> None:
    with pytest.raises(ToolError) as refused:
        chart("2000-06-10", target_year=target)
    assert refused.value.field == "target_year"


@pytest.mark.parametrize(
    "change, field",
    [
        ({"date": "2024-02-30"}, "date"),
        ({"date": None}, "date"),
        ({"sex": "x"}, "sex"),
        ({"zone": "Europe/Paris"}, "zone"),
        ({"time": {"kind": "exact", "local": "25:00"}}, "time"),
        ({"time": None}, "time"),
    ],
)
def test_wrong_input(change: dict[str, Any], field: str) -> None:
    with pytest.raises(CalendarError) as refused:
        TOOLS["bat-tu"](payload("2024-06-10") | change)
    assert refused.value.field == field
