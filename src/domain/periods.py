"""Period layer of one viewing year for a stored chart snapshot."""

from typing import Any

from src.domain.chart import validate_chart
from src.domain.luck import month_seats
from src.domain.points.year import year_reading
from src.domain.rulesets import BUILTIN, RuleSet
from src.domain.tuvi_engine import period

VERSION = BUILTIN.version


def for_year(chart_facts: dict[str, Any], year: int, ruleset: RuleSet = BUILTIN) -> dict[str, Any]:
    """Return the layer for a year within the life span of the chart, else raise ValueError."""
    validate_chart(chart_facts)
    return period(chart_facts, year, ruleset)


def read_year(chart_facts: dict[str, Any], year: int, ruleset: RuleSet = BUILTIN) -> dict[str, Any]:
    """The layer of a year together with what it says in everyday words."""
    layer = for_year(chart_facts, year, ruleset)
    return {**layer, "reading": year_reading(chart_facts, layer, month_seats(chart_facts, layer))}
