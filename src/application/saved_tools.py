"""Tools that run on a chart the customer has saved, so nobody types the same birth twice (FR-49).

Only what is asked comes from the customer. The birth is the one the chart was cast from.
"""

from collections.abc import Mapping
from typing import Any

from src.domain import calendar
from src.domain.tool_error import ToolError
from src.domain.tools import TOOLS

# What may be asked of each tool, apart from the birth.
ASKS: dict[str, frozenset[str]] = {
    "van-han": frozenset({"year", "month"}),
    "ngay-ca-nhan": frozenset({"on"}),
    "bat-tu": frozenset({"target_year", "local"}),
}
_BIRTH = ("calendar", "date", "is_leap_month", "lunar", "time", "sex", "zone")


def _closer(birth: dict[str, Any], local: Any) -> dict[str, Any]:
    """The saved hour with its minute. It may say more than the chart does, never something else."""
    exact = {"kind": "exact", "local": local}
    try:
        hour = calendar.branch_of(exact)
    except calendar.CalendarError:
        raise ToolError("Hãy nhập giờ theo dạng 14:30.", "local") from None
    if hour != calendar.branch_of(birth["time"]):
        raise ToolError("Giờ này nằm ngoài giờ sinh đã lưu của lá số.", "local")
    return {**birth, "time": exact}


def run(birth: Mapping[str, Any], tool: str, asked: dict[str, Any]) -> dict[str, Any]:
    if not asked.keys() <= ASKS[tool]:
        raise ToolError("Dữ liệu gửi lên không hợp lệ.")
    own = {key: birth[key] for key in _BIRTH if key in birth}
    local = asked.pop("local", None)
    if local is not None:
        own = _closer(own, local)
    return TOOLS[tool]({**own, **asked})
