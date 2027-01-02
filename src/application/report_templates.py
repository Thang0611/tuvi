"""The templates a report can be made with (FR-71).

An entry and its Typst file belong together. Once a template has made a file, neither its file nor
what is fed to it changes: a new look or new contents are a new entry with a new id.
"""

from collections.abc import Mapping
from typing import Any, NamedTuple

from src.application.report import FIRST, TEMPLATE

BOTH, BOTH_FIRST = "song-he-2", "song-he-1"


class Template(NamedTuple):
    id: str
    version: int
    name: str
    summary: str
    # The chapters in the order of the file.
    contents: tuple[str, ...]
    # How many charts it is made from.
    charts: int
    systems: tuple[str, ...]
    conditions: str
    # In apps/worker.
    file: str


_NEEDS = (
    "Lá số đã mua trọn hoặc mua lẻ đủ mọi phần, và đã đồng ý cho xử lý dữ liệu bằng AI. "
    "Không tính thêm tiền."
)
_START = ("Lá số", "Tổng quan", "Bài luận từng cung và chuyên đề", "Phần không có bài luận")
_END = "Giới hạn và nguồn"
_TOLD = ("Lá số", "Điều nổi bật", "Mười hai cung", "Các chuyên đề", "Năm xem")
_FOUR = ("Bát Tự: bốn trụ", "Bát Tự: đại vận và năm xem", "Điểm chung và khác biệt")
_ROUGH = " Giờ sinh phải đủ chính xác để biết trụ khi sát ngày đổi tiết khí."
# The two newest share a file: the one of both systems has three chapters more.
_FILE = f"{TEMPLATE}.typ"

TEMPLATES: Mapping[str, Template] = {
    one.id: one
    for one in (
        Template(
            TEMPLATE,
            2,
            "Trọn lá số",
            "Báo cáo Tử Vi của một lá số: bảng lá số, lời giải nghĩa cả mười hai cung, các bài luận bạn đã có "
            "và dữ kiện năm xem.",
            (*_TOLD, "Giới hạn và phiên bản"),
            1,
            ("tu_vi",),
            _NEEDS,
            _FILE,
        ),
        Template(
            BOTH,
            2,
            "Tử Vi và Bát Tự",
            "Như báo cáo trọn lá số, thêm bốn trụ, đại vận Bát Tự và phần đặt hai hệ cạnh nhau. "
            "Phần Bát Tự chỉ có dữ kiện do máy tính, không có lời luận.",
            (*_TOLD, *_FOUR, "Giới hạn và phiên bản"),
            1,
            ("tu_vi", "bat_tu"),
            _NEEDS + _ROUGH,
            _FILE,
        ),
        # Nobody asks for these any more. Their reports can still be made again.
        Template(
            FIRST,
            1,
            "Trọn lá số",
            "Báo cáo Tử Vi của một lá số: bảng lá số, câu sách, bài luận và dữ kiện năm xem.",
            (*_START, "Năm xem", _END),
            1,
            ("tu_vi",),
            _NEEDS,
            f"{FIRST}.typ",
        ),
        Template(
            BOTH_FIRST,
            1,
            "Tử Vi và Bát Tự",
            "Như báo cáo trọn lá số, thêm bốn trụ, đại vận Bát Tự và phần đặt hai hệ cạnh nhau. "
            "Phần Bát Tự chỉ có dữ kiện do máy tính, không có lời luận.",
            (*_START, "Năm xem", *_FOUR, _END),
            1,
            ("tu_vi", "bat_tu"),
            _NEEDS + _ROUGH,
            f"{BOTH_FIRST}.typ",
        ),
    )
}
OFFERED = (TEMPLATE, BOTH)


def input_schema(template: Template) -> dict[str, Any]:
    """What POST /v1/reports takes for this template."""
    return {
        "type": "object",
        "required": ["profile_id", "year"],
        "additionalProperties": False,
        "properties": {
            "profile_id": {"type": "string", "format": "uuid"},
            "year": {"type": "integer", "minimum": 1900, "maximum": 2100},
            "template": {"const": template.id},
        },
    }
