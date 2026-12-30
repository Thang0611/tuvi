"""FR-03–09. Independent month lengths, synthetic clocks, no approved chart data."""

from datetime import date, timedelta
from typing import Any

import pytest

from src.domain.calendar import CalendarError, preview_fields

BASE = {
    "zone": "Asia/Ho_Chi_Minh",
    "system": "tuvi",
    "target_year": 2027,
    "sex": "female",
    "time": {"kind": "exact", "local": "01:00"},
}
SOLAR = dict(BASE, calendar="solar", date="2023-01-22", is_leap_month=False)


@pytest.mark.parametrize(
    ("first", "lengths", "leap"),
    [
        ("2000-02-05", (30, 30, 29, 29, 30, 29, 29, 30, 29, 30, 30, 29), 0),
        ("2023-01-22", (29, 30, 29, 29, 30, 30, 29, 30, 30, 29, 30, 29, 30), 2),
    ],
)
def test_months(first: str, lengths: tuple[int, ...], leap: int) -> None:
    # Vietnamese calendar month lengths from Hieuban, independent of USNO phase boundaries in domain.
    civil = date.fromisoformat(first)
    year = civil.year
    for index, days in enumerate(lengths, 1):
        month = index - 1 if leap and index > leap else index
        for day in range(1, days + 1):
            lunar = dict(
                year=year, month=month, day=day, is_leap_month=index == leap + 1 and leap != 0
            )
            from_solar = preview_fields(dict(SOLAR, date=civil.isoformat()))
            from_lunar = preview_fields(dict(BASE, calendar="lunar", lunar=lunar))
            assert from_solar["lunar"] == lunar
            assert from_lunar["solar"] == civil.isoformat()
            assert from_solar == from_lunar
            assert from_solar["can_create"] is False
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
    branch = preview_fields(dict(SOLAR, time=dict(kind="branch", branch=codes[clock])))
    assert branch["hour_branch"] == codes[clock]
    assert branch["time_precision"] == "branch"


@pytest.mark.parametrize("clock", ["23:00", "23:59", "00:00", "00:59", "ty_early", "ty_late"])
def test_ty_blocked(clock: str) -> None:
    time = (
        dict(kind="branch", branch=clock)
        if clock.startswith("ty")
        else dict(kind="exact", local=clock)
    )
    with pytest.raises(CalendarError, match="RULE_PENDING"):
        preview_fields(dict(SOLAR, time=time))


def test_no_guessing() -> None:
    payload = dict(SOLAR, time=dict(kind="unknown"))
    result = preview_fields(payload)
    assert result["hour_branch"] is None and result["time_precision"] == "unknown"
    assert result["warnings"] and not result["can_create"]
    assert preview_fields(dict(payload, nickname="Thử", context={"work": "other"})) == result


@pytest.mark.parametrize(
    ("change", "field", "code"),
    [
        ({"date": "2000-04-31"}, "date", "INVALID_DATE"),
        ({"date": "2023-02-29"}, "date", "INVALID_DATE"),
        ({"date": "2023-01-21"}, "date", "UNSUPPORTED_DATE"),
        ({"date": "2001-01-24"}, "date", "UNSUPPORTED_DATE"),
        ({"date": "2024-02-10"}, "date", "UNSUPPORTED_DATE"),
        ({"date": "20230122"}, "date", "INVALID_DATE"),
        ({"zone": "UTC"}, "zone", "VALIDATION_ERROR"),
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


@pytest.mark.parametrize(("year", "month"), [(2000, 2), (2023, 1), (2023, 3)])
def test_wrong_leap(year: int, month: int) -> None:
    lunar = dict(year=year, month=month, day=1, is_leap_month=True)
    with pytest.raises(CalendarError, match="INVALID_DATE"):
        preview_fields(dict(BASE, calendar="lunar", lunar=lunar))


@pytest.mark.parametrize(
    "change",
    [
        {"year": 2024},
        {"month": True},
        {"day": 1.0},
        {"is_leap_month": 0},
        {"day": 0},
        {"month": 13},
        {"day": 31},
        {"extra": 1},
    ],
)
def test_lunar_shape(change: dict[str, Any]) -> None:
    lunar = dict(year=2023, month=2, day=1, is_leap_month=False)
    with pytest.raises(CalendarError) as caught:
        preview_fields(dict(BASE, calendar="lunar", lunar={**lunar, **change}))
    assert caught.value.field == "lunar"
    assert caught.value.code == ("UNSUPPORTED_DATE" if "year" in change else "INVALID_DATE")


def test_year_and_identity_separate_from_calendar() -> None:
    result = preview_fields(SOLAR)
    assert result["calendar_version"] == "vn-fixture-2000-2023-v1"
    assert result["rules_version"] == "pending-d03"
    for year in (1900, 2100):
        assert preview_fields(dict(SOLAR, target_year=year, nickname="Mẫu")) == result
    for invalid_year in (None, 1899, 2101, 2027.0, "2027"):
        with pytest.raises(CalendarError, match="VALIDATION_ERROR"):
            preview_fields(dict(SOLAR, target_year=invalid_year))


@pytest.mark.parametrize(("clock", "label"), [("23:00", "Tý muộn"), ("00:00", "Tý sớm")])
def test_ty_estimated(clock: str, label: str) -> None:
    with pytest.raises(CalendarError, match="RULE_PENDING") as caught:
        preview_fields(dict(SOLAR, time=dict(kind="estimated", local=clock)))
    assert label in caught.value.message and caught.value.field == "time"
