"""Folk day facts of the Vietnamese calendar (FR-37). Pure functions, no I/O.

Every table here is unverified and has a line N.. in docs/tuvi/knowledge-register.md.
"""

import math
from datetime import date
from typing import Any

from src.domain import lunar
from src.domain.tool_error import ToolError
from src.domain.tuvi_engine import nap_am

DAY_VERSION = "ngay-dev-1"
FIRST_MONTH, LAST_MONTH = (1900, 2), (2100, 12)

TERMS = (
    "Xuân phân", "Thanh minh", "Cốc vũ", "Lập hạ", "Tiểu mãn", "Mang chủng",
    "Hạ chí", "Tiểu thử", "Đại thử", "Lập thu", "Xử thử", "Bạch lộ",
    "Thu phân", "Hàn lộ", "Sương giáng", "Lập đông", "Tiểu tuyết", "Đại tuyết",
    "Đông chí", "Tiểu hàn", "Đại hàn", "Lập xuân", "Vũ thủy", "Kinh trập",
)  # fmt: skip
TRUC = ("Kiến", "Trừ", "Mãn", "Bình", "Định", "Chấp", "Phá", "Nguy", "Thành", "Thu", "Khai", "Bế")
TU = (
    "Giác", "Cang", "Đê", "Phòng", "Tâm", "Vĩ", "Cơ", "Đẩu", "Ngưu", "Nữ", "Hư", "Nguy",
    "Thất", "Bích", "Khuê", "Lâu", "Vị", "Mão", "Tất", "Chủy", "Sâm", "Tỉnh", "Quỷ", "Liễu",
    "Tinh", "Trương", "Dực", "Chẩn",
)  # fmt: skip
# K: kiết (good), B: bình (mixed), H: hung (bad), in the order of TU.
TU_KIND = "BHHKHKKKHHHBKKBKKHKHBBHHBKHK"
_TU_LABEL = {"K": "Kiết", "B": "Bình", "H": "Hung"}
# 2025-01-29, a Wednesday, has tú Sâm; the cycle of 28 runs on without a break.
_TU_ANCHOR = lunar.jdn(date(2025, 1, 29)) - TU.index("Sâm")
# The twelve day spirits from Thanh Long on, and which of them are hoàng đạo.
SPIRITS = (
    "Thanh Long", "Minh Đường", "Thiên Hình", "Chu Tước", "Kim Quỹ", "Thiên Đức",
    "Bạch Hổ", "Ngọc Đường", "Thiên Lao", "Huyền Vũ", "Tư Mệnh", "Câu Trần",
)  # fmt: skip
GOOD_SPIRITS = frozenset({0, 1, 4, 5, 7, 10})
_TAM_NUONG = frozenset({3, 7, 13, 18, 22, 27})
_NGUYET_KY = frozenset({5, 14, 23})
_DUONG_CONG = frozenset(
    {(1, 13), (2, 11), (3, 9), (4, 7), (5, 5), (6, 3), (7, 8), (7, 29),
     (8, 27), (9, 25), (10, 23), (11, 21), (12, 19)}
)  # fmt: skip


def sun_longitude(day_number: int) -> float:
    """Apparent solar longitude at 00:00 UTC+7 starting the day (Meeus, low precision)."""
    rad = math.pi / 180
    t = (day_number - 0.5 - 7 / 24 - 2451545.0) / 36525
    m = (357.52910 + 35999.05030 * t - 0.0001559 * t * t) * rad
    longitude = 280.46645 + 36000.76983 * t + 0.0003032 * t * t
    longitude += (1.914600 - 0.004817 * t - 0.000014 * t * t) * math.sin(m)
    longitude += (0.019993 - 0.000101 * t) * math.sin(2 * m) + 0.000290 * math.sin(3 * m)
    longitude -= 0.00569 + 0.00478 * math.sin((125.04 - 1934.136 * t) * rad)
    return longitude % 360


def term_starting(day_number: int) -> str | None:
    """Name of the solar term that begins during this civil day."""
    before = int(sun_longitude(day_number) // 15)
    after = int(sun_longitude(day_number + 1) // 15)
    return TERMS[after] if after != before else None


def term_month(day_number: int) -> int:
    """Month 1-12 counted by the solar terms: 1 starts at Lập xuân (branch Dần).

    The day on which a term falls already belongs to the new month.
    """
    return int((sun_longitude(day_number + 1) - 315) % 360 // 30) + 1


def spirit(start_key: int, branch: int) -> int:
    """Index in SPIRITS. start_key is the lunar month for a day, branch + 11 for an hour."""
    return (branch - (start_key - 1) % 6 * 2) % 12


def good_hours(day_branch: int) -> list[dict[str, str]]:
    hours = []
    for branch in range(12):
        # Days Dần and Thân start Thanh Long at Tý, as months 1 and 7 do.
        index = spirit(day_branch - 1, branch)
        if index in GOOD_SPIRITS:
            start = (branch * 2 + 23) % 24
            hours.append(
                {
                    "chi": lunar.BRANCHES[branch],
                    "khung": f"{start:02d}:00–{(start + 2) % 24:02d}:00",
                    "ten": SPIRITS[index],
                }
            )
    return hours


def taboo_days(month: int, day: int) -> list[str]:
    """Folk taboo days by lunar date. A leap month counts as the month of the same number."""
    found = []
    if day in _TAM_NUONG:
        found.append("Tam nương")
    if day in _NGUYET_KY:
        found.append("Nguyệt kỵ")
    if (month, day) in _DUONG_CONG:
        found.append("Dương công kỵ nhật")
    return found


def day_info(civil: date) -> dict[str, Any]:
    number = lunar.jdn(civil)
    moon = lunar.to_lunar(civil)
    stem, branch = lunar.day_stem_branch(civil)
    month = term_month(number)
    tu = (number - _TU_ANCHOR) % 28
    day_spirit = spirit(moon.month, branch)
    return {
        "date": civil.isoformat(),
        "thu": civil.weekday(),
        "lunar": {"year": moon.year, "month": moon.month, "day": moon.day, "leap": moon.leap},
        "can_chi": {
            "ngay": lunar.label(stem, branch),
            "thang": lunar.label(*lunar.month_stem_branch(moon.year, moon.month)),
            "nam": lunar.label(*lunar.year_stem_branch(moon.year)),
        },
        "nap_am": nap_am(stem, branch)[0],
        # Trực Kiến falls on the day whose branch is the branch of the solar-term month.
        "truc": TRUC[(branch - (month + 1)) % 12],
        "tu": {"ten": TU[tu], "loai": _TU_LABEL[TU_KIND[tu]]},
        "ngay_dao": {"ten": SPIRITS[day_spirit], "hoang_dao": day_spirit in GOOD_SPIRITS},
        "gio_hoang_dao": good_hours(branch),
        "tiet_khi": term_starting(number),
        "ngay_ky": taboo_days(moon.month, moon.day),
    }


def month_calendar(payload: dict[str, Any]) -> dict[str, Any]:
    year, month = payload.get("year"), payload.get("month")
    if type(year) is not int or not FIRST_MONTH[0] <= year <= LAST_MONTH[0]:
        raise ToolError("Hãy chọn năm từ 1900 đến 2100.", "year")
    if type(month) is not int or not 1 <= month <= 12:
        raise ToolError("Hãy chọn tháng từ 1 đến 12.", "month")
    if (year, month) < FIRST_MONTH:
        raise ToolError("Lịch bắt đầu từ tháng 2 năm 1900.", "month")
    first = date(year, month, 1).toordinal()
    after = date(year + month // 12, month % 12 + 1, 1).toordinal()
    return {
        "version": DAY_VERSION,
        "status": "unverified",
        "year": year,
        "month": month,
        "days": [day_info(date.fromordinal(n)) for n in range(first, after)],
    }
