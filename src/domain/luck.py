"""Periods of a whole life for one birth: ten years, single years, lunar months and days.

The ten-year and yearly periods come from the engine that casts charts. The palace of a month and
of a day follow the first of the three ways in "Tử vi đẩu số tân biên", the one that book calls
usual and "Tử vi hàm số" gives alone (register items N04 and N05). A leap month has the palace of
its number. No score: there is no approved table of weights.
"""

from datetime import date, timedelta
from typing import Any

from src.domain import day_calendar, lunar
from src.domain.calendar import CALENDAR_VERSION, CalendarError, resolve
from src.domain.day_choice import chosen_day, relation
from src.domain.lunar import label, year_stem_branch
from src.domain.points.year import year_reading
from src.domain.rulesets import BUILTIN
from src.domain.tool_error import ToolError
from src.domain.tuvi_engine import MAX_AGE, cast, period

VERSION = f"van-han-2+{BUILTIN.version}"
_BIRTH = ("calendar", "date", "is_leap_month", "lunar", "time", "sex")


def first_month(minor: int, month: int, hour: int) -> int:
    """Palace of the first month: back from the yearly palace to the birth month, on to the hour."""
    return (minor - (month - 1) + hour) % 12


def months_of(year: int) -> list[tuple[int, bool]]:
    leap = lunar.leap_month(year)
    return (
        [(m, False) for m in range(1, 13) if m != leap]
        if not leap
        else [
            pair
            for m in range(1, 13)
            for pair in ([(m, False), (m, True)] if m == leap else [(m, False)])
        ]
    )


def _month(value: Any, year: int) -> tuple[int, bool] | None:
    if value is None:
        return None
    if (
        not isinstance(value, dict)
        or value.keys() != {"month", "leap"}
        or type(value["month"]) is not int
        or type(value["leap"]) is not bool
        or (value["month"], value["leap"]) not in months_of(year)
    ):
        raise ToolError("Năm này không có tháng đó. Bạn hãy chọn lại tháng.", "month")
    return value["month"], value["leap"]


def _seat(palace: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": palace["id"],
        "name": palace["name"],
        "branch": palace["branch"],
        "stars": [star["name"] for star in palace["stars"] if star["kind"] == "major"],
    }


def month_seats(facts: dict[str, Any], layer: dict[str, Any]) -> list[dict[str, Any]]:
    """The lunar months of a year, each with the days it covers and the index of its palace."""
    year, basis = layer["year"], facts["basis"]
    minor = next(
        index
        for index, palace in enumerate(facts["palaces"])
        if palace["id"] == layer["minor"]["palace_id"]
    )
    start = first_month(minor, basis["month"], basis["hour"])
    months = []
    for month, leap in months_of(year):
        opens = lunar.to_solar(year, month, 1, leap)
        length = lunar.month_length(year, month, leap)
        if opens is None or length is None:
            continue
        months.append(
            {
                "month": month,
                "leap": leap,
                "from": opens.isoformat(),
                "to": (opens + timedelta(days=length - 1)).isoformat(),
                "seat": start + month - 1,
            }
        )
    return months


def luck(payload: dict[str, Any]) -> dict[str, Any]:
    if not payload.keys() <= {*_BIRTH, "zone", "year", "month"}:
        raise ToolError("Dữ liệu gửi lên không hợp lệ.")
    year = payload.get("year")
    if type(year) is not int or not lunar.MIN_YEAR <= year <= lunar.MAX_YEAR:
        raise ToolError("Hãy chọn năm xem từ 1900 đến 2100.", "year")
    birth = {key: payload[key] for key in (*_BIRTH, "zone") if key in payload}
    try:
        found = resolve({**birth, "system": "tuvi", "target_year": year})
    except CalendarError as exc:
        field = "year" if exc.field == "target_year" else exc.field
        raise ToolError(exc.message, field, exc.code) from None
    if found.basis is None:
        raise ToolError("Cần giờ sinh để tính vận hạn.", "time")
    wanted = _month(payload.get("month"), year)
    facts = cast(found.basis, year, calendar_version=CALENDAR_VERSION)
    palaces = facts["palaces"]
    ids = [palace["id"] for palace in palaces]
    born = found.basis.lunar_year

    def place(index: int) -> dict[str, Any]:
        return _seat(palaces[index % 12])

    current = period(facts, year)
    age = current["age"]
    decades = sorted(
        (
            {
                **palace["major_period"],
                "start_year": born + palace["major_period"]["start_age"] - 1,
                "end_year": born + palace["major_period"]["end_age"] - 1,
                "palace": place(index),
                "now": palace["major_period"]["start_age"]
                <= age
                <= palace["major_period"]["end_age"],
            }
            for index, palace in enumerate(palaces)
        ),
        key=lambda item: item["start_age"],
    )
    # The ten years around the chosen one, or the years before the first ten-year period.
    first, last = current["major"]["start_age"], min(current["major"]["end_age"], MAX_AGE)
    years = []
    for turn in range(first, last + 1):
        one = born + turn - 1
        if one > lunar.MAX_YEAR:
            break
        layer = period(facts, one)
        years.append(
            {
                "year": one,
                "age": turn,
                "can_chi": label(*year_stem_branch(one)),
                "palace": place(ids.index(layer["minor"]["palace_id"])),
            }
        )
    seats = month_seats(facts, current)
    months, days = [], []
    for row in seats:
        month, leap, opens = row["month"], row["leap"], date.fromisoformat(row["from"])
        months.append(
            {
                "month": month,
                "leap": leap,
                "can_chi": label(*lunar.month_stem_branch(year, month)),
                "from": row["from"],
                "to": row["to"],
                "palace": place(row["seat"]),
            }
        )
        if (month, leap) == wanted:
            days = [
                {
                    "day": day + 1,
                    "date": (opens + timedelta(days=day)).isoformat(),
                    "can_chi": label(*lunar.day_stem_branch(opens + timedelta(days=day))),
                    "palace": place(row["seat"] + day),
                }
                for day in range((date.fromisoformat(row["to"]) - opens).days + 1)
            ]
    return {
        "version": VERSION,
        "calendar_version": CALENDAR_VERSION,
        "status": "unverified",
        "year": year,
        "age": age,
        "can_chi": current["can_chi"],
        "warnings": list(found.warnings),
        "birth": {
            "solar": found.civil.isoformat(),
            "lunar_year": born,
            "polarity": facts["heaven"]["polarity"],
            "cuc": facts["heaven"]["cuc"],
        },
        "major": {
            "start_age": current["major"]["start_age"],
            "end_age": current["major"]["end_age"],
            "palace": place(ids.index(current["major"]["palace_id"])),
        },
        "minor": place(ids.index(current["minor"]["palace_id"])),
        "decades": decades,
        "years": years,
        "months": months,
        "days": days,
        "reading": year_reading(facts, current, seats),
    }


def personal_day(payload: dict[str, Any]) -> dict[str, Any]:
    """One day for one chart: the palaces it opens, and what the folk calendar says of it."""
    if not payload.keys() <= {*_BIRTH, "zone", "on"}:
        raise ToolError("Dữ liệu gửi lên không hợp lệ.")
    on: date = chosen_day(payload.get("on"), "on")
    moon = lunar.to_lunar(on)
    asked = {key: value for key, value in payload.items() if key != "on"}
    try:
        whole = luck(
            {**asked, "year": moon.year, "month": {"month": moon.month, "leap": moon.leap}}
        )
    except ToolError as exc:
        # The viewed year is not something the visitor typed here.
        raise ToolError(exc.message, "on" if exc.field == "year" else exc.field, exc.code) from None
    if on.isoformat() < whole["birth"]["solar"]:
        raise ToolError("Ngày xem phải từ ngày sinh trở đi.", "on")
    month = next(
        row for row in whole["months"] if (row["month"], row["leap"]) == (moon.month, moon.leap)
    )
    day = whole["days"][moon.day - 1]
    info = day_calendar.day_info(on)
    born = whole["birth"]["lunar_year"]
    branch = year_stem_branch(born)[1]
    return {
        "version": f"{VERSION}+{day_calendar.DAY_VERSION}",
        "status": "unverified",
        "on": on.isoformat(),
        "info": info,
        "age": whole["age"],
        "born": label(*year_stem_branch(born)),
        "relation": relation(branch, lunar.day_stem_branch(on)[1]),
        "day": day["palace"],
        "month": month["palace"],
        "year": whole["minor"],
        "major": whole["major"],
        "warnings": whole["warnings"],
    }


TOOLS = {"van-han": luck, "ngay-ca-nhan": personal_day}
