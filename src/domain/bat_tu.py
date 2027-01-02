"""The public tool `bat-tu`: four pillars by solar terms, their parts and the luck pillars.

Rows B… of docs/tuvi/knowledge-register.md list what it relies on. Nothing here is verified.
The lunar month plays no part: the year turns at Lập Xuân and the month at each of the twelve
opening terms. Birth times are Vietnam clock time (UTC+7).
"""

import math
from calendar import monthrange
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from itertools import combinations
from typing import Any

from src.domain import bat_tu_rules as rules
from src.domain import calendar, lunar, solar_terms
from src.domain.points.pillars import pillars_reading
from src.domain.tool_error import ToolError
from src.domain.tuvi_rules import ELEMENTS

VERSION = "bat-tu-0.1-dev"
_FIRST = date(1900, 2, 1)
_LAP_XUAN = 315
_LUCK_COUNT = 10
_MAX_AGE = 120
# The computed term can be this far from the published one, with a minute to spare.
_MARGIN = timedelta(minutes=2)
_LABELS = {"year": "Trụ năm", "month": "Trụ tháng", "day": "Trụ ngày", "hour": "Trụ giờ"}
STRENGTH = "Vượng suy, dụng thần và cách cục: chưa có bộ quy tắc được duyệt nên máy không kết luận."

Pair = tuple[int, int]


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M")


def _spoken(moment: datetime) -> str:
    return moment.strftime("%H:%M ngày %d/%m/%Y")


def _terms_around(year: int) -> list[tuple[datetime, int]]:
    return [item for y in (year - 1, year, year + 1) for item in solar_terms.jie_of_year(y)]


def _window(resolved: calendar.Resolved, clock: str | None) -> tuple[datetime, datetime]:
    """First and last minute at which the birth can have happened."""
    midnight = datetime.combine(resolved.civil, time())
    if clock is not None:
        moment = midnight + timedelta(hours=int(clock[:2]), minutes=int(clock[3:]))
        spread = timedelta(hours=1) if resolved.precision == "estimated" else timedelta()
        return moment - spread, moment + spread
    branch = resolved.branch
    if branch is None:
        first, length = 0, 24
    elif branch == "ty_early":
        first, length = 0, 1
    elif branch == "ty_late":
        first, length = 23, 1
    else:
        first, length = 2 * calendar.HOUR_KEYS.index(branch) - 1, 2
    start = midnight + timedelta(hours=first)
    return start, start + timedelta(hours=length, minutes=-1)


def _check_boundary(
    terms: Sequence[tuple[datetime, int]], start: datetime, end: datetime, precision: str
) -> None:
    if precision == "exact":
        return
    for moment, index in terms:
        if start - _MARGIN < moment <= end + _MARGIN:
            name = solar_terms.JIE[index][0]
            raise ToolError(
                f"Tiết {name} đến lúc {_spoken(moment)} (giờ Việt Nam) nên chưa xác định được "
                "trụ. Hãy chọn giờ “Chính xác” và nhập giờ phút sinh.",
                "time",
                "TERM_BOUNDARY",
            )


def _pillar(stem: int, branch: int, day_stem: int) -> dict[str, Any]:
    name, element = rules.nap_am(stem, branch)
    return dict(
        stem=lunar.STEMS[stem],
        branch=lunar.BRANCHES[branch],
        stem_element=rules.STEM_ELEMENTS[stem],
        branch_element=rules.STEM_ELEMENTS[rules.HIDDEN_STEMS[branch][0]],
        polarity="Dương" if stem % 2 == 0 else "Âm",
        nap_am=name,
        nap_am_element=element,
        ten_god=rules.ten_god(day_stem, stem),
        hidden=[
            dict(
                stem=lunar.STEMS[other],
                element=rules.STEM_ELEMENTS[other],
                ten_god=rules.ten_god(day_stem, other),
            )
            for other in rules.HIDDEN_STEMS[branch]
        ],
    )


def _elements(pillars: dict[str, Pair]) -> list[dict[str, Any]]:
    found: dict[str, list[dict[str, str]]] = {element: [] for element in ELEMENTS}
    for key, (stem, branch) in pillars.items():
        hidden = rules.HIDDEN_STEMS[branch]
        found[rules.STEM_ELEMENTS[stem]].append(
            dict(pillar=key, source="can", name=lunar.STEMS[stem])
        )
        found[rules.STEM_ELEMENTS[hidden[0]]].append(
            dict(pillar=key, source="chi", name=lunar.BRANCHES[branch])
        )
        for other in hidden:
            found[rules.STEM_ELEMENTS[other]].append(
                dict(pillar=key, source="tang_can", name=lunar.STEMS[other])
            )
    return [
        dict(
            element=element,
            visible=sum(item["source"] != "tang_can" for item in sources),
            hidden=sum(item["source"] == "tang_can" for item in sources),
            sources=sources,
        )
        for element, sources in found.items()
    ]


def relations(pillars: dict[str, Pair]) -> list[dict[str, Any]]:
    """Combinations, clashes, punishments and harms between the given pillars."""
    found: list[dict[str, Any]] = []

    def add(kind: str, keys: Sequence[str], part: int) -> None:
        names = lunar.STEMS if part == 0 else lunar.BRANCHES
        found.append(
            dict(kind=kind, pillars=list(keys), names=[names[pillars[k][part]] for k in keys])
        )

    for first, second in combinations(pillars, 2):
        stems = tuple(sorted((pillars[first][0], pillars[second][0])))
        if stems in rules.STEM_COMBINES:
            add("Thiên can ngũ hợp", (first, second), 0)
        if stems in rules.STEM_CLASHES:
            add("Thiên can tương xung", (first, second), 0)
        low, high = sorted((pillars[first][1], pillars[second][1]))
        for kind, table in (
            ("Lục hợp", rules.SIX_COMBINES),
            ("Lục xung", rules.CLASHES),
            ("Lục hại", rules.HARMS),
        ):
            if (low, high) in table:
                add(kind, (first, second), 1)
        if low != high and any(low in group and high in group for group in rules.PUNISHMENTS):
            add("Tương hình", (first, second), 1)
        if low == high and low in rules.SELF_PUNISHMENTS:
            add("Tự hình", (first, second), 1)
    for kind, groups in (("Tam hợp", rules.TRINES), ("Tam hội", rules.SEASONS)):
        for members, element in groups:
            keys = [k for k, (_, branch) in pillars.items() if branch in members]
            if {pillars[k][1] for k in keys} == set(members):
                add(f"{kind} cục {element}", keys, 1)
    return found


def _later(day: date, months: int, days: int) -> date:
    year, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + year, month + 1
    return date(year, month, min(day.day, monthrange(year, month)[1])) + timedelta(days=days)


def _luck(
    terms: Sequence[tuple[datetime, int]],
    birth: datetime,
    year_stem: int,
    month: Pair,
    day_stem: int,
    male: bool,
    target: int | None,
    approximate: bool,
) -> dict[str, Any]:
    forward = (year_stem % 2 == 0) == male
    if forward:
        moment, index = next(item for item in terms if item[0] > birth)
    else:
        moment, index = next(item for item in reversed(terms) if item[0] <= birth)
    # Three days to the term are one year of age: one day is four months of thirty days.
    months = abs((moment - birth).total_seconds()) / 86400 * 4
    years, rest = divmod(math.floor(months), 12)
    days = math.floor((months % 1) * 30)
    start = _later(birth.date(), years * 12 + rest, days)
    step = 1 if forward else -1
    pillars = []
    for number in range(1, _LUCK_COUNT + 1):
        first = start.year + 10 * (number - 1)
        pillars.append(
            dict(
                _pillar((month[0] + step * number) % 10, (month[1] + step * number) % 12, day_stem),
                from_year=first,
                to_year=first + 9,
                from_age=years + 10 * (number - 1),
                current=target is not None and first <= target <= first + 9,
            )
        )
    yin_yang = "Dương" if year_stem % 2 == 0 else "Âm"
    way = "thuận" if forward else "nghịch"
    return dict(
        direction=way,
        reason=(
            f"Can năm {lunar.STEMS[year_stem]} thuộc {yin_yang}, giới tính "
            f"{'nam' if male else 'nữ'}, nên đại vận đi {way} từ trụ tháng."
        ),
        years=years,
        months=rest,
        days=days,
        start_date=start.isoformat(),
        term=dict(name=solar_terms.JIE[index][0], at=_stamp(moment)),
        approximate=approximate,
        pillars=pillars,
    )


def _annual(target: int, natal: dict[str, Pair], day_stem: int) -> dict[str, Any]:
    stem, branch = lunar.year_stem_branch(target)
    # Only relations that involve the year being read.
    met = [
        item
        for item in relations(natal | {"annual": (stem, branch)})
        if "annual" in item["pillars"]
    ]
    return dict(
        _pillar(stem, branch, day_stem),
        year=target,
        starts=_stamp(solar_terms.term_moment(target, _LAP_XUAN)),
        ends=_stamp(solar_terms.term_moment(target + 1, _LAP_XUAN)),
        relations=met,
    )


def _resolve(payload: dict[str, Any]) -> calendar.Resolved:
    """Read the birth input with the calendar of the Tử Vi profile.

    That calendar also wants a system and a viewed year, which have no bearing on the pillars.
    """
    moon = payload.get("lunar")
    text = payload.get("date")
    year = str(moon.get("year") if isinstance(moon, dict) else text)[:4]
    known = int(year) if year.isdecimal() else 2000
    viewed = min(max(known + 1, lunar.MIN_YEAR), lunar.MAX_YEAR)
    return calendar.resolve(payload | {"system": "tuvi", "target_year": viewed})


def bat_tu(payload: dict[str, Any]) -> dict[str, Any]:
    resolved = _resolve(payload)
    civil, precision = resolved.civil, resolved.precision
    if civil < _FIRST:
        field = "lunar" if payload.get("calendar") == "lunar" else "date"
        raise ToolError("Bát Tự hỗ trợ ngày sinh từ 02/1900 đến 12/2100.", field)
    clock = payload["time"].get("local")
    terms = _terms_around(civil.year)
    start, end = _window(resolved, clock)
    _check_boundary(terms, start, end, precision)
    # With no exact minute no term lies inside the window, so its middle decides the same.
    birth = start + (end - start) / 2

    year = civil.year
    if birth < solar_terms.term_moment(year, _LAP_XUAN):
        year -= 1
    opening, month_index = next(item for item in reversed(terms) if item[0] <= birth)
    closing, next_index = next(item for item in terms if item[0] > birth)
    year_pair = lunar.year_stem_branch(year)
    # month_stem_branch counts months from Dần = 1 and reads only the stem of the year.
    month_pair = lunar.month_stem_branch(year, month_index + 1)
    day_pair = lunar.day_stem_branch(resolved.chart_civil)
    natal = {"year": year_pair, "month": month_pair, "day": day_pair}
    if resolved.basis is not None:
        hour = resolved.basis.hour
        natal["hour"] = (lunar.hour_stem(day_pair[0], hour), hour)
    day_stem = day_pair[0]

    target = payload.get("target_year")
    if target is not None:
        if type(target) is not int or not lunar.MIN_YEAR <= target <= lunar.MAX_YEAR:
            raise ToolError("Hãy chọn năm xem từ 1900 đến 2100.", "target_year")
        if not year <= target <= year + _MAX_AGE:
            raise ToolError(
                f"Năm xem phải từ {year} đến {min(year + _MAX_AGE, lunar.MAX_YEAR)}.",
                "target_year",
            )

    warnings = ["Quy tắc Bát Tự chưa được chuyên gia đối chứng. Kết quả chỉ để tham khảo."]
    if resolved.branch is None:
        warnings.append(
            "Chưa biết giờ sinh nên chỉ có ba trụ, thiếu trụ giờ. Nếu sinh từ 23:00 đến 23:59 "
            "thì trụ ngày tính sang ngày hôm sau."
        )
    elif resolved.branch == "ty_late":
        warnings.append(
            "Giờ Tý muộn (23:00–23:59): theo quy ước của trang, trụ ngày và trụ giờ tính theo "
            f"ngày hôm sau, {resolved.chart_civil:%d/%m/%Y}. Có phái tính khác."
        )
    if precision == "estimated":
        warnings.append("Giờ sinh là ước lượng. Giờ khác đi thì trụ giờ, trụ ngày có thể đổi.")
    for moment in (opening, closing):
        if precision == "exact" and abs(birth - moment) <= _MARGIN:
            warnings.append(
                f"Giờ sinh sát mốc tiết khí {_spoken(moment)}. Máy tính có thể lệch khoảng một "
                "phút, trụ tháng hoặc trụ năm vì thế chưa chắc chắn."
            )
    if civil.year < 1968:
        warnings.append(
            "Trước năm 1968, đồng hồ ở Việt Nam có lúc không theo múi giờ +7. Hãy kiểm tra "
            "lại giờ sinh."
        )

    male = payload["sex"] == "male"
    pillars = []
    for key, (stem, branch) in natal.items():
        pillar = _pillar(stem, branch, day_stem)
        if key == "day":
            pillar["ten_god"] = "Nhật Chủ"
        pillars.append(dict(pillar, key=key, label=_LABELS[key]))
    entered = resolved.lunar
    found = dict(
        system="bat_tu",
        version=VERSION,
        status="unverified",
        birth=dict(
            solar=civil.isoformat(),
            lunar=dict(
                year=entered.year, month=entered.month, day=entered.day, is_leap_month=entered.leap
            ),
            sex=payload["sex"],
            time_precision=precision,
        ),
        terms=dict(
            previous=dict(name=solar_terms.JIE[month_index][0], at=_stamp(opening)),
            next=dict(name=solar_terms.JIE[next_index][0], at=_stamp(closing)),
        ),
        day_master=dict(
            stem=lunar.STEMS[day_stem],
            element=rules.STEM_ELEMENTS[day_stem],
            polarity="Dương" if day_stem % 2 == 0 else "Âm",
        ),
        pillars=pillars,
        elements=_elements(natal),
        relations=relations(natal),
        luck=_luck(
            terms, birth, year_pair[0], month_pair, day_stem, male, target, precision != "exact"
        ),
        annual=None if target is None else _annual(target, natal, day_stem),
        strength=STRENGTH,
        warnings=warnings,
    )
    return found | {"reading": pillars_reading(found)}


TOOLS = {"bat-tu": bat_tu}
