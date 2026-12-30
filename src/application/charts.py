"""Guest confirmation and immutable snapshot checks."""

from typing import Any

from src.domain import chart
from src.domain.calendar import CALENDAR_VERSION
from src.domain.rulesets import BUILTIN, RuleSet


class ChartError(Exception):
    """A rejected command must unwind the transaction, including any request key."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def check_access(state: str) -> None:
    if state == "missing":
        raise ChartError("NOT_FOUND")
    if state == "expired":
        raise ChartError("PREVIEW_EXPIRED")
    if state == "conflict":
        raise ChartError("IDEMPOTENCY_CONFLICT")
    if state != "ready":
        raise ValueError("Invalid chart state")


def confirmed_birth(
    data: dict[str, Any], expected: str, enabled: bool, served: bool = True
) -> dict[str, Any]:
    """served tells whether the confirmed rules version may still be used for new charts."""
    birth, result = data["input"], data["result"]
    if expected != result["rules_version"]:
        raise ChartError("RULES_CHANGED")
    if not enabled or result["can_create"] is not True:
        raise ChartError("RULE_PENDING")
    if not served or result["calendar_version"] != CALENDAR_VERSION:
        raise ChartError("RULES_CHANGED")
    if not chart.supports(birth) or "nickname" in birth or "context" in birth:
        raise ChartError("RULE_PENDING")
    return dict(birth)


def validate_snapshot(facts: dict[str, Any], rules: str, calendar: str) -> dict[str, Any]:
    chart.validate_chart(facts)
    if facts["rules_version"] != rules or facts["calendar_version"] != calendar:
        raise ValueError("Snapshot version mismatch")
    return facts


def snapshot(birth: dict[str, Any], ruleset: RuleSet = BUILTIN) -> dict[str, Any]:
    return validate_snapshot(chart.build_chart(birth, ruleset), ruleset.version, CALENDAR_VERSION)
