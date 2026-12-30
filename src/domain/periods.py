"""S04 synthetic period layers for the S03 snapshot, for local/test only."""

from typing import Any

from src.domain.chart import validate_chart

VERSION = "fixture-s04-v1"

# Illustrative ages, minor palace and transit destinations in S03 star order.
# No approved school, effective date or rule source is assigned to this fixture.
_YEARS = {
    2026: (4, "phu_mau", ("phu_mau", "tat_ach")),
    2027: (5, "phuc_duc", ("menh", "thien_di")),
    2028: (6, "dien_trach", ("phuc_duc", "tai_bach")),
}
SUPPORTED_YEARS = tuple(_YEARS)


def for_year(chart_facts: dict[str, Any], year: int) -> dict[str, Any]:
    """Return an independent layer for one supported year of the S03 fixture."""
    if type(year) is not int or year not in _YEARS:
        raise ValueError("Unsupported S04 fixture year")
    validate_chart(chart_facts)
    age, minor, positions = _YEARS[year]
    transits = [
        star
        for palace in chart_facts["palaces"]
        for star in palace["stars"]
        if star["kind"] == "transit"
    ]
    return {
        "year": year,
        "age": age,
        "period_id": f"{VERSION}-{year}",
        "version": VERSION,
        "is_example": True,
        "direction": "forward",
        "major": {"palace_id": "menh", "start_age": 2, "end_age": 11},
        "minor": {"palace_id": minor},
        "stars": [
            {"palace_id": palace_id, **star}
            for palace_id, star in zip(positions, transits, strict=True)
        ],
    }
