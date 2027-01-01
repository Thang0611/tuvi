from datetime import date, timedelta
from typing import Any

import pytest

from src.domain.luck import first_month, luck, months_of, personal_day
from src.domain.tool_error import ToolError

BIRTH: dict[str, Any] = {
    "calendar": "solar",
    "date": "1991-05-17",
    "is_leap_month": False,
    "zone": "Asia/Ho_Chi_Minh",
    "sex": "male",
    "time": {"kind": "exact", "local": "09:20"},
}


def test_first_month_by_hand() -> None:
    # Yearly palace Tuất, born in the fifth month: back four to Ngọ. Hour Dần: on two to Thân.
    assert first_month(10, 5, 2) == 8
    # First month and hour Tý: the yearly palace itself.
    assert first_month(3, 1, 0) == 3


def test_decades_touch_and_years_belong_to_one() -> None:
    found = luck({**BIRTH, "year": 2027})
    decades = found["decades"]
    assert len(decades) == 12 and sum(item["now"] for item in decades) == 1
    for before, after in zip(decades, decades[1:], strict=False):
        assert after["start_age"] == before["end_age"] + 1
    now = next(item for item in decades if item["now"])
    assert found["age"] == 37 and now["start_age"] <= 37 <= now["end_age"]
    assert [row["age"] for row in found["years"]] == list(
        range(now["start_age"], now["end_age"] + 1)
    )
    # Two ages on either side of a border are in two periods.
    edge = now["end_year"]
    one, other = luck({**BIRTH, "year": edge}), luck({**BIRTH, "year": edge + 1})
    assert one["major"]["end_age"] + 1 == other["major"]["start_age"]


def test_a_leap_month_is_its_own_and_has_the_palace_of_its_number() -> None:
    # 2025 has a leap sixth month.
    assert (6, True) in months_of(2025) and len(months_of(2025)) == 13
    found = luck({**BIRTH, "year": 2025, "month": {"month": 6, "leap": True}})
    plain = luck({**BIRTH, "year": 2025, "month": {"month": 6, "leap": False}})
    six = [row for row in found["months"] if row["month"] == 6]
    assert [row["leap"] for row in six] == [False, True]
    assert six[0]["palace"] == six[1]["palace"] and six[0]["from"] != six[1]["from"]
    assert found["days"][0]["date"] == six[1]["from"] and plain["days"][0]["date"] == six[0]["from"]
    days = [date.fromisoformat(row["date"]) for row in found["days"]]
    assert days[-1].isoformat() == six[1]["to"] and len(days) in {29, 30}
    assert all(b - a == timedelta(days=1) for a, b in zip(days, days[1:], strict=False))


def test_months_follow_each_other_without_a_gap() -> None:
    rows = luck({**BIRTH, "year": 2025})["months"]
    for before, after in zip(rows, rows[1:], strict=False):
        assert date.fromisoformat(after["from"]) == date.fromisoformat(before["to"]) + timedelta(1)
    assert rows[0]["from"] == "2025-01-29"  # Tết


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"year": 1990}, "year"),
        ({"year": "2027"}, "year"),
        ({"year": 2027, "time": {"kind": "unknown"}}, "time"),
        ({"year": 2027, "month": {"month": 6, "leap": True}}, "month"),
        ({"year": 2027, "date": "1991-02-30"}, "date"),
        ({"year": 2027, "extra": 1}, "body"),
    ],
)
def test_what_is_wrong_names_its_field(change: dict[str, Any], field: str) -> None:
    with pytest.raises(ToolError) as caught:
        luck({**BIRTH, **change})
    assert caught.value.field == field


def test_a_personal_day_agrees_with_the_month_it_is_in() -> None:
    day = personal_day({**BIRTH, "on": "2027-02-06"})
    # Tết of Đinh Mùi: the first day of the first month.
    assert (day["info"]["lunar"]["month"], day["info"]["lunar"]["day"]) == (1, 1)
    whole = luck({**BIRTH, "year": 2027, "month": {"month": 1, "leap": False}})
    assert day["day"] == whole["days"][0]["palace"] and day["year"] == whole["minor"]
    assert day["month"] == whole["months"][0]["palace"] == day["day"]
    # Tân Mùi met a day of Dần: nothing named between the two.
    assert day["born"] == "Tân Mùi" and day["age"] == 37
    # The day before belongs to the old year, its palace and its age.
    before = personal_day({**BIRTH, "on": "2027-02-05"})
    assert before["age"] == 36 and before["year"] != day["year"]


@pytest.mark.parametrize(
    ("on", "field"),
    [("1991-05-16", "on"), ("1980-01-01", "on"), ("2027-02-30", "on"), (None, "on")],
)
def test_a_personal_day_names_the_box_to_correct(on: Any, field: str) -> None:
    with pytest.raises(ToolError) as caught:
        personal_day({**BIRTH, "on": on})
    assert caught.value.field == field
