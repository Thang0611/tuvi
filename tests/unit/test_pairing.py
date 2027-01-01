"""S15 and S17 facts between two charts. No database, no score."""

from itertools import combinations
from typing import Any

from src.domain.pairing import TOPICS, Person, pairs
from src.domain.tuvi_rules import PALACES


def person(seat: int, stem: int, branch: int) -> Person:
    palaces: list[dict[str, Any]] = [
        {
            "id": ident,
            "name": name,
            "branch": str(index),
            "body": index == 4,
            "stars": [{"name": f"{name} {seat}", "brightness": None}],
        }
        for index, (ident, name) in enumerate(PALACES)
    ]
    return Person(seat, stem, branch, tuple(palaces))


def test_five_people_are_ten_different_pairs() -> None:
    people = [person(seat, seat, seat) for seat in (3, 1, 5, 2, 4)]
    made = pairs(people, "ban_be")
    assert [(one["a"], one["b"]) for one in made] == list(combinations(range(1, 6), 2))
    assert len(pairs(people[:2], "ban_be")) == 1


def test_facts_of_two_years() -> None:
    # Giáp Tý and Kỷ Sửu: the stems combine, the branches are a six-combination.
    (one,) = pairs([person(1, 0, 0), person(2, 5, 1)], "tinh_yeu")
    assert one["stem"] == {"a": "Giáp", "b": "Kỷ", "relations": ["can_hop"]}
    assert one["branch"] == {"a": "Tý", "b": "Sửu", "relations": ["luc_hop"]}
    # Hải Trung Kim and Tích Lịch Hỏa: fire overcomes metal, and fire is B.
    assert one["element"]["a"] == {"name": "Hải Trung Kim", "element": "Kim"}
    assert (one["element"]["kind"], one["element"]["by"]) == ("khac", "b")
    assert [topic["id"] for topic in one["topics"]] == list(TOPICS)
    assert len(one["topics"]) == 11
    attraction = one["topics"][0]
    assert [palace["name"] for palace in attraction["a"]] == ["Phu Thê"]
    assert attraction["b"][0]["stars"] == [{"name": "Phu Thê 2", "brightness": None}]
    timing = next(topic for topic in one["topics"] if topic["id"] == "thoi_diem")
    assert [palace["body"] for palace in timing["a"]] == [True]


def test_branches_that_clash_harm_punish_and_repeat() -> None:
    def between(a: int, b: int) -> list[str]:
        (one,) = pairs([person(1, 0, a), person(2, 0, b)], "ban_be")
        return list(one["branch"]["relations"])

    assert between(0, 6) == ["luc_xung"]
    assert between(0, 7) == ["luc_hai"]
    assert between(0, 3) == ["tuong_hinh"]
    assert between(8, 4) == ["tam_hop"]
    assert between(4, 4) == ["cung_chi", "tu_hinh"]
    assert between(0, 0) == ["cung_chi"]
    assert between(5, 8) == ["luc_hop", "tuong_hinh"]


def test_swapping_a_and_b_keeps_the_facts() -> None:
    first, second = (3, 7), (8, 2)
    (one,) = pairs([person(1, *first), person(2, *second)], "quan_ly")
    (other,) = pairs([person(1, *second), person(2, *first)], "quan_ly")
    for key in ("stem", "branch"):
        assert one[key]["relations"] == other[key]["relations"]
        assert (one[key]["a"], one[key]["b"]) == (other[key]["b"], other[key]["a"])
    assert one["element"]["kind"] == other["element"]["kind"]
    assert {one["element"]["by"], other["element"]["by"]} in ({"a", "b"}, {None})
