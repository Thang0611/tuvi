"""S02 orchestration. Keep optional metadata outside the calendar input."""

from typing import Any

from src.domain import chart
from src.domain.calendar import CalendarError, preview_fields

_FIELDS = frozenset(
    {
        "calendar",
        "date",
        "lunar",
        "is_leap_month",
        "time",
        "zone",
        "sex",
        "target_year",
        "system",
        "nickname",
        "context",
    }
)
_CONTEXT = {
    "work": ("studying", "working", "other"),
    "relationship": ("single", "partnered", "other"),
}


def prepare(
    payload: dict[str, Any], *, chart_enabled: bool = False
) -> tuple[dict[str, Any], str | None, dict[str, str] | None]:
    if payload.keys() - _FIELDS:
        raise CalendarError("VALIDATION_ERROR", "body", "Thông tin có trường không được hỗ trợ.")
    birth = payload.copy()
    nickname = birth.pop("nickname", None)
    if "nickname" in payload and (
        not isinstance(nickname, str)
        or not nickname.strip()
        or len(nickname) > 60
        or not nickname.isprintable()
    ):
        raise CalendarError("VALIDATION_ERROR", "nickname", "Biệt danh cần từ 1 đến 60 ký tự.")
    context = birth.pop("context", None)
    if "context" in payload and (
        not isinstance(context, dict)
        or any(value not in _CONTEXT.get(key, ()) for key, value in context.items())
    ):
        raise CalendarError("VALIDATION_ERROR", "context", "Hãy kiểm tra bối cảnh đã chọn.")
    result = preview_fields(birth)
    if chart_enabled and chart.supports(birth):
        result.update(can_create=True, rules_version=chart.RULES_VERSION)
        result["warnings"].append("Mẫu tổng hợp minh họa, không phải lá số thật.")
    return {"input": birth, "result": result}, nickname, context
