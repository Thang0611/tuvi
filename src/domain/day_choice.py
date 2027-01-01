"""Choosing and comparing days for a piece of work (FR-39, FR-40). Pure functions, no I/O.

A day comes with the named things that speak for it and against it, and with no score: no source
says how much one weighs against another. Days with fewer obstacles come first, then those with
more supports. The tables are unverified, see lines N.. in docs/tuvi/knowledge-register.md.
"""

import re
from datetime import date
from typing import Any

from src.domain import day_calendar, lunar
from src.domain.calendar import HOUR_KEYS
from src.domain.day_calendar import DAY_VERSION, TU
from src.domain.tool_error import ToolError

MAX_DAYS = 62
_FIRST, _LAST = date(1900, 2, 1), date(2100, 12, 31)

# Obstacles and supports of the classical lists, one bit of meaning each.
_KIEP, _TAI, _SAT = "Kiếp sát", "Tai sát", "Nguyệt sát"
_HINH, _HAI, _YEM = "Nguyệt hình", "Nguyệt hại", "Nguyệt yếm"
_PHE, _VONG, _TY_HOI, _TRUNG = "Tứ phế", "Vãng vong", "Ngày Hợi", "Trùng nhật (Tỵ, Hợi)"
_TY = "Ngày Tỵ"
_DUC, _DUC_HOP, _XA = "Nguyệt đức", "Nguyệt đức hợp", "Thiên xá"
_TAM, _LUC = "Tam hợp với tháng", "Lục hợp với tháng"
_COMMON = (_KIEP, _TAI, _SAT, _HINH, _PHE)

# name, note, Trực to seek, Trực to shun, other obstacles, other supports
Work = tuple[str, str, str, str, tuple[str, ...], tuple[str, ...]]
_GRACE = (_DUC, _DUC_HOP, _XA)
WORKS: dict[str, Work] = {
    "cuoi_hoi": (
        "Cưới hỏi", "", "", "Phá Bình Thu Bế",
        (*_COMMON, _HAI, _YEM, _VONG, _TY_HOI), (*_GRACE, _TAM, _LUC),
    ),
    "dong_tho": (
        "Động thổ, khởi công", "", "Khai", "Kiến Phá Bình Thu Bế",
        (*_COMMON, _YEM), (*_GRACE, _TAM),
    ),
    "nhap_trach": (
        "Nhập trạch, chuyển nhà", "Tính theo mục dọn nhà của sách.", "Thành Khai",
        "Phá Bình Thu Bế", (*_COMMON, _YEM, _VONG), _GRACE,
    ),
    "khai_truong": (
        "Khai trương", "", "Mãn Thành Khai", "Phá Bình Thu Bế", (*_COMMON, _HAI, _YEM), (),
    ),
    "xuat_hanh": (
        "Xuất hành", "", "Kiến Khai", "Phá Bình Thu Bế",
        (*_COMMON, _YEM, _VONG, _TY), _GRACE,
    ),
    "ky_hop_dong": (
        "Ký hợp đồng", "Tính theo mục lập khế ước, giao dịch của sách.", "Mãn",
        "Phá Bình Thu", (*_COMMON, _HAI, _YEM), (_TAM, _LUC),
    ),
    "mua_xe": (
        "Mua xe", "Sách xưa không có việc mua xe; tạm tính như giao dịch mua bán.", "Mãn",
        "Phá Bình Thu", (*_COMMON, _HAI, _YEM), (_TAM, _LUC),
    ),
    "an_tang": (
        "An táng", "", "", "Kiến Phá Bình Thu",
        (*_COMMON, _HAI, _YEM, _TRUNG), (*_GRACE, _LUC),
    ),
}  # fmt: skip

# What each tú says about each work: + supports, - opposes, . says nothing. One letter per work
# in the order of WORKS.
_TU_WORDS = (
    "++.....-", "--.....-", "--------", "++++++++", "--.....-", "++++++++", "++++++++",
    "++++++++", "--.--...", "--------", "--------", ".-.....+", "++++++++", "++++++++",
    ".+.-+..-", "++++++++", "++++++++", "-+------", "++++++++", "--------", "-+.....-",
    ".+.....-", "--.....+", "--------", "-+.....-", "++++++++", "--.....-", "++++++++",
)  # fmt: skip


def day_marks(month: int, stem: int, branch: int) -> set[str]:
    """Named obstacles and supports of a day, by the solar-term month (1 is Dần)."""
    group, season, month_branch = month % 4, (month - 1) // 3, (month + 1) % 12
    pairs = (
        (_KIEP, branch == (2, 11, 8, 5)[group]),
        (_TAI, branch == (3, 0, 9, 6)[group]),
        (_SAT, branch == (4, 1, 10, 7)[group]),
        (_HINH, branch == (3, 10, 5, 0, 4, 8, 6, 1, 2, 9, 7, 11)[month_branch]),
        (_HAI, branch == (5 - (month - 1)) % 12),
        (_YEM, branch == (10 - (month - 1)) % 12),
        (_VONG, branch == (2, 5, 8, 11, 3, 6, 9, 0, 4, 7, 10, 1)[month - 1]),
        (
            _PHE,
            (stem, branch)
            in (((6, 8), (7, 9)), ((8, 0), (9, 11)), ((0, 2), (1, 3)), ((2, 6), (3, 5)))[season],
        ),
        (_TY_HOI, branch == 11),
        (_TY, branch == 5),
        (_TRUNG, branch in (5, 11)),
        (_DUC, stem == (6, 2, 0, 8)[group]),
        (_DUC_HOP, stem == (1, 7, 5, 3)[group]),
        (_XA, (stem, branch) == ((4, 2), (0, 6), (4, 8), (0, 0))[season]),
        (_TAM, (branch - month_branch) % 12 in (4, 8)),
        (_LUC, branch == (11 - (month - 1)) % 12),
    )
    return {name for name, applies in pairs if applies}


def relation(birth_branch: int, day_branch: int) -> str:
    """How the branch of the day meets the branch of a birth year."""
    if (day_branch - birth_branch) % 12 == 6:
        return "xung"
    if (day_branch + birth_branch) % 12 == 1:
        return "lục hợp"
    if (day_branch - birth_branch) % 12 in (4, 8):
        return "tam hợp"
    if (day_branch + birth_branch) % 12 == 7:
        return "hại"
    return "không xung hợp"


_AGE_SUPPORTS = {"xung": False, "lục hợp": True, "tam hợp": True, "hại": False}


def judge(civil: date, work: str, birth: int | None, hour: int | None) -> dict[str, Any]:
    info = day_calendar.day_info(civil)
    _, _, seek, shun, obstacles, supports = WORKS[work]
    stem, branch = lunar.day_stem_branch(civil)
    month = day_calendar.term_month(lunar.jdn(civil))
    support: list[str] = []
    against: list[str] = []
    missing: list[str] = []

    def add(name: str, good: bool) -> None:
        (support if good else against).append(name)

    truc, tu = info["truc"], info["tu"]["ten"]
    # own counts the entries about this very work; without one the day stays apart.
    own = 0
    if truc in seek.split() or truc in shun.split():
        own += 1
        add(f"Trực {truc}", truc in seek.split())
    else:
        missing.append(f"Trực {truc}: chưa đủ căn cứ cho việc này.")
    word = _TU_WORDS[TU.index(tu)][tuple(WORKS).index(work)]
    if word == ".":
        missing.append(f"Sao {tu}: chưa đủ căn cứ cho việc này.")
    else:
        own += 1
        add(f"Sao {tu}", word == "+")
    marks = day_marks(month, stem, branch)
    for name in supports:
        if name in marks:
            own += 1
            add(name, True)
    for name in obstacles:
        if name in marks:
            own += 1
            add(name, False)
    way = info["ngay_dao"]
    add(
        f"Ngày {'hoàng' if way['hoang_dao'] else 'hắc'} đạo ({way['ten']})",
        way["hoang_dao"],
    )
    age = None
    if birth is not None:
        birth_stem, birth_branch = lunar.year_stem_branch(birth)
        met = relation(birth_branch, branch)
        years = info["lunar"]["year"] - birth + 1
        age = {
            "nam_sinh": lunar.label(birth_stem, birth_branch),
            "quan_he": met,
            "tuoi_am": years if years > 0 else None,
        }
        if met in _AGE_SUPPORTS:
            add(f"Chi ngày {met} với tuổi {lunar.BRANCHES[birth_branch]}", _AGE_SUPPORTS[met])
    chosen = None
    if hour is not None:
        index = day_calendar.spirit(branch - 1, hour)
        good = index in day_calendar.GOOD_SPIRITS
        chosen = {"chi": lunar.BRANCHES[hour], "hoang_dao": good}
        add(f"Giờ {lunar.BRANCHES[hour]} {'hoàng' if good else 'hắc'} đạo", good)
    taboo = list(info["ngay_ky"])
    if truc in shun.split():
        taboo.append(f"Trực {truc}")
    return {
        "date": info["date"],
        "thu": info["thu"],
        "lunar": info["lunar"],
        "can_chi_ngay": info["can_chi"]["ngay"],
        "du_can_cu": own > 0,
        "ung_ho": support,
        "can_tro": against,
        "thieu": missing,
        "ky": taboo,
        "tuoi": age,
        "gio": chosen,
    }


def _work(payload: dict[str, Any]) -> str:
    work = payload.get("viec")
    if not isinstance(work, str) or work not in WORKS:
        raise ToolError("Hãy chọn một việc trong danh sách.", "viec")
    return work


def chosen_day(value: Any, field: str) -> date:
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            found = date.fromisoformat(value)
        except ValueError:
            raise ToolError("Ngày này không có trong lịch.", field) from None
        if _FIRST <= found <= _LAST:
            return found
        raise ToolError("Chỉ xem được ngày từ 01/02/1900 đến 31/12/2100.", field)
    raise ToolError("Hãy chọn ngày.", field)


def _person(payload: dict[str, Any]) -> tuple[int | None, int | None]:
    birth = payload.get("nam_sinh_am")
    if birth is not None and (type(birth) is not int or not 1900 <= birth <= 2100):
        raise ToolError("Năm sinh âm lịch phải từ 1900 đến 2100.", "nam_sinh_am")
    hour = payload.get("gio")
    if hour is None:
        return birth, None
    if not isinstance(hour, str) or hour not in HOUR_KEYS:
        raise ToolError("Hãy chọn giờ trong danh sách.", "gio")
    return birth, HOUR_KEYS.index(hour)


def _head(work: str) -> dict[str, Any]:
    name, note = WORKS[work][:2]
    return {
        "version": DAY_VERSION,
        "status": "unverified",
        "viec": work,
        "ten_viec": name,
        "ghi_chu": note,
    }


def search(payload: dict[str, Any]) -> dict[str, Any]:
    work = _work(payload)
    start, end = chosen_day(payload.get("from"), "from"), chosen_day(payload.get("to"), "to")
    if end < start:
        raise ToolError("Ngày cuối phải bằng hoặc sau ngày đầu.", "to")
    if (end - start).days + 1 > MAX_DAYS:
        raise ToolError(f"Mỗi lần tìm tối đa {MAX_DAYS} ngày.", "to")
    clear = payload.get("khong_can_tro", False)
    if type(clear) is not bool:
        raise ToolError("Lựa chọn lọc ngày không hợp lệ.", "khong_can_tro")
    birth, hour = _person(payload)
    ranked: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    hidden = 0
    for number in range(start.toordinal(), end.toordinal() + 1):
        day = judge(date.fromordinal(number), work, birth, hour)
        if day["ky"]:
            dropped.append({"date": day["date"], "lunar": day["lunar"], "ly_do": day["ky"]})
        elif not day["du_can_cu"]:
            unknown.append(day)
        elif clear and day["can_tro"]:
            hidden += 1
        else:
            ranked.append(day)
    ranked.sort(
        key=lambda day: (len(day["can_tro"]), -len(day["ung_ho"]), len(day["thieu"]), day["date"])
    )
    return {
        **_head(work),
        "from": start.isoformat(),
        "to": end.isoformat(),
        "results": ranked,
        "chua_du": unknown,
        "loai": dropped,
        "an_di": hidden,
    }


def compare(payload: dict[str, Any]) -> dict[str, Any]:
    work = _work(payload)
    values = payload.get("days")
    if not isinstance(values, list) or not 2 <= len(values) <= 3:
        raise ToolError("Hãy chọn hai hoặc ba ngày để so.", "days")
    days = [chosen_day(value, "days") for value in values]
    if len(set(days)) != len(days):
        raise ToolError("Các ngày đem so phải khác nhau.", "days")
    birth, hour = _person(payload)
    return {**_head(work), "days": [judge(day, work, birth, hour) for day in days]}


TOOLS = {"lich-thang": day_calendar.month_calendar, "tim-ngay": search, "so-ngay": compare}
