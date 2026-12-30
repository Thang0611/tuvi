"""Vietnamese lunar calendar at UTC+7. Expected values come from published calendars,
not from the implementation. See docs/tuvi/calendar.md for sources."""

from datetime import date, timedelta

import pytest

from src.domain import lunar

# First day of each month of lunar years 2000 and 2023, as cross-checked against USNO new
# moons and Vietnamese calendar tables for S02. The last date of each row is exclusive.
MONTH_STARTS = {
    (2000, 0): "2000-02-05 2000-03-06 2000-04-05 2000-05-04 2000-06-02 2000-07-02 "
    "2000-07-31 2000-08-29 2000-09-28 2000-10-27 2000-11-26 2000-12-26 2001-01-24",
    (2023, 2): "2023-01-22 2023-02-20 2023-03-22 2023-04-20 2023-05-19 2023-06-18 "
    "2023-07-18 2023-08-16 2023-09-15 2023-10-15 2023-11-13 2023-12-13 "
    "2024-01-11 2024-02-10",
}

# Solar date of lunar New Year in Vietnam. 1968, 1985 and 2007 differ from the Chinese calendar.
TET = {
    1900: "01-31", 1930: "01-30", 1945: "02-13", 1950: "02-17", 1960: "01-28",
    1968: "01-29", 1970: "02-06", 1975: "02-11", 1976: "01-31", 1977: "02-18",
    1978: "02-07", 1979: "01-28", 1980: "02-16", 1981: "02-05", 1982: "01-25",
    1983: "02-13", 1984: "02-02", 1985: "01-21", 1986: "02-09", 1987: "01-29",
    1988: "02-17", 1989: "02-06", 1990: "01-27", 1991: "02-15", 1992: "02-04",
    1993: "01-23", 1994: "02-10", 1995: "01-31", 1996: "02-19", 1997: "02-07",
    1998: "01-28", 1999: "02-16", 2000: "02-05", 2001: "01-24", 2002: "02-12",
    2003: "02-01", 2004: "01-22", 2005: "02-09", 2006: "01-29", 2007: "02-17",
    2008: "02-07", 2009: "01-26", 2010: "02-14", 2011: "02-03", 2012: "01-23",
    2013: "02-10", 2014: "01-31", 2015: "02-19", 2016: "02-08", 2017: "01-28",
    2018: "02-16", 2019: "02-05", 2020: "01-25", 2021: "02-12", 2022: "02-01",
    2023: "01-22", 2024: "02-10", 2025: "01-29", 2026: "02-17", 2027: "02-06",
    2028: "01-26", 2029: "02-13",
}  # fmt: skip

# Leap month of the lunar year in Vietnam, 0 when the year has none.
# 1984 (none), 1985 (2) and 1987 (7) differ from the Chinese calendar.
LEAP = {
    1984: 0, 1985: 2, 1987: 7, 1990: 5, 1993: 3, 1995: 8, 1998: 5, 2000: 0, 2001: 4,
    2004: 2, 2006: 7, 2009: 5, 2012: 4, 2014: 9, 2017: 6, 2020: 4, 2023: 2, 2024: 0,
    2025: 6, 2026: 0, 2028: 5,
}  # fmt: skip


def test_month_starts_match_the_verified_tables() -> None:
    for (year, leap), row in MONTH_STARTS.items():
        starts = [date.fromisoformat(item) for item in row.split()]
        for index, start in enumerate(starts[:-1], 1):
            month = index - 1 if leap and index > leap else index
            is_leap = bool(leap and index == leap + 1)
            length = (starts[index] - start).days
            assert lunar.to_lunar(start) == lunar.LunarDate(year, month, 1, is_leap)
            assert lunar.to_lunar(starts[index] - timedelta(days=1)) == lunar.LunarDate(
                year, month, length, is_leap
            )
            assert lunar.to_solar(year, month, 1, is_leap) == start
            assert lunar.month_length(year, month, is_leap) == length


@pytest.mark.parametrize("year", sorted(TET))
def test_new_year(year: int) -> None:
    first = date.fromisoformat(f"{year}-{TET[year]}")
    assert lunar.to_lunar(first) == lunar.LunarDate(year, 1, 1, False)
    assert lunar.to_solar(year, 1, 1, False) == first
    if year > lunar.MIN_YEAR:
        eve = lunar.to_lunar(first - timedelta(days=1))
        assert (eve.year, eve.month) == (year - 1, 12) and eve.day in (29, 30)


@pytest.mark.parametrize("year", sorted(LEAP))
def test_leap_month(year: int) -> None:
    assert lunar.leap_month(year) == LEAP[year]


def test_leap_month_boundaries() -> None:
    assert lunar.to_lunar(date(2023, 3, 21)) == lunar.LunarDate(2023, 2, 30, False)
    assert lunar.to_lunar(date(2023, 3, 22)) == lunar.LunarDate(2023, 2, 1, True)
    assert lunar.to_lunar(date(2023, 4, 19)) == lunar.LunarDate(2023, 2, 29, True)
    assert lunar.to_lunar(date(2023, 4, 20)) == lunar.LunarDate(2023, 3, 1, False)
    assert lunar.to_solar(2023, 2, 30, True) is None
    assert lunar.to_solar(2023, 3, 1, True) is None
    assert lunar.to_solar(2000, 2, 1, True) is None
    assert lunar.month_length(2000, 2, True) is None


def test_round_trip_over_the_supported_range() -> None:
    day = date(lunar.MIN_YEAR, 2, 1)
    previous = lunar.to_lunar(day - timedelta(days=1))
    assert previous == lunar.LunarDate(lunar.MIN_YEAR, 1, 1, False)
    checked = 0
    while day.year <= lunar.MAX_YEAR:
        value = lunar.to_lunar(day)
        assert lunar.to_solar(value.year, value.month, value.day, value.leap) == day
        # A lunar day follows the previous one or starts a month of 29 or 30 days.
        if value.day == 1:
            assert previous.day in (29, 30)
        else:
            assert (value.year, value.month, value.leap, value.day - 1) == (
                previous.year,
                previous.month,
                previous.leap,
                previous.day,
            )
        previous = value
        day += timedelta(days=1)
        checked += 1
    assert checked > 73000


def test_stems_and_branches() -> None:
    # Published almanac values for well-known days.
    assert lunar.day_stem_branch(date(2000, 1, 1)) == (4, 6)  # Mậu Ngọ
    assert lunar.day_stem_branch(date(2023, 1, 22)) == (6, 4)  # Canh Thìn
    assert lunar.day_stem_branch(date(2024, 2, 10)) == (0, 4)  # Giáp Thìn
    assert lunar.day_stem_branch(date(2025, 1, 29)) == (4, 10)  # Mậu Tuất
    assert lunar.year_stem_branch(2023) == (9, 3)  # Quý Mão
    assert lunar.year_stem_branch(2024) == (0, 4)  # Giáp Thìn
    assert lunar.year_stem_branch(1984) == (0, 0)  # Giáp Tý
    # Month 1 of a Giáp or Kỷ year is Bính Dần, of an Ất or Canh year Mậu Dần.
    assert lunar.month_stem_branch(2024, 1) == (2, 2)
    assert lunar.month_stem_branch(2025, 1) == (4, 2)
    assert lunar.month_stem_branch(2023, 1) == (0, 2)  # Giáp Dần
    assert lunar.month_stem_branch(2023, 12) == (1, 1)  # Ất Sửu
    # The Tý hour of a Giáp or Kỷ day is Giáp Tý; of a Canh day Bính Tý.
    assert lunar.hour_stem(0, 0) == 0
    assert lunar.hour_stem(5, 0) == 0
    assert lunar.hour_stem(6, 0) == 2
    assert lunar.hour_stem(6, 11) == 3  # Đinh Hợi
    assert lunar.label(9, 3) == "Quý Mão"


def test_out_of_range_dates_are_rejected() -> None:
    with pytest.raises(ValueError):
        lunar.to_lunar(date(lunar.MIN_YEAR, 1, 30))
    with pytest.raises(ValueError):
        lunar.to_lunar(date(lunar.MAX_YEAR + 1, 1, 1))
    with pytest.raises(ValueError):
        lunar.to_solar(lunar.MIN_YEAR - 1, 12, 1, False)
