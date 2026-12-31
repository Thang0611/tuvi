"""Conditions of a book passage, judged against one chart with three outcomes.

MATCH and NOT_MATCH are only given when the chart and the wording settle the question. Anything
else is UNKNOWN with a reason: missing data, a table the source draws differently, or wording
with more than one reading. More facts can settle an UNKNOWN but never flip a settled result.

A condition is plain JSON: {"all": [...]}, {"any": [...]}, {"not": x}, {"agree": [readings]} or a
leaf {"is": name, ...}. LEAVES holds every leaf; a new kind of condition is one entry there.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any

from src.domain import tuvi_rules as rules
from src.domain.knowledge.facts import BRANCHES, MAJORS, STEMS, Facts, Palace, related, slug
from src.domain.knowledge.names import SAT_TINH, STARS

LEVELS = tuple(rules.BRIGHTNESS_NAMES.values())
# Reason codes and what a reader is told. docs/tuvi/knowledge-register.md, group R.
REASONS = {
    "no_data": "máy chưa có dữ kiện này",
    "source_table": "sách dùng bảng an sao khác máy ở điểm này",
    "ambiguous": "câu chữ của sách có hơn một cách hiểu",
    "star_name": "tên viết tắt chỉ được nhiều sao",
    "partial": "lá số chỉ có một phần của bộ sao",
    "distance": "sao chỉ chiếu hoặc nhị hợp, sách không nói rõ có tính không",
    "threshold": "sách nói nhiều sao mà không cho con số",
    "brightness": "sao bình hòa, hoặc có cả sao sáng lẫn sao mờ",
    "flip": "Thái Dương, Thái Âm gặp Tuần hoặc Triệt thì đảo tính",
    "borrowed": "cung không có chính tinh, sách không nói tính vị trí theo cung nào",
    "typo": "nghi sách in lỗi",
    "unread": "máy chưa hiểu hết câu",
    "unsupported": "loại điều kiện mới hơn phiên bản đang chạy",
}
MAX_DEPTH, MAX_LEAVES = 12, 80


class Truth(Enum):
    MATCH = "match"
    NOT_MATCH = "not_match"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Reason:
    code: str
    detail: str


@dataclass(frozen=True)
class Result:
    truth: Truth
    # Facts that settle a decided result, or that already hold for an UNKNOWN one.
    facts: tuple[str, ...] = ()
    reasons: tuple[Reason, ...] = ()
    # A major star of the opposite palace stood in for a missing one.
    borrowed: bool = False


@dataclass(frozen=True)
class Context:
    facts: Facts
    here: str
    # Stars, transformations and "độ sáng của X" that the source has differently for this chart.
    doubts: frozenset[str] = frozenset()
    # The source says an empty palace takes the major stars opposite as its own.
    borrow: bool = False
    # The palace is empty and the source lends it those stars. Set by evaluate().
    lent: bool = False


Node = Mapping[str, Any]


@dataclass(frozen=True)
class Leaf:
    keys: Mapping[str, Callable[[Any], bool]]
    run: Callable[[Context, Any], Result]
    # Groups of facts the leaf speaks about, used for coverage and for the personal layer.
    groups: Callable[[Any], set[str]]
    optional: Mapping[str, Callable[[Any], bool]] | None = None


LEAVES: dict[str, Leaf] = {}


def _unknown(code: str, detail: str, facts: tuple[str, ...] = ()) -> Result:
    return Result(Truth.UNKNOWN, facts, (Reason(code, detail),))


def _decided(value: bool, *facts: str) -> Result:
    return Result(Truth.MATCH if value else Truth.NOT_MATCH, facts)


def _once(facts: Iterable[str]) -> tuple[str, ...]:
    """Several stars can share one reason."""
    return tuple(dict.fromkeys(facts))


# --- Where a star sits

# Relations that satisfy a word, then relations the book leaves open for it.
DISTANCE: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "here": (("here",), ()),
    "trine": (("trine",), ()),
    "opposite": (("opposite",), ()),
    "pair": (("pair",), ()),
    "flank": (("flank",), ()),
    "aspect": (("trine", "opposite"), ("pair",)),
    "meet": (("here", "trine", "opposite"), ("pair",)),
    "near": (("here",), ("trine", "opposite", "pair")),
}


def _here(ctx: Context, node: Node) -> Palace:
    return ctx.facts.palace(node.get("of", ctx.here))


def _place(ctx: Context, node: Node, there: Palace, fact: str, name: str) -> Result:
    here = _here(ctx, node)
    counts, open_ = DISTANCE[node["at"]]
    facts = (fact,) if here is there else (fact, *_link(ctx, here, there))
    if any(related(here.branch, there.branch, item) for item in counts):
        return Result(Truth.MATCH, facts)
    if any(related(here.branch, there.branch, item) for item in open_):
        return _unknown("distance", name, facts)
    if node["at"] == "here" and name in MAJORS:
        # The major stars that are here answer it. The palace of the absent one explains nothing.
        fact = f"{here.id}.chinh_tinh"
    return Result(Truth.NOT_MATCH, (fact,))


def _link(ctx: Context, here: Palace, there: Palace) -> tuple[str, ...]:
    try:
        return (ctx.facts.link(here, there),)
    except ValueError:
        return ()


def _lent(ctx: Context, node: Node, name: str) -> bool:
    """Whether a missing major star is taken from the opposite palace."""
    return (
        ctx.borrow
        and "of" not in node
        and node["at"] == "here"
        and name in ctx.facts.opposite(ctx.here).majors
    )


def _seat(ctx: Context, node: Node, name: str) -> Result:
    if name in ctx.doubts:
        return _unknown("source_table", name)
    there = ctx.facts.where.get(name)
    if there is None:
        return _unknown("no_data", name)
    fact = f"{there.id}.sao.{slug(name)}"
    if _lent(ctx, node, name):
        link = ctx.facts.link(ctx.facts.palace(ctx.here), there)
        return Result(Truth.MATCH, (fact, link), borrowed=True)
    return _place(ctx, node, there, fact, name)


def _star(ctx: Context, node: Node) -> Result:
    return _seat(ctx, node, node["star"])


def _hoa(ctx: Context, node: Node) -> Result:
    name = f"Hóa {node['hoa']}"
    if name in ctx.doubts:
        return _unknown("source_table", name)
    there = ctx.facts.hoa.get(node["hoa"])
    if there is None:
        return _unknown("no_data", name)
    fact = f"{there.id}.hoa.{slug(node['hoa'])}"
    if ctx.lent and "of" not in node and node["at"] == "here":
        # The book lends the stars and does not say whether their transformations come along.
        if ctx.facts.carrier[node["hoa"]] in ctx.facts.opposite(ctx.here).majors:
            return _unknown("borrowed", name, (fact,))
    return _place(ctx, node, there, fact, name)


def _alone(ctx: Context, node: Node) -> Result:
    here = ctx.facts.palace(ctx.here)
    if ctx.borrow:
        there = ctx.facts.opposite(ctx.here)
        facts = (f"{there.id}.chinh_tinh", ctx.facts.link(here, there))
        return replace(_decided(len(there.majors) == 1, *facts), borrowed=True)
    return _decided(len(here.majors) == 1, f"{here.id}.chinh_tinh")


def _flank(ctx: Context, node: Node) -> Result:
    here, seats = _here(ctx, node), []
    for name in node["stars"]:
        if name in ctx.doubts:
            return _unknown("source_table", name)
        if name not in ctx.facts.where:
            return _unknown("no_data", name)
        seats.append(ctx.facts.where[name])
    sides = {palace.branch for palace in seats}
    held = sides == {(here.branch + 1) % 12, (here.branch - 1) % 12}
    facts = [
        f"{palace.id}.sao.{slug(name)}" for name, palace in zip(node["stars"], seats, strict=True)
    ]
    if held:
        facts += [f"{here.id}.giap.{palace.id}" for palace in seats]
    return _decided(held, *facts)


def _many(ctx: Context, node: Node) -> Result:
    """The book says "nhiều" without a number, so a count can rule it out but never confirm."""
    seats = [_seat(ctx, node, name) for name in node["stars"]]
    found = [seat for seat in seats if seat.truth is not Truth.NOT_MATCH]
    facts = _once(fact for seat in found for fact in seat.facts)
    if len(found) <= 1:
        return Result(Truth.NOT_MATCH, _once(fact for seat in seats for fact in seat.facts[:1]))
    present = sum(seat.truth is Truth.MATCH for seat in found)
    if present >= 2:
        return _unknown("threshold", node.get("text", ", ".join(node["stars"])), facts)
    return Result(
        Truth.UNKNOWN,
        facts,
        tuple(dict.fromkeys(reason for seat in found for reason in seat.reasons)),
    )


# --- How bright it is


def _side(ctx: Context, name: str) -> Reason | bool:
    """True for bright, False for dark, or why neither can be said."""
    palace = ctx.facts.where[name]
    level = palace.stars[name].level
    if f"độ sáng của {name}" in ctx.doubts:
        return Reason("source_table", f"độ sáng của {name}")
    if level is None:
        return Reason("no_data", f"độ sáng của {name}")
    if name in ("Thái Dương", "Thái Âm"):
        if palace.markers is None:
            return Reason("no_data", f"Tuần, Triệt ở cung có {name}")
        if palace.markers:
            return Reason("flip", name)
    if level == "Bình":
        return Reason("brightness", name)
    return level != "Hãm"


def _light(ctx: Context, node: Node) -> Result:
    """Some of the stars are there, and all that are there have the wanted light."""
    wanted = node["light"] == "bright"
    facts: list[str] = []
    reasons: list[Reason] = []
    fits: list[bool] = []
    away: list[str] = []
    for name in node["stars"]:
        seat = _seat(ctx, node, name)
        if seat.truth is Truth.NOT_MATCH:
            away += seat.facts
            continue
        facts += seat.facts
        if seat.truth is Truth.UNKNOWN:
            reasons += seat.reasons
        elif seat.borrowed:
            reasons.append(Reason("borrowed", name))
        elif isinstance(side := _side(ctx, name), Reason):
            reasons.append(side)
        else:
            fits.append(side is wanted)
    if not reasons and len(set(fits)) <= 1:
        truth = Truth.MATCH if fits and fits[0] else Truth.NOT_MATCH
        return Result(truth, _once(facts or away))
    return Result(
        Truth.UNKNOWN,
        _once(facts),
        tuple(reasons) or (Reason("brightness", ", ".join(node["stars"])),),
    )


def _level(ctx: Context, node: Node) -> Result:
    name = node["star"]
    seat = _seat(ctx, node, name)
    if seat.truth is not Truth.MATCH:
        return seat
    if seat.borrowed:
        return _unknown("borrowed", name, seat.facts)
    level = ctx.facts.where[name].stars[name].level
    if f"độ sáng của {name}" in ctx.doubts:
        return _unknown("source_table", f"độ sáng của {name}", seat.facts)
    if level is None:
        return _unknown("no_data", f"độ sáng của {name}", seat.facts)
    if node["in"] == ["Đắc"] and level in ("Miếu", "Vượng"):
        # Without miếu and vượng next to it, "đắc địa" may stand for any good place.
        return _unknown("ambiguous", "đắc địa có thể gồm cả miếu, vượng", seat.facts)
    return _decided(level in node["in"], *seat.facts)


# --- Palace and person


def _branch(ctx: Context, node: Node) -> Result:
    if ctx.borrow and "of" not in node:
        return _unknown("borrowed", "vị trí cung")
    here = _here(ctx, node)
    return _decided(BRANCHES[here.branch] in node["in"], f"{here.id}.chi")


def _marker(ctx: Context, node: Node) -> Result:
    here = _here(ctx, node)
    if node["marker"] == "Vô chính diệu":
        return _decided(not here.majors, f"{here.id}.chinh_tinh")
    if here.markers is None:
        return _unknown("no_data", node["marker"])
    return _decided(node["marker"] in here.markers, f"{here.id}.{slug(node['marker'])}")


def _stage(ctx: Context, node: Node) -> Result:
    there = next((item for item in ctx.facts.palaces if item.stage == node["stage"]), None)
    if there is None:
        return _unknown("no_data", "vòng Tràng Sinh")
    return _place(ctx, node, there, f"{there.id}.trang_sinh", node["stage"])


def _sits(ctx: Context, node: Node) -> Result:
    """A star sits at a named branch, whichever palace that is."""
    if node["star"] in ctx.doubts:
        return _unknown("source_table", node["star"])
    there = ctx.facts.where.get(node["star"])
    if there is None:
        return _unknown("no_data", node["star"])
    fact = f"{there.id}.sao.{slug(node['star'])}"
    return _decided(BRANCHES[there.branch] in node["in"], fact, f"{there.id}.chi")


def _body(ctx: Context, node: Node) -> Result:
    if ctx.facts.body is None:
        return _unknown("no_data", "cung an Thân")
    return _decided(ctx.facts.body.id in node["in"], "than_cu")


def _sex(ctx: Context, node: Node) -> Result:
    if ctx.facts.sex is None:
        return _unknown("no_data", "giới tính")
    return _decided(ctx.facts.sex == node["sex"], "gioi_tinh")


def _person(field: str, fact: str, name: str) -> Callable[[Context, Node], Result]:
    def run(ctx: Context, node: Node) -> Result:
        value = getattr(ctx.facts, field)
        return _decided(value in node["in"], fact) if value else _unknown("no_data", name)

    return run


def _unread(_: Context, node: Node) -> Result:
    return _unknown(node["why"], node["text"])


# --- Registry


def _one(allowed: Iterable[str]) -> Callable[[Any], bool]:
    names = frozenset(allowed)
    return lambda value: type(value) is str and value in names


def _some(allowed: Iterable[str], size: int | None = None) -> Callable[[Any], bool]:
    names = frozenset(allowed)
    return lambda value: (
        type(value) is list
        and bool(value)
        and all(type(item) is str and item in names for item in value)
        and len(set(value)) == len(value)
        and size in (None, len(value))
    )


def _text(value: Any) -> bool:
    return type(value) is str and 0 < len(value) <= 500


# Groups of chart facts. "ban_than" is about the person and belongs to no palace.
GROUPS = ("chinh_tinh", "tu_hoa", "sat_tinh", "tuan_triet", "phu_tinh")


def star_group(name: str) -> str:
    return "chinh_tinh" if name in MAJORS else "sat_tinh" if name in SAT_TINH else "phu_tinh"


def _star_groups(names: Iterable[str]) -> set[str]:
    return {star_group(name) for name in names}


_AT = _one(DISTANCE)
_OF = {"of": _one([ident for ident, _ in rules.PALACES] + ["than"])}
_PERSON = lambda _: {"ban_than"}  # noqa: E731
_BY_STAR = lambda node: _star_groups([node["star"]])  # noqa: E731
_BY_STARS = lambda node: _star_groups(node["stars"])  # noqa: E731

LEAVES |= {
    "star": Leaf({"star": _one(STARS), "at": _AT}, _star, _BY_STAR, _OF),
    "hoa": Leaf({"hoa": _one(rules.HOA_TYPES), "at": _AT}, _hoa, lambda _: {"tu_hoa"}, _OF),
    "light": Leaf(
        {"stars": _some(STARS), "at": _AT, "light": _one(("bright", "dark"))},
        _light,
        _BY_STARS,
        _OF,
    ),
    "level": Leaf({"star": _one(STARS), "at": _AT, "in": _some(LEVELS)}, _level, _BY_STAR, _OF),
    "many": Leaf({"stars": _some(STARS), "at": _AT}, _many, _BY_STARS, _OF | {"text": _text}),
    "flank": Leaf({"stars": _some(STARS, 2)}, _flank, _BY_STARS, _OF),
    "alone": Leaf({}, _alone, lambda _: {"chinh_tinh"}),
    "branch": Leaf({"in": _some(BRANCHES)}, _branch, lambda _: {"chinh_tinh"}, _OF),
    "marker": Leaf(
        {"marker": _one(("Tuần", "Triệt", "Vô chính diệu"))},
        _marker,
        lambda node: {"chinh_tinh" if node["marker"] == "Vô chính diệu" else "tuan_triet"},
        _OF,
    ),
    "stage": Leaf(
        {"stage": _one(rules.TRANG_SINH_RING), "at": _AT}, _stage, lambda _: {"phu_tinh"}, _OF
    ),
    "sits": Leaf({"star": _one(STARS), "in": _some(BRANCHES)}, _sits, _BY_STAR),
    "body": Leaf({"in": _some(ident for ident, _ in rules.PALACES)}, _body, _PERSON),
    "sex": Leaf({"sex": _one(("male", "female"))}, _sex, _PERSON),
    "stem": Leaf({"in": _some(STEMS)}, _person("stem", "tuoi.can", "can năm sinh"), _PERSON),
    "year": Leaf({"in": _some(BRANCHES)}, _person("year", "tuoi.chi", "chi năm sinh"), _PERSON),
    "element": Leaf(
        {"in": _some(rules.ELEMENTS)}, _person("element", "ban_menh", "bản mệnh"), _PERSON
    ),
    "cuc": Leaf({"in": _some(rules.CUC_NAMES.values())}, _person("cuc", "cuc", "cục"), _PERSON),
    "menh_cuc": Leaf(
        {
            "in": _some(
                [
                    "Mệnh Cục bình hòa",
                    "Mệnh sinh Cục",
                    "Cục sinh Mệnh",
                    "Mệnh khắc Cục",
                    "Cục khắc Mệnh",
                ]
            )
        },
        _person("menh_cuc", "menh_cuc", "Mệnh và Cục"),
        _PERSON,
    ),
    "unread": Leaf({"text": _text, "why": _one(REASONS)}, _unread, lambda _: set()),
}


# --- Walking a condition


def leaves(node: Node) -> list[Node]:
    if "is" in node:
        return [node]
    if "not" in node:
        return leaves(node["not"])
    parts = next(node[op] for op in ("all", "any", "agree") if op in node)
    return [leaf for part in parts for leaf in leaves(part)]


def _seats_major(leaf: Node) -> bool:
    if leaf["is"] == "alone":
        return True
    names = leaf.get("stars") or [leaf.get("star")]
    return leaf.get("at") == "here" and "of" not in leaf and not set(names).isdisjoint(MAJORS)


def evaluate(node: Node, ctx: Context) -> Result:
    """Judge a condition for one palace. Never raises for a condition that check() accepts."""
    lent = ctx.borrow and ctx.here != "than" and not ctx.facts.palace(ctx.here).majors
    # Only a condition about seated major stars looks across from an empty palace.
    borrow = lent and any(_seats_major(leaf) for leaf in leaves(node))
    return _run(node, replace(ctx, borrow=borrow, lent=lent))


def _run(node: Node, ctx: Context) -> Result:
    if "is" in node:
        leaf = LEAVES.get(node["is"])
        if leaf is None:
            return _unknown("unsupported", str(node["is"]))
        if "than" in (ctx.here, node.get("of")) and ctx.facts.body is None:
            return _unknown("no_data", "cung an Thân")
        return leaf.run(ctx, node)
    if "not" in node:
        inner = _run(node["not"], ctx)
        flipped = {Truth.MATCH: Truth.NOT_MATCH, Truth.NOT_MATCH: Truth.MATCH}
        return replace(inner, truth=flipped.get(inner.truth, inner.truth))
    op = next(item for item in ("all", "any", "agree") if item in node)
    parts = [_run(part, ctx) for part in node[op]]
    truths = [part.truth for part in parts]
    if op == "all":
        first, whole = Truth.NOT_MATCH, Truth.MATCH
    else:
        first, whole = Truth.MATCH, Truth.NOT_MATCH
    if op != "agree" and first in truths:
        return _join(first, [part for part in parts if part.truth is first])
    if len(set(truths)) == 1 and truths[0] is not Truth.UNKNOWN:
        return _join(whole if op != "agree" else truths[0], parts)
    result = _join(Truth.UNKNOWN, parts)
    if op == "agree" and not result.reasons:
        reason = Reason(node.get("why", "ambiguous"), node.get("text", ""))
        result = replace(result, reasons=(reason,))
    return result


def _join(truth: Truth, parts: list[Result]) -> Result:
    facts = [fact for part in parts if part.truth is not Truth.UNKNOWN for fact in part.facts]
    reasons = [reason for part in parts for reason in part.reasons]
    return Result(
        truth,
        _once(facts),
        tuple(dict.fromkeys(reasons)) if truth is Truth.UNKNOWN else (),
        any(part.borrowed for part in parts),
    )


def check(node: Any, depth: int = 0) -> list[str]:
    """Problems of a condition, empty when it can be judged."""
    if depth > MAX_DEPTH:
        return ["depth"]
    if type(node) is not dict:
        return ["shape"]
    if "is" in node:
        return _check_leaf(node)
    ops = [op for op in ("all", "any", "not", "agree") if op in node]
    extra = set(node) - {*ops, *(("why", "text") if ops == ["agree"] else ())}
    if len(ops) != 1 or extra:
        return ["shape"]
    if node.get("why", "ambiguous") not in REASONS or not _text(node.get("text", "x")):
        return ["shape"]
    if ops == ["not"]:
        return check(node["not"], depth + 1)
    parts = node[ops[0]]
    if type(parts) is not list or not parts:
        return ["shape"]
    problems = [problem for part in parts for problem in check(part, depth + 1)]
    if not problems and depth == 0 and len(leaves(node)) > MAX_LEAVES:
        return ["size"]
    return list(dict.fromkeys(problems))


def _check_leaf(node: dict[str, Any]) -> list[str]:
    name = node["is"]
    leaf = LEAVES.get(name) if type(name) is str else None
    if leaf is None:
        return [f"unsupported:{name}"]
    optional = leaf.optional or {}
    problems = [key for key, valid in leaf.keys.items() if key not in node or not valid(node[key])]
    for key, value in node.items():
        if key != "is" and key not in leaf.keys:
            if key not in optional or not optional[key](value):
                problems.append(key)
    return [f"{name}.{key}" for key in problems]


def groups(node: Node) -> set[str]:
    found: set[str] = set()
    for leaf in leaves(node):
        if leaf["is"] in LEAVES:
            found |= LEAVES[leaf["is"]].groups(leaf)
    return found


def layer(node: Node) -> str:
    """ "khung" when only the frame of major stars decides, else "rieng"."""
    return "khung" if groups(node) <= {"chinh_tinh"} else "rieng"
