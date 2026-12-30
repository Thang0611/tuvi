"""FR-15 synthetic fixtures and invariants for S04."""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from src.domain.periods import for_year


@pytest.fixture
def chart_facts() -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "contracts/examples/chart.json"
    facts: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    del facts["chart_version_id"]
    return facts


@pytest.mark.parametrize(
    ("year", "age", "minor", "first_star", "second_star"),
    [
        (2026, 4, "phu_mau", "phu_mau", "tat_ach"),
        (2027, 5, "phuc_duc", "menh", "thien_di"),
        (2028, 6, "dien_trach", "phuc_duc", "tai_bach"),
    ],
)
def test_each_year_has_its_own_layer(
    chart_facts: dict[str, Any], year: int, age: int, minor: str, first_star: str, second_star: str
) -> None:
    assert for_year(chart_facts, year) == {
        "year": year,
        "age": age,
        "period_id": f"fixture-s04-v1-{year}",
        "version": "fixture-s04-v1",
        "is_example": True,
        "direction": "forward",
        "major": {"palace_id": "menh", "start_age": 2, "end_age": 11},
        "minor": {"palace_id": minor},
        "stars": [
            {
                "palace_id": first_star,
                "name": "Lưu Thái Tuế",
                "kind": "transit",
                "brightness": "Bình",
            },
            {
                "palace_id": second_star,
                "name": "Lưu Lộc Tồn",
                "kind": "transit",
                "brightness": "Đắc",
            },
        ],
    }


def test_switching_years_preserves_original_chart_and_2027_stars(
    chart_facts: dict[str, Any],
) -> None:
    original = deepcopy(chart_facts)
    expected_stars = [
        {"palace_id": palace["id"], **star}
        for palace in original["palaces"]
        for star in palace["stars"]
        if star["kind"] == "transit"
    ]
    for year in (2026, 2028, 2027):
        layer = for_year(chart_facts, year)
        layer["stars"][0].clear()
        layer["major"].clear()
    assert for_year(chart_facts, 2027)["stars"] == expected_stars
    assert chart_facts == original


@pytest.mark.parametrize("year", [2025, 2029])
def test_year_outside_fixture_is_rejected(chart_facts: dict[str, Any], year: int) -> None:
    with pytest.raises(ValueError):
        for_year(chart_facts, year)


def test_altered_snapshot_is_rejected(chart_facts: dict[str, Any]) -> None:
    chart_facts["palaces"][0]["stars"][0]["name"] = "Mẫu sửa"
    with pytest.raises(ValueError) as error:
        for_year(chart_facts, 2027)
    assert "Mẫu sửa" not in str(error.value)
