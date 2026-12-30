"""FR-03–09. Birth input to calendar facts, with the working conventions named.

Month lengths come from published tables, independent of the conversion in src/domain/lunar.py.
The conversion itself is checked in test_lunar.py.
"""

from datetime import date, timedelta
from typing import Any

import pytest

from src.domain.calendar import CALENDAR_VERSION, CalendarError, preview_fields, resolve
from src.domain.tuvi_rules import RULES_VERSION

BASE = {
    "zone": "Asia/Ho_Chi_Minh",
    "system": "tuvi",
    "target_year": 2027,
    "sex": "female",
    "time": {"kind": "exact", "local": "01:00"},
}
SOLAR = dict(BASE, calendar="solar", date="2023-01-22", is_leap_month=False)
NOTICE = "Bản phát triển: lịch và quy tắc an sao chưa được chuyên gia đối chứng."


def lunar_input(
    year: int, month: int, day: int, leap: bool = False, **change: Any
) -> dict[str, Any]:
    value = dict(year=year, month=month, day=day, is_leap_month=leap)
    return dict(BASE, calendar="lunar", lunar=value, **change)


@pytest.mark.parametrize(
    ("first", "lengths", "leap"),
    [
        ("2000-02-05", (30, 30, 29, 29, 30, 29, 29, 30, 29, 30, 30, 29), 0),
        ("2023-01-22", (29, 30, 29, 29, 30, 30, 29, 30, 30, 29, 30, 29, 30), 2),
    ],
)
def test_months(first: str, lengths: tuple[int, ...], leap: int) -> None:
    civil = date.fromisoformat(first)
    year = civil.year
    for index, days in enumerate(lengths, 1):
        month = index - 1 if leap and index > leap else index
        in_leap = index == leap + 1 and leap != 0
        for day in range(1, days + 1):
            lunar = dict(year=year, month=month, day=day, is_leap_month=in_leap)
            from_solar = preview_fields(dict(SOLAR, date=civil.isoformat()))
            from_lunar = preview_fields(dict(BASE, calendar="lunar", lunar=lunar))
            assert from_solar["lunar"] == lunar
            assert from_lunar["solar"] == civil.isoformat()
            assert from_solar == from_lunar
            assert from_solar["can_create"] is True
            leap_note = f"Sinh tháng nhuận: an sao theo tháng {month}."
            assert (leap_note in from_solar["warnings"]) is in_leap
            civil += timedelta(days=1)
        with pytest.raises(CalendarError, match="INVALID_DATE"):
            preview_fields(dict(BASE, calendar="lunar", lunar=dict(lunar, day=days + 1)))


@pytest.mark.parametrize("clock", ["22:59", "01:00", "02:59", "03:00", "09:00", "11:00"])
def test_time(clock: str) -> None:
    codes = {
        "22:59": "hoi",
        "01:00": "suu",
        "02:59": "suu",
        "03:00": "dan",
        "09:00": "ti",
        "11:00": "ngo",
    }
    for kind in ("exact", "estimated"):
        result = preview_fields(dict(SOLAR, time=dict(kind=kind, local=clock)))
        assert result["hour_branch"] == codes[clock]
        assert result["time_precision"] == kind
        assert ("Giờ sinh là ước lượng. Hãy xác nhận lại giờ sinh." in result["warnings"]) is (
            kind == "estimated"
        )
    branch = preview_fields(dict(SOLAR, time=dict(kind="branch", branch=codes[clock])))
    assert branch["hour_branch"] == codes[clock]
    assert branch["time_precision"] == "branch"


@pytest.mark.parametrize(
    ("time", "branch", "day"),
    [
        ({"kind": "exact", "local": "00:00"}, "ty_early", 1),
        ({"kind": "exact", "local": "00:59"}, "ty_early", 1),
        ({"kind": "estimated", "local": "00:30"}, "ty_early", 1),
        ({"kind": "branch", "branch": "ty_early"}, "ty_early", 1),
        ({"kind": "exact", "local": "23:00"}, "ty_late", 2),
        ({"kind": "exact", "local": "23:59"}, "ty_late", 2),
        ({"kind": "estimated", "local": "23:30"}, "ty_late", 2),
        ({"kind": "branch", "branch": "ty_late"}, "ty_late", 2),
    ],
)
def test_ty_hours(time: dict[str, str], branch: str, day: int) -> None:
    payload = dict(SOLAR, time=time)
    result = preview_fields(payload)
    assert result["hour_branch"] == branch and result["can_create"] is True
    # The entered day is reported unchanged. Only the placement moves for a late Tý hour.
    assert result["solar"] == "2023-01-22" and result["lunar"]["day"] == 1
    late = "Giờ Tý muộn (23:00–23:59): an sao theo ngày âm lịch hôm sau, 2/1/2023."
    assert (late in result["warnings"]) is (branch == "ty_late")
    basis = resolve(payload).basis
    assert basis is not None
    assert (basis.lunar_year, basis.month, basis.day, basis.hour) == (2023, 1, day, 0)


def test_late_ty_crosses_the_lunar_year() -> None:
    payload = dict(SOLAR, date="2023-01-21", time={"kind": "exact", "local": "23:30"})
    result = preview_fields(payload)
    assert result["lunar"] == dict(year=2022, month=12, day=30, is_leap_month=False)
    basis = resolve(payload).basis
    assert basis is not None and (basis.lunar_year, basis.month, basis.day) == (2023, 1, 1)
    # The viewing year is counted from the lunar year used for placement.
    with pytest.raises(CalendarError) as caught:
        preview_fields(dict(payload, target_year=2022))
    assert (caught.value.field, caught.value.code) == ("target_year", "VALIDATION_ERROR")
    with pytest.raises(CalendarError) as caught:
        preview_fields(
            dict(SOLAR, date="2100-12-31", target_year=2100, time=payload["time"]),
        )
    assert (caught.value.field, caught.value.code) == ("time", "UNSUPPORTED_DATE")


def test_no_guessing() -> None:
    payload = dict(SOLAR, time=dict(kind="unknown"))
    result = preview_fields(payload)
    assert result["hour_branch"] is None and result["time_precision"] == "unknown"
    assert result["warnings"] and not result["can_create"]
    assert resolve(payload).basis is None
    assert preview_fields(dict(payload, nickname="Thử", context={"work": "other"})) == result


@pytest.mark.parametrize(
    ("change", "field", "code"),
    [
        ({"date": "2000-04-31"}, "date", "INVALID_DATE"),
        ({"date": "2023-02-29"}, "date", "INVALID_DATE"),
        ({"date": "0000-01-01"}, "date", "INVALID_DATE"),
        ({"date": "1900-01-30"}, "date", "UNSUPPORTED_DATE"),
        ({"date": "1899-12-31"}, "date", "UNSUPPORTED_DATE"),
        ({"date": "2101-01-01"}, "date", "UNSUPPORTED_DATE"),
        ({"date": "20230122"}, "date", "INVALID_DATE"),
        ({"zone": "UTC"}, "zone", "VALIDATION_ERROR"),
        ({"sex": "other"}, "sex", "VALIDATION_ERROR"),
        ({"system": "other"}, "body", "VALIDATION_ERROR"),
        ({"time": {"kind": "exact", "local": "24:00"}}, "time", "INVALID_TIME"),
        ({"time": {"kind": "exact", "local": "08:60"}}, "time", "INVALID_TIME"),
        ({"time": {"kind": "unknown", "local": "01:00"}}, "time", "INVALID_TIME"),
        ({"time": {"kind": "branch", "branch": "ty"}}, "time", "INVALID_TIME"),
        ({"is_leap_month": True}, "date", "INVALID_DATE"),
        ({"lunar": {}}, "date", "INVALID_DATE"),
    ],
)
def test_invalid(change: dict[str, Any], field: str, code: str) -> None:
    with pytest.raises(CalendarError) as caught:
        preview_fields(dict(SOLAR, **change))
    assert (caught.value.field, caught.value.code) == (field, code)


def test_supported_range_edges() -> None:
    first = preview_fields(dict(SOLAR, date="1900-01-31", target_year=1900))
    assert first["lunar"] == dict(year=1900, month=1, day=1, is_leap_month=False)
    last = preview_fields(dict(SOLAR, date="2100-12-31", target_year=2100))
    assert last["lunar"] == dict(year=2100, month=12, day=1, is_leap_month=False)
    assert preview_fields(lunar_input(2100, 12, 1, target_year=2100))["solar"] == "2100-12-31"


@pytest.mark.parametrize(("year", "month"), [(2000, 2), (2023, 1), (2023, 3), (2024, 6)])
def test_wrong_leap(year: int, month: int) -> None:
    with pytest.raises(CalendarError) as caught:
        preview_fields(lunar_input(year, month, 1, True))
    assert (caught.value.field, caught.value.code) == ("lunar", "INVALID_DATE")
    assert "nhuận" in caught.value.message


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"year": 1899}, "UNSUPPORTED_DATE"),
        ({"year": 2101}, "UNSUPPORTED_DATE"),
        # Lunar 2/12/2100 exists, but falls in January 2101.
        ({"year": 2100, "month": 12, "day": 2}, "UNSUPPORTED_DATE"),
        ({"year": 2023.0}, "INVALID_DATE"),
        ({"month": True}, "INVALID_DATE"),
        ({"day": 1.0}, "INVALID_DATE"),
        ({"is_leap_month": 0}, "INVALID_DATE"),
        ({"day": 0}, "INVALID_DATE"),
        ({"month": 13}, "INVALID_DATE"),
        ({"day": 31}, "INVALID_DATE"),
        # Month 1 of 2023 has 29 days.
        ({"month": 1, "day": 30}, "INVALID_DATE"),
        ({"extra": 1}, "INVALID_DATE"),
    ],
)
def test_lunar_shape(change: dict[str, Any], code: str) -> None:
    lunar = dict(year=2023, month=2, day=1, is_leap_month=False)
    with pytest.raises(CalendarError) as caught:
        preview_fields(dict(BASE, calendar="lunar", lunar={**lunar, **change}, target_year=2100))
    assert (caught.value.field, caught.value.code) == ("lunar", code)


def test_versions_and_viewing_year() -> None:
    result = preview_fields(SOLAR)
    assert result["calendar_version"] == CALENDAR_VERSION == "vn-utc7-1900-2100-v1"
    assert result["rules_version"] == RULES_VERSION
    assert result["warnings"] == [NOTICE]
    # The viewing year and profile labels do not change calendar facts.
    for year in (2023, 2100):
        assert preview_fields(dict(SOLAR, target_year=year, nickname="Mẫu")) == result
    for invalid_year in (None, 1899, 2101, 2027.0, "2027", True, 2022):
        with pytest.raises(CalendarError) as caught:
            preview_fields(dict(SOLAR, target_year=invalid_year))
        assert (caught.value.field, caught.value.code) == ("target_year", "VALIDATION_ERROR")


def test_viewing_year_stays_within_120_years_of_age() -> None:
    born = dict(SOLAR, date="1950-06-15")
    assert preview_fields(dict(born, target_year=2069))["can_create"] is True
    for year in (1949, 2070):
        with pytest.raises(CalendarError) as caught:
            preview_fields(dict(born, target_year=year))
        assert (caught.value.field, caught.value.code) == ("target_year", "VALIDATION_ERROR")


def test_dates_before_1968_carry_a_notice() -> None:
    note = "Trước năm 1968"
    old = preview_fields(dict(SOLAR, date="1967-12-31", target_year=1990))
    new = preview_fields(dict(SOLAR, date="1968-01-01", target_year=1990))
    assert any(note in warning for warning in old["warnings"])
    assert not any(note in warning for warning in new["warnings"])
    assert old["warnings"][0] == new["warnings"][0] == NOTICE
