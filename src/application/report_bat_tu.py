"""The parts of a report that show Bát Tự, and what both systems say side by side (FR-52).

Only facts that code made. No rule is added here: nothing is weighed, averaged or called good or
bad. Every line names its system.
"""

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

from src.application.report import Content, ReportError
from src.domain.bat_tu import bat_tu
from src.domain.tool_error import ToolError

TU_VI, BAT_TU = "Tử Vi", "Bát Tự"
_PILLARS = {"year": "Trụ năm", "month": "Trụ tháng", "day": "Trụ ngày", "hour": "Trụ giờ"}
_PILLARS |= {"annual": "Năm xem"}
_WAYS = {"forward": "Thuận", "reverse": "Nghịch"}
_NOTE = (
    "Tử Vi và Bát Tự tính khác nhau: Tử Vi an sao theo ngày giờ âm lịch, Bát Tự lập bốn trụ theo "
    "tiết khí. Phần này chỉ đặt dữ kiện của hai hệ cạnh nhau. Báo cáo không lấy trung bình, không "
    "chọn hệ nào đúng hơn và không kết luận tốt xấu."
)


def four_pillars(birth: Mapping[str, Any], year: int) -> dict[str, Any]:
    """birth: the input the chart was cast from. Raises a refusal with a code of its own."""
    try:
        return bat_tu({**birth, "target_year": year})
    except ToolError as exc:
        if exc.code == "TERM_BOUNDARY":
            raise ReportError("TERM_BOUNDARY") from None
        # The year of Bát Tự turns at Lập Xuân, not at Tết.
        if exc.field == "target_year":
            raise ReportError("YEAR_OUT_OF_RANGE") from None
        raise ReportError("BAT_TU_UNSUPPORTED") from None


def _row(system: str, label: str, text: str) -> dict[str, str]:
    return {"system": system, "label": label, "text": text}


def _day(value: str) -> str:
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def _moment(value: str) -> str:
    return datetime.fromisoformat(value).strftime("%H:%M ngày %d/%m/%Y")


def _named(pillar: Mapping[str, Any]) -> str:
    return f"{pillar['stem']} {pillar['branch']}"


def _hidden(pillar: Mapping[str, Any]) -> str:
    return ", ".join(
        f"{one['stem']} ({one['element']}, {one['ten_god']})" for one in pillar["hidden"]
    )


def _relations(found: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    if not found:
        return [_row(BAT_TU, "Quan hệ", "Không có hợp, xung, hình, hại.")]
    return [
        _row(
            BAT_TU,
            one["kind"],
            ", ".join(
                f"{name} ({_PILLARS[key].lower()})"
                for name, key in zip(one["names"], one["pillars"], strict=True)
            ),
        )
        for one in found
    ]


def _luck_years(pillar: Mapping[str, Any]) -> str:
    return f"{pillar['from_year']}–{pillar['to_year']}"


def bat_tu_pages(whole: Content) -> dict[str, Any]:
    four = whole.bat_tu
    assert four
    master, pillars, luck, annual = (
        four["day_master"],
        four["pillars"],
        four["luck"],
        four["annual"],
    )
    return {
        "pillars": [
            _row(
                BAT_TU,
                one["label"],
                f"{_named(one)} · {one['polarity']} · can {one['stem_element']}, chi "
                f"{one['branch_element']} · nạp âm {one['nap_am']}",
            )
            for one in pillars
        ],
        "master": [
            _row(
                BAT_TU,
                "Nhật Chủ",
                f"{master['stem']}, {master['polarity']} {master['element']} (can của ngày sinh)",
            )
        ],
        "gods": [
            _row(
                BAT_TU,
                one["label"],
                f"Can {one['stem']} là {one['ten_god']}. Tàng can của chi {one['branch']}: "
                f"{_hidden(one)}",
            )
            for one in pillars
        ],
        "elements": [
            _row(
                BAT_TU,
                one["element"],
                f"{one['visible']} lần ở can chi, {one['hidden']} lần ở tàng can",
            )
            for one in four["elements"]
        ],
        "relations": _relations(four["relations"]),
        "terms": [
            _row(
                BAT_TU,
                "Tiết trước giờ sinh" if key == "previous" else "Tiết sau giờ sinh",
                f"{four['terms'][key]['name']}, {_moment(four['terms'][key]['at'])}",
            )
            for key in ("previous", "next")
        ],
        "strength": [_row(BAT_TU, "Vượng suy", four["strength"])],
        "warnings": [_row(BAT_TU, "Lưu ý", text) for text in four["warnings"]],
        "start": [
            _row(BAT_TU, "Chiều đại vận", luck["reason"]),
            _row(
                BAT_TU,
                "Khởi vận",
                f"{luck['years']} tuổi {luck['months']} tháng {luck['days']} ngày, từ "
                f"{_day(luck['start_date'])}" + (" (ước lượng)" if luck["approximate"] else ""),
            ),
        ],
        "luck": [
            _row(
                BAT_TU,
                _luck_years(one),
                f"{_named(one)} · từ {one['from_age']} tuổi tròn · {one['ten_god']}"
                + (" · chứa năm xem" if one["current"] else ""),
            )
            for one in luck["pillars"]
        ],
        "annual": [
            _row(
                BAT_TU,
                "Năm xem",
                f"{annual['year']} · {_named(annual)} · nạp âm {annual['nap_am']}",
            ),
            _row(
                BAT_TU,
                "Tính từ",
                f"{_moment(annual['starts'])} đến {_moment(annual['ends'])} (Lập Xuân)",
            ),
            _row(
                BAT_TU,
                "Thập Thần",
                f"Can {annual['stem']} là {annual['ten_god']}. Tàng can: {_hidden(annual)}",
            ),
            *_relations(annual["relations"]),
        ],
    }


def compare_pages(whole: Content) -> dict[str, Any]:
    four, chart, period = whole.bat_tu, whole.chart, whole.period
    assert four
    heaven, birth, basis = chart["heaven"], chart["birth"], chart["basis"]
    master, luck, annual = four["day_master"], four["luck"], four["annual"]
    year_pillar = four["pillars"][0]
    names = {palace["id"]: palace["name"] for palace in chart["palaces"]}
    major = period["major"]
    current = next((one for one in luck["pillars"] if one["current"]), None)
    # Tử Vi counts age from 1 in the lunar year of birth, as its periods do.
    turns = ", ".join(
        f"{basis['lunar_year'] + palace['major_period']['start_age'] - 1} (cung {palace['name']})"
        for palace in sorted(chart["palaces"], key=lambda one: one["major_period"]["start_age"])[
            :10
        ]
    )
    groups = [
        (
            "Lịch dùng để tính",
            f"Ngày {basis['day']} tháng {basis['month']} năm {basis['lunar_year']} âm lịch",
            "Bốn trụ theo tiết khí: " + ", ".join(map(_named, four["pillars"])),
        ),
        ("Can chi năm sinh", birth["pillars"]["year"], _named(year_pillar)),
        (
            "Ngũ hành của bản thân",
            f"Bản mệnh (nạp âm năm sinh): {heaven['nap_am']}. Cục: {heaven['cuc']}",
            f"Nhật Chủ (can ngày sinh): {master['stem']} {master['element']}",
        ),
        ("Chiều đại vận", _WAYS[heaven["direction"]], luck["direction"].capitalize()),
        ("Các năm đổi đại vận", turns, ", ".join(
            f"{one['from_year']} ({_named(one)})" for one in luck["pillars"]
        )),
        (
            f"Đại vận trong năm {period['year']}",
            f"Cung {names[major['palace_id']]}, {major['start_age']}–{major['end_age']} tuổi âm",
            f"{_named(current)}, {_luck_years(current)}" if current else "Chưa vào đại vận nào",
        ),
        (
            f"Năm xem {period['year']}",
            f"{period['can_chi']}, {period['age']} tuổi âm, tiểu hạn ở cung "
            f"{names[period['minor']['palace_id']]}",
            f"{_named(annual)}, {annual['ten_god']} so với Nhật Chủ",
        ),
    ]  # fmt: skip
    return {
        "note": _NOTE,
        "groups": [
            {"title": title, "rows": [_row(TU_VI, TU_VI, first), _row(BAT_TU, BAT_TU, second)]}
            for title, first, second in groups
        ],
    }
