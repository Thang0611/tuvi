"""S02 local preview only. See docs/tuvi/calendar-s02.md for fixture provenance."""

import re
from calendar import monthrange
from datetime import date, timedelta
from typing import Any

CALENDAR_VERSION = "vn-fixture-2000-2023-v1"
_BRANCHES = ("suu", "dan", "mao", "thin", "ti", "ngo", "mui", "than", "dau", "tuat", "hoi")
# Local civil dates of new moons. The final date in each row is exclusive.
_STARTS = (
    (
        2000,
        0,
        "2000-02-05 2000-03-06 2000-04-05 2000-05-04 2000-06-02 2000-07-02 "
        "2000-07-31 2000-08-29 2000-09-28 2000-10-27 2000-11-26 2000-12-26 2001-01-24",
    ),
    (
        2023,
        2,
        "2023-01-22 2023-02-20 2023-03-22 2023-04-20 2023-05-19 2023-06-18 "
        "2023-07-18 2023-08-16 2023-09-15 2023-10-15 2023-11-13 2023-12-13 "
        "2024-01-11 2024-02-10",
    ),
)


def _index() -> dict[tuple[int, int, bool], tuple[date, date]]:
    months = {}
    for year, leap, dates in _STARTS:
        starts = [date.fromisoformat(item) for item in dates.split()]
        for index, start in enumerate(starts[:-1], 1):
            month = index - 1 if leap and index > leap else index
            months[year, month, bool(leap and index == leap + 1)] = start, starts[index]
    return months


_MONTHS = _index()


class CalendarError(ValueError):
    def __init__(self, code: str, field: str, message: str) -> None:
        super().__init__(code)
        self.code, self.field, self.message = code, field, message


def _unsupported(field: str) -> CalendarError:
    return CalendarError(
        "UNSUPPORTED_DATE", field, "Lịch thử nghiệm chỉ hỗ trợ năm âm 2000 và 2023."
    )


def _solar(payload: dict[str, Any]) -> tuple[date, dict[str, Any]]:
    value = payload.get("date")
    if (
        "lunar" in payload
        or payload.get("is_leap_month") is not False
        or not isinstance(value, str)
        or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
    ):
        raise CalendarError("INVALID_DATE", "date", "Hãy nhập ngày dương hợp lệ.")
    year, month, day = map(int, value.split("-"))
    if not year or not 1 <= month <= 12:
        raise CalendarError("INVALID_DATE", "date", "Hãy kiểm tra lại năm và tháng sinh.")
    limit = monthrange(year, month)[1]
    if not 1 <= day <= limit:
        raise CalendarError(
            "INVALID_DATE", "date", f"Tháng {month} có {limit} ngày. Hãy kiểm tra lại ngày sinh."
        )
    civil = date(year, month, day)
    for (year, month, leap), (start, end) in _MONTHS.items():
        if start <= civil < end:
            return civil, dict(
                year=year, month=month, day=(civil - start).days + 1, is_leap_month=leap
            )
    raise _unsupported("date")


def _lunar(payload: dict[str, Any]) -> tuple[date, dict[str, Any]]:
    value = payload.get("lunar")
    if (
        "date" in payload
        or "is_leap_month" in payload
        or not isinstance(value, dict)
        or value.keys() != {"year", "month", "day", "is_leap_month"}
        or any(type(value[key]) is not int for key in ("year", "month", "day"))
        or type(value["is_leap_month"]) is not bool
        or not 1 <= value["month"] <= 12
        or not 1 <= value["day"] <= 30
    ):
        raise CalendarError("INVALID_DATE", "lunar", "Hãy kiểm tra ngày âm và cờ tháng nhuận.")
    year = value["year"]
    if not any(year == row[0] for row in _STARTS):
        raise _unsupported("lunar")
    span = _MONTHS.get((year, value["month"], value["is_leap_month"]))
    if span is None:
        raise CalendarError(
            "INVALID_DATE", "lunar", "Tháng nhuận này không tồn tại trong năm đã chọn."
        )
    start, end = span
    if value["day"] > (end - start).days:
        raise CalendarError("INVALID_DATE", "lunar", "Tháng âm này chỉ có 29 ngày.")
    return start + timedelta(days=value["day"] - 1), value.copy()


def _branch(time: Any) -> str | None:
    invalid = CalendarError(
        "INVALID_TIME", "time", "Hãy kiểm tra giờ sinh hoặc chọn chưa biết giờ."
    )
    if not isinstance(time, dict):
        raise invalid
    if time == {"kind": "unknown"}:
        return None
    if time.get("kind") in ("exact", "estimated") and time.keys() == {"kind", "local"}:
        clock = time["local"]
        if not isinstance(clock, str) or not re.fullmatch(
            r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock
        ):
            raise invalid
        hour = int(clock[:2])
        if 1 <= hour < 23:
            return _BRANCHES[(hour - 1) // 2]
        branch = "ty_early" if hour == 0 else "ty_late"
    elif time.get("kind") == "branch" and time.keys() == {"kind", "branch"}:
        branch = time["branch"]
        if isinstance(branch, str) and branch in _BRANCHES:
            return branch
    else:
        raise invalid
    if branch not in ("ty_early", "ty_late"):
        raise invalid
    label = "Tý sớm" if branch == "ty_early" else "Tý muộn"
    raise CalendarError("RULE_PENDING", "time", f"Quy tắc giờ {label} đang chờ duyệt D03.")


def preview_fields(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate calculation inputs only. The API validates optional profile metadata."""
    if payload.get("zone") != "Asia/Ho_Chi_Minh":
        raise CalendarError("VALIDATION_ERROR", "zone", "Chỉ hỗ trợ giờ địa phương Việt Nam.")
    if payload.get("sex") not in ("male", "female"):
        raise CalendarError("VALIDATION_ERROR", "sex", "Hãy chọn giới tính.")
    year = payload.get("target_year")
    if type(year) is not int or not 1900 <= year <= 2100:
        raise CalendarError("VALIDATION_ERROR", "target_year", "Hãy chọn năm xem từ 1900 đến 2100.")
    if payload.get("system") != "tuvi" or payload.get("calendar") not in ("solar", "lunar"):
        raise CalendarError("VALIDATION_ERROR", "body", "Hãy kiểm tra hệ thống và loại lịch.")
    civil, lunar = _solar(payload) if payload["calendar"] == "solar" else _lunar(payload)
    branch = _branch(payload.get("time"))
    kind = payload["time"]["kind"]
    warnings = ["Lịch thử nghiệm, chờ duyệt D03."]
    if kind == "estimated":
        warnings.append("Giờ sinh là ước lượng. Hãy xác nhận lại giờ sinh.")
    elif kind == "unknown":
        warnings.append("Chưa biết giờ sinh. Bạn có thể bổ sung giờ hoặc xem lá số mẫu.")
    return dict(
        solar=civil.isoformat(),
        lunar=lunar,
        hour_branch=branch,
        time_precision=kind,
        calendar_version=CALENDAR_VERSION,
        rules_version="pending-d03",
        warnings=warnings,
        can_create=False,
    )
