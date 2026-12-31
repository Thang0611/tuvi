"""Says a condition in plain Vietnamese, so a person can compare it with the quoted sentence."""

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from src.domain import tuvi_rules as rules
from src.domain.knowledge.conditions import REASONS, Node

PLACES = dict(rules.PALACES) | {"than": "Thân"}
_AT = {
    "here": "tọa thủ",
    "trine": "ở cung tam hợp",
    "opposite": "ở cung xung chiếu",
    "pair": "ở cung nhị hợp",
    "flank": "ở cung giáp",
    "aspect": "chiếu",
    "meet": "tọa thủ hoặc chiếu",
    "near": "gặp",
}


def listed(names: Iterable[str], last: str = "hoặc") -> str:
    *head, tail = names
    return f"{', '.join(head)} {last} {tail}" if head else tail


def _leaf(node: Node) -> str:
    kind, at = node["is"], _AT.get(node.get("at", ""), "")
    names = listed(node.get("in", ["?"]))
    stars = ", ".join(node.get("stars", ()))
    light = "sáng" if node.get("light") == "bright" else "mờ"
    known: dict[str, Callable[[], str]] = {
        "star": lambda: f"{node['star']} {at}",
        "hoa": lambda: f"Hóa {node['hoa']} {at}",
        "light": lambda: f"{stars} {at} và {light}",
        "level": lambda: f"{node['star']} {at}, {names}",
        "many": lambda: f"nhiều sao trong nhóm {stars} {at}",
        "flank": lambda: f"{listed(node['stars'], 'và')} giáp hai bên",
        "alone": lambda: "chỉ có một chính tinh",
        "branch": lambda: f"cung ở {names}",
        "marker": lambda: f"có {node['marker']}",
        "stage": lambda: f"{node['stage']} {at}",
        "sits": lambda: f"{node['star']} ở {names}",
        "body": lambda: f"Thân ở {listed(PLACES[ident] for ident in node['in'])}",
        "sex": lambda: "nam" if node["sex"] == "male" else "nữ",
        "stem": lambda: f"tuổi {names}",
        "year": lambda: f"tuổi {names}",
        "element": lambda: f"mệnh {names}",
        "cuc": lambda: names,
        "menh_cuc": lambda: names,
        "unread": lambda: f"chưa xét được “{node['text']}” ({REASONS[node['why']]})",
    }
    return known[kind]() if kind in known else f"loại điều kiện {kind}"


def describe(node: Node) -> str:
    if "is" in node:
        text = _leaf(node)
        return f"tại {PLACES[node['of']]}: {text}" if "of" in node else text
    if "not" in node:
        return f"không ({describe(node['not'])})"
    op = next(item for item in ("all", "any", "agree") if item in node)
    parts = [
        text if "is" in part or len(node[op]) == 1 else f"({text})"
        for part in node[op]
        for text in [describe(part)]
    ]
    if op == "agree":
        return "đúng theo mọi cách hiểu: " + " / ".join(parts)
    return (" và " if op == "all" else " hoặc ").join(parts)


def difference(cell: Mapping[str, Any]) -> str:
    """One cell of the casting tables that a book prints differently."""
    who = ", ".join([*cell.get("stems", ()), *cell.get("years", ())])
    return f"Tuổi {who}: {', '.join(cell['stars'])}. {cell['why']}"
