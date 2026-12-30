"""Vietnamese lunisolar calendar computed at UTC+7.

Astronomical method published by Hồ Ngọc Đức (after Jean Meeus, Astronomical Algorithms):
a month starts on the local day of the new moon, month 11 contains the winter solstice and
the leap month is the first month without a major solar term. Pure functions, no I/O.
"""

import math
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

MIN_YEAR, MAX_YEAR = 1900, 2100
_FIRST, _LAST = date(MIN_YEAR, 1, 31), date(MAX_YEAR, 12, 31)
_TZ = 7.0
_SYNODIC = 29.530588853
_EPOCH = 2415021.076998695  # new moon of 1900-01-01
_RAD = math.pi / 180
_ORDINAL_TO_JDN = 1721425  # date.toordinal() + this = Julian day number

STEMS = ("Giáp", "Ất", "Bính", "Đinh", "Mậu", "Kỷ", "Canh", "Tân", "Nhâm", "Quý")
BRANCHES = ("Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi")


@dataclass(frozen=True)
class LunarDate:
    year: int
    month: int
    day: int
    leap: bool


def jdn(day: date) -> int:
    return day.toordinal() + _ORDINAL_TO_JDN


def _new_moon(k: int) -> float:
    """Julian date (UT) of the k-th new moon after 1900-01-01."""
    t = k / 1236.85
    t2, t3 = t * t, t * t * t
    jd = 2415020.75933 + 29.53058868 * k + 0.0001178 * t2 - 0.000000155 * t3
    jd += 0.00033 * math.sin((166.56 + 132.87 * t - 0.009173 * t2) * _RAD)
    m = (359.2242 + 29.10535608 * k - 0.0000333 * t2 - 0.00000347 * t3) * _RAD
    mpr = (306.0253 + 385.81691806 * k + 0.0107306 * t2 + 0.00001236 * t3) * _RAD
    f = (21.2964 + 390.67050646 * k - 0.0016528 * t2 - 0.00000239 * t3) * _RAD
    c = (0.1734 - 0.000393 * t) * math.sin(m) + 0.0021 * math.sin(2 * m)
    c += -0.4068 * math.sin(mpr) + 0.0161 * math.sin(2 * mpr) - 0.0004 * math.sin(3 * mpr)
    c += 0.0104 * math.sin(2 * f) - 0.0051 * math.sin(m + mpr) - 0.0074 * math.sin(m - mpr)
    c += 0.0004 * math.sin(2 * f + m) - 0.0004 * math.sin(2 * f - m)
    c += -0.0006 * math.sin(2 * f + mpr) + 0.0010 * math.sin(2 * f - mpr)
    c += 0.0005 * math.sin(2 * mpr + m)
    if t < -11:
        delta = 0.001 + 0.000839 * t + 0.0002261 * t2 - 0.00000845 * t3 - 0.000000081 * t * t3
    else:
        delta = -0.000278 + 0.000265 * t + 0.000262 * t2
    return jd + c - delta


@lru_cache(maxsize=4096)
def _new_moon_day(k: int) -> int:
    """Julian day number of the local civil day on which the k-th new moon falls."""
    return math.floor(_new_moon(k) + 0.5 + _TZ / 24)


def _sun_segment(day_number: int) -> int:
    """Index 0-11 of the 30-degree arc of solar longitude at local midnight starting the day."""
    t = (day_number - 0.5 - _TZ / 24 - 2451545.0) / 36525
    t2 = t * t
    m = (357.52910 + 35999.05030 * t - 0.0001559 * t2 - 0.00000048 * t * t2) * _RAD
    longitude = 280.46645 + 36000.76983 * t + 0.0003032 * t2
    longitude += (1.914600 - 0.004817 * t - 0.000014 * t2) * math.sin(m)
    longitude += (0.019993 - 0.000101 * t) * math.sin(2 * m) + 0.000290 * math.sin(3 * m)
    return math.floor(longitude % 360 / 30)


def _lunation(number: int) -> int:
    """Index of the lunar month containing a day number.

    The mean-motion estimate can be one lunation off near a month boundary, so settle it
    against the computed new moons instead of trusting a single correction.
    """
    k = math.floor((number - _EPOCH) / _SYNODIC) + 1
    while _new_moon_day(k) > number:
        k -= 1
    while _new_moon_day(k + 1) <= number:
        k += 1
    return k


@lru_cache(maxsize=512)
def _month11(year: int) -> int:
    """Day number of the first day of lunar month 11 that ends in the given solar year."""
    k = _lunation(jdn(date(year, 12, 31)))
    start = _new_moon_day(k)
    return _new_moon_day(k - 1) if _sun_segment(start) >= 9 else start


@lru_cache(maxsize=512)
def _leap_offset(a11: int) -> int:
    """Number of months after month 11 at which the leap month starts."""
    k = math.floor((a11 - _EPOCH) / _SYNODIC + 0.5)
    index = 1
    arc = _sun_segment(_new_moon_day(k + index))
    while True:
        last = arc
        index += 1
        arc = _sun_segment(_new_moon_day(k + index))
        if arc == last or index >= 14:
            return index - 1


def to_lunar(day: date) -> LunarDate:
    if not _FIRST <= day <= _LAST:
        raise ValueError("Date outside the supported calendar range")
    number = jdn(day)
    start = _new_moon_day(_lunation(number))
    a11 = _month11(day.year)
    b11 = a11
    if a11 >= start:
        year = day.year
        a11 = _month11(day.year - 1)
    else:
        year = day.year + 1
        b11 = _month11(day.year + 1)
    diff = (start - a11) // 29
    leap = False
    month = diff + 11
    if b11 - a11 > 365:
        offset = _leap_offset(a11)
        if diff >= offset:
            month = diff + 10
            leap = diff == offset
    if month > 12:
        month -= 12
    if month >= 11 and diff < 4:
        year -= 1
    return LunarDate(year, month, number - start + 1, leap)


def _month_start(year: int, month: int, leap: bool) -> int | None:
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise ValueError("Lunar year outside the supported calendar range")
    if not 1 <= month <= 12:
        return None
    if month < 11:
        a11, b11 = _month11(year - 1), _month11(year)
    else:
        a11, b11 = _month11(year), _month11(year + 1)
    k = math.floor(0.5 + (a11 - _EPOCH) / _SYNODIC)
    offset = (month - 11) % 12
    if b11 - a11 > 365:
        leap_offset = _leap_offset(a11)
        leap_month = (leap_offset - 2) % 12 or 12
        if leap and month != leap_month:
            return None
        if leap or offset >= leap_offset:
            offset += 1
    elif leap:
        return None
    return _new_moon_day(k + offset)


def month_length(year: int, month: int, leap: bool) -> int | None:
    start = _month_start(year, month, leap)
    if start is None:
        return None
    return _new_moon_day(_lunation(start) + 1) - start


def to_solar(year: int, month: int, day: int, leap: bool) -> date | None:
    """Return the civil date, or None when the lunar date does not exist."""
    start = _month_start(year, month, leap)
    length = month_length(year, month, leap)
    if start is None or length is None or not 1 <= day <= length:
        return None
    result = date.fromordinal(start + day - 1 - _ORDINAL_TO_JDN)
    if result > _LAST:
        raise ValueError("Date outside the supported calendar range")
    return result


def leap_month(year: int) -> int:
    """Leap month number of the lunar year, 0 when it has none."""
    for month in range(1, 13):
        if _month_start(year, month, True) is not None:
            return month
    return 0


def year_stem_branch(year: int) -> tuple[int, int]:
    return (year + 6) % 10, (year + 8) % 12


def month_stem_branch(year: int, month: int) -> tuple[int, int]:
    return (year_stem_branch(year)[0] * 2 + month + 1) % 10, (month + 1) % 12


def day_stem_branch(day: date) -> tuple[int, int]:
    number = jdn(day)
    return (number + 9) % 10, (number + 1) % 12


def hour_stem(day_stem: int, hour_branch: int) -> int:
    return (day_stem * 2 + hour_branch) % 10


def label(stem: int, branch: int) -> str:
    return f"{STEMS[stem]} {BRANCHES[branch]}"
