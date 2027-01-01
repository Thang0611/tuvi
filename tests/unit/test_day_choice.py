from datetime import date, timedelta
from typing import Any

import pytest

from src.domain import lunar
from src.domain.day_calendar import TRUC, TU
from src.domain.day_choice import _TU_WORDS, WORKS, compare, day_marks, judge, relation, search
from src.domain.tool_error import ToolError
from src.domain.tools import TOOLS

START = date(2027, 1, 1)


def ask(work: str = "cuoi_hoi", days: int = 62, **more: object) -> dict[str, Any]:
    end = START + timedelta(days=days - 1)
    return search({"viec": work, "from": START.isoformat(), "to": end.isoformat(), **more})


def test_the_three_tools_are_behind_the_public_door() -> None:
    assert {"lich-thang", "tim-ngay", "so-ngay"} <= TOOLS.keys()


def test_62_days_are_taken_and_63_are_refused() -> None:
    found = ask(days=62)
    total = len(found["results"]) + len(found["chua_du"]) + len(found["loai"])
    assert total == 62 and found["status"] == "unverified"
    with pytest.raises(ToolError) as refused:
        ask(days=63)
    assert refused.value.field == "to"


@pytest.mark.parametrize("work", list(WORKS))
def test_days_with_fewer_obstacles_come_first_and_none_has_a_score(work: str) -> None:
    found = ask(work)
    order = [(len(day["can_tro"]), -len(day["ung_ho"])) for day in found["results"]]
    assert order and order == sorted(order)
    for day in found["results"]:
        assert "diem" not in day and not day["ky"]
        assert all(isinstance(item, str) and item for item in day["ung_ho"] + day["can_tro"])


def test_taboo_days_are_removed_before_ranking() -> None:
    found = ask()
    kept = {day["date"] for day in found["results"] + found["chua_du"]}
    for day in found["loai"]:
        assert day["ly_do"] and day["date"] not in kept
    for day in found["results"]:
        assert day["lunar"]["day"] not in {3, 5, 7, 13, 14, 18, 22, 23, 27}


def test_a_day_without_ground_stays_apart() -> None:
    found = ask("xuat_hanh")
    assert found["chua_du"]
    for day in found["chua_du"]:
        assert not day["du_can_cu"] and len(day["thieu"]) == 2
    clear = ask("xuat_hanh", khong_can_tro=True)
    assert not any(day["can_tro"] for day in clear["results"])
    assert clear["an_di"] + len(clear["results"]) == len(found["results"]) and clear["an_di"]
    assert clear["chua_du"] == found["chua_du"]


def test_the_birth_year_and_the_hour_are_named_factors() -> None:
    plain = judge(date(2027, 3, 17), "cuoi_hoi", None, None)
    # Ất Mùi: xung with a Sửu year.
    mine = judge(date(2027, 3, 17), "cuoi_hoi", 1997, 2)
    assert plain["tuoi"] is None and plain["gio"] is None
    assert mine["tuoi"] == {"nam_sinh": "Đinh Sửu", "quan_he": "xung", "tuoi_am": 31}
    assert mine["gio"] == {"chi": "Dần", "hoang_dao": True}
    assert set(mine["can_tro"]) - set(plain["can_tro"]) == {"Chi ngày xung với tuổi Sửu"}
    assert set(mine["ung_ho"]) - set(plain["ung_ho"]) == {"Giờ Dần hoàng đạo"}


def test_age_is_counted_by_lunar_year() -> None:
    before = judge(date(2027, 2, 5), "cuoi_hoi", 2000, None)
    after = judge(date(2027, 2, 6), "cuoi_hoi", 2000, None)
    assert lunar.to_lunar(date(2027, 2, 6)).year == 2027
    assert (before["tuoi"]["tuoi_am"], after["tuoi"]["tuoi_am"]) == (27, 28)


def test_branch_relations() -> None:
    assert relation(0, 6) == "xung"  # Tý, Ngọ
    assert relation(0, 1) == "lục hợp"  # Tý, Sửu
    assert relation(0, 4) == "tam hợp"  # Tý, Thìn
    assert relation(0, 7) == "hại"  # Tý, Mùi
    assert relation(0, 2) == "không xung hợp"


def test_the_classical_lists_by_solar_month() -> None:
    # Month 1 (Dần): Bính is Nguyệt đức, Tân its combination, Hợi both Kiếp sát and Lục hợp.
    assert "Nguyệt đức" in day_marks(1, 2, 0)
    assert "Nguyệt đức hợp" in day_marks(1, 7, 1)
    assert {"Kiếp sát", "Lục hợp với tháng"} <= day_marks(1, 1, 11)
    assert "Thiên xá" in day_marks(1, 4, 2)
    assert {"Tai sát", "Nguyệt hại"} <= day_marks(1, 0, 0) | day_marks(1, 1, 5)
    assert "Tứ phế" in day_marks(1, 6, 8)


def test_compare_keeps_the_order_and_shows_taboo_days() -> None:
    found = compare({"viec": "cuoi_hoi", "days": ["2027-03-17", "2027-03-10"]})
    assert [day["date"] for day in found["days"]] == ["2027-03-17", "2027-03-10"]
    assert found["days"][1]["ky"] == ["Tam nương", "Trực Thu"]


@pytest.mark.parametrize(
    "days",
    [
        ["2027-03-17"],
        ["2027-03-17", "2027-03-17"],
        ["2027-03-17", "2027-03-18", "2027-03-19", "2027-03-20"],
        ["2027-03-17", "2027-02-30"],
        None,
    ],
)
def test_compare_refuses_anything_but_two_or_three_different_days(days: object) -> None:
    with pytest.raises(ToolError) as refused:
        compare({"viec": "cuoi_hoi", "days": days})
    assert refused.value.field == "days"


@pytest.mark.parametrize(
    ("patch", "field"),
    [
        ({"viec": "x"}, "viec"),
        ({"viec": ["cuoi_hoi"]}, "viec"),
        ({"from": "2027-1-1"}, "from"),
        ({"from": "1899-12-31"}, "from"),
        ({"to": "2026-12-31"}, "to"),
        ({"khong_can_tro": "1"}, "khong_can_tro"),
        ({"nam_sinh_am": 1899}, "nam_sinh_am"),
        ({"gio": "25"}, "gio"),
    ],
)
def test_bad_input_names_its_field(patch: dict[str, Any], field: str) -> None:
    payload = {"viec": "cuoi_hoi", "from": "2027-01-01", "to": "2027-01-31", **patch}
    with pytest.raises(ToolError) as refused:
        search(payload)
    assert refused.value.field == field


def test_the_tables_cover_every_tu_and_work() -> None:
    assert len(_TU_WORDS) == len(TU)
    assert all(len(row) == len(WORKS) and set(row) <= set("+-.") for row in _TU_WORDS)
    assert all(set(work[2].split() + work[3].split()) <= set(TRUC) for work in WORKS.values())
