"""Birth input to calendar facts. Conventions still awaiting D03 are named and reported."""

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from src.domain import lunar
from src.domain.lunar import LunarDate
from src.domain.tuvi_engine import MAX_AGE, Basis
from src.domain.tuvi_rules import RULES_VERSION

CALENDAR_VERSION = "vn-utc7-1900-2100-v1"
# Working conventions for the development phase. Each one is recorded in the chart.
CONVENTIONS = {
    "zone": "UTC+7",
    # 23:00-23:59 belongs to the Tý hour of the next lunar day.
    "late_ty": "next_day",
    # A birth in a leap month is placed by the number of that month.
    "leap_month": "same_month",
}
HOUR_KEYS = ("ty", "suu", "dan", "mao", "thin", "ti", "ngo", "mui", "than", "dau", "tuat", "hoi")
_BRANCH_KEYS = ("ty_early", *HOUR_KEYS[1:], "ty_late")
_RANGE = "Lịch hỗ trợ ngày sinh từ 31/01/1900 đến 31/12/2100."


class CalendarError(ValueError):
    def __init__(self, code: str, field: str, message: str) -> None:
        super().__init__(code)
        self.code, self.field, self.message = code, field, message


@dataclass(frozen=True)
class Resolved:
    civil: date
    lunar: LunarDate
    branch: str | None
    precision: str
    # Lunar date used for placement, and the civil day it falls on. They differ from the
    # entered day only for a late Tý hour.
    chart_civil: date
    chart_lunar: LunarDate
    basis: Basis | None
    warnings: tuple[str, ...]


def _solar(payload: dict[str, Any]) -> tuple[date, lunar.LunarDate]:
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
    try:
        return civil, lunar.to_lunar(civil)
    except ValueError:
        raise CalendarError("UNSUPPORTED_DATE", "date", _RANGE) from None


def _lunar(payload: dict[str, Any]) -> tuple[date, lunar.LunarDate]:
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
    year, month, day, leap = (value[k] for k in ("year", "month", "day", "is_leap_month"))
    try:
        length = lunar.month_length(year, month, leap)
        civil = None if length is None or day > length else lunar.to_solar(year, month, day, leap)
    except ValueError:
        # The lunar date exists but lies outside the supported years.
        raise CalendarError("UNSUPPORTED_DATE", "lunar", _RANGE) from None
    if length is None:
        raise CalendarError(
            "INVALID_DATE", "lunar", "Tháng nhuận này không tồn tại trong năm đã chọn."
        )
    if civil is None:
        raise CalendarError("INVALID_DATE", "lunar", "Tháng âm này chỉ có 29 ngày.")
    return civil, lunar.LunarDate(year, month, day, leap)


def branch_of(time: Any) -> str | None:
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
        return "ty_late" if hour == 23 else "ty_early" if hour == 0 else HOUR_KEYS[(hour + 1) // 2]
    if time.get("kind") == "branch" and time.keys() == {"kind", "branch"}:
        branch = time["branch"]
        if isinstance(branch, str) and branch in _BRANCH_KEYS:
            return branch
    raise invalid


def resolve(payload: dict[str, Any]) -> Resolved:
    """Validate calculation inputs only. The API validates optional profile metadata."""
    if payload.get("zone") != "Asia/Ho_Chi_Minh":
        raise CalendarError("VALIDATION_ERROR", "zone", "Chỉ hỗ trợ giờ địa phương Việt Nam.")
    if payload.get("sex") not in ("male", "female"):
        raise CalendarError("VALIDATION_ERROR", "sex", "Hãy chọn giới tính.")
    target = payload.get("target_year")
    if type(target) is not int or not lunar.MIN_YEAR <= target <= lunar.MAX_YEAR:
        raise CalendarError("VALIDATION_ERROR", "target_year", "Hãy chọn năm xem từ 1900 đến 2100.")
    if payload.get("system") != "tuvi" or payload.get("calendar") not in ("solar", "lunar"):
        raise CalendarError("VALIDATION_ERROR", "body", "Hãy kiểm tra hệ thống và loại lịch.")
    civil, entered = _solar(payload) if payload["calendar"] == "solar" else _lunar(payload)
    branch = branch_of(payload.get("time"))
    kind = payload["time"]["kind"]

    warnings = ["Bản phát triển: lịch và quy tắc an sao chưa được chuyên gia đối chứng."]
    chart_civil, chart_lunar = civil, entered
    if branch == "ty_late":
        chart_civil = civil + timedelta(days=1)
        try:
            chart_lunar = lunar.to_lunar(chart_civil)
        except ValueError:
            raise CalendarError("UNSUPPORTED_DATE", "time", _RANGE) from None
        warnings.append(
            "Giờ Tý muộn (23:00–23:59): an sao theo ngày âm lịch hôm sau, "
            f"{chart_lunar.day}/{chart_lunar.month}/{chart_lunar.year}."
        )
    if chart_lunar.leap:
        warnings.append(f"Sinh tháng nhuận: an sao theo tháng {chart_lunar.month}.")
    if civil.year < 1968:
        warnings.append(
            "Trước năm 1968, lịch dùng tại Việt Nam có thể lệch một ngày so với cách tính "
            "theo múi giờ +7 đang dùng."
        )
    if kind == "estimated":
        warnings.append("Giờ sinh là ước lượng. Hãy xác nhận lại giờ sinh.")
    if not 1 <= target - chart_lunar.year + 1 <= MAX_AGE:
        raise CalendarError(
            "VALIDATION_ERROR",
            "target_year",
            f"Năm xem phải từ năm sinh âm lịch {chart_lunar.year} và không quá {MAX_AGE} tuổi.",
        )
    basis = None
    if branch is None:
        warnings.append("Chưa biết giờ sinh nên chưa lập được lá số. Hãy bổ sung giờ sinh.")
    else:
        hour = 0 if branch.startswith("ty") else HOUR_KEYS.index(branch)
        basis = Basis(
            chart_lunar.year, chart_lunar.month, chart_lunar.day, hour, payload["sex"] == "male"
        )
    return Resolved(civil, entered, branch, kind, chart_civil, chart_lunar, basis, tuple(warnings))


def preview_fields(payload: dict[str, Any]) -> dict[str, Any]:
    resolved = resolve(payload)
    entered = resolved.lunar
    return dict(
        solar=resolved.civil.isoformat(),
        lunar=dict(
            year=entered.year, month=entered.month, day=entered.day, is_leap_month=entered.leap
        ),
        hour_branch=resolved.branch,
        time_precision=resolved.precision,
        calendar_version=CALENDAR_VERSION,
        rules_version=RULES_VERSION,
        warnings=list(resolved.warnings),
        can_create=resolved.basis is not None,
    )
