from typing import Any
from datetime import date

import pytest

from src.domain import lunar
from src.domain.day_calendar import TU, day_info, month_calendar, term_starting
from src.domain.tool_error import ToolError


def info(value: str) -> dict[str, Any]:
    return day_info(date.fromisoformat(value))


@pytest.mark.parametrize(
    ("value", "lunar_year", "can_chi"),
    [("2025-01-29", 2025, "Mậu Tuất"), ("2026-02-17", 2026, "Nhâm Tuất")],
)
def test_tet_is_the_first_day_of_the_lunar_year(value: str, lunar_year: int, can_chi: str) -> None:
    day = info(value)
    assert day["lunar"] == {"year": lunar_year, "month": 1, "day": 1, "leap": False}
    assert day["can_chi"]["ngay"] == can_chi
    assert day["ngay_dao"] == {"ten": "Tư Mệnh", "hoang_dao": True}
    assert [hour["chi"] for hour in day["gio_hoang_dao"]] == [
        "Dần",
        "Thìn",
        "Tỵ",
        "Thân",
        "Dậu",
        "Hợi",
    ]


def test_truc_and_tu_of_two_dates_read_from_a_published_calendar() -> None:
    # Not an approved source: these only show that the code follows the calendar it cites.
    assert (info("2025-01-29")["truc"], info("2025-01-29")["tu"]["ten"]) == ("Thu", "Sâm")
    assert (info("2026-02-17")["truc"], info("2026-02-17")["tu"]["ten"]) == ("Thành", "Thất")


def test_the_cycle_of_tu_follows_the_week() -> None:
    sundays = {"Phòng", "Hư", "Mão", "Tinh"}
    for number in range(date(2027, 1, 3).toordinal(), date(2027, 3, 1).toordinal(), 7):
        assert day_info(date.fromordinal(number))["tu"]["ten"] in sundays
    assert len(TU) == 28


def test_the_eve_belongs_to_the_old_lunar_year() -> None:
    eve = info("2025-01-28")
    assert (eve["lunar"]["year"], eve["lunar"]["month"], eve["lunar"]["day"]) == (2024, 12, 29)
    assert eve["can_chi"]["nam"] == "Giáp Thìn"
    assert info("2025-01-29")["can_chi"]["nam"] == "Ất Tỵ"


def test_a_leap_month_is_marked_and_keeps_the_taboo_days_of_its_number() -> None:
    day = info("2025-07-25")
    assert day["lunar"] == {"year": 2025, "month": 6, "day": 1, "leap": True}
    third = info("2025-07-27")
    assert third["lunar"]["leap"] and third["ngay_ky"] == ["Tam nương", "Dương công kỵ nhật"]


def test_terms_fall_on_their_days_and_the_truc_repeats_there() -> None:
    assert term_starting(lunar.jdn(date(2025, 2, 3))) == "Lập xuân"
    assert term_starting(lunar.jdn(date(2025, 6, 21))) == "Hạ chí"
    assert term_starting(lunar.jdn(date(2025, 12, 21))) == "Đông chí"
    assert term_starting(lunar.jdn(date(2025, 2, 4))) is None
    assert info("2025-02-02")["truc"] == info("2025-02-03")["truc"]


def test_a_month_has_every_day_and_the_new_year_crosses_cleanly() -> None:
    december = month_calendar({"year": 2026, "month": 12})
    january = month_calendar({"year": 2027, "month": 1})
    assert december["status"] == "unverified" and december["version"]
    assert (len(december["days"]), december["days"][-1]["date"]) == (31, "2026-12-31")
    assert january["days"][0]["date"] == "2027-01-01"
    assert len(month_calendar({"year": 2028, "month": 2})["days"]) == 29
    assert month_calendar({"year": 1900, "month": 2})["days"][0]["date"] == "1900-02-01"
    assert month_calendar({"year": 2100, "month": 12})["days"][-1]["date"] == "2100-12-31"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"year": 1899, "month": 12}, "year"),
        ({"year": 2101, "month": 1}, "year"),
        ({"year": 1900, "month": 1}, "month"),
        ({"year": 2027, "month": 13}, "month"),
        ({"year": "2027", "month": 1}, "year"),
        ({"year": 2027, "month": True}, "month"),
    ],
)
def test_a_month_outside_the_range_is_refused(payload: dict[str, Any], field: str) -> None:
    with pytest.raises(ToolError) as refused:
        month_calendar(payload)
    assert refused.value.field == field
