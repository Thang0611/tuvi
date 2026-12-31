"""Chooses the statements of the library that hold for one palace of one chart.

Retrievers only propose. Every proposal is judged by its own condition, so a new way of searching
can find more but can never turn a statement that does not fit the chart into evidence. A book, a
school or a kind of condition is data or one registry entry; nothing here names any of them.
"""

import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any, Protocol

from src.domain import tuvi_rules as rules
from src.domain.knowledge.conditions import (
    DISTANCE,
    GROUPS,
    Context,
    Node,
    Reason,
    Truth,
    evaluate,
    groups,
    leaves,
    star_group,
)
from src.domain.knowledge.facts import Facts, slug
from src.domain.knowledge.mentions import find, plain
from src.domain.knowledge.names import SAT_TINH, STARS
from src.domain.knowledge.sexes import ABOUT_THEM, theirs
from src.domain.knowledge.tone import CUT, care, mild, polarity
from src.domain.lunar import BRANCHES, STEMS
from src.domain.rulesets import BUILTIN, RuleSet, compare

Unit = dict[str, Any]
Source = Mapping[str, Any]
# How much the library has to say, never how right it is.
LABELS = {
    "chua_co": "chưa có tài liệu",
    "mot_nguon": "một nguồn",
    "nhieu_nguon": "nhiều nguồn độc lập",
    "trai_nhau": "các nguồn trái nhau",
}


@dataclass(frozen=True)
class Ask:
    """What a retriever gets to know."""

    facts: Facts
    here: str
    # Stars and transformations that some source places differently for this birth year.
    doubts: frozenset[str]


class Retriever(Protocol):
    def propose(self, ask: Ask) -> Iterable[str]:
        """IDs of statements worth judging for this palace."""


@dataclass(frozen=True)
class Finding:
    unit: Unit
    truth: Truth
    facts: tuple[str, ...]
    reasons: tuple[Reason, ...] = ()
    borrowed: bool = False
    # A statement with a narrower condition holds as well.
    general: bool = False
    # Statements with the same condition and the opposite verdict.
    opposed: tuple[str, ...] = ()


@dataclass(frozen=True)
class Coverage:
    # Facts of one group in the palace, and those a matching statement rests on.
    facts: tuple[str, ...]
    cited: tuple[str, ...]
    label: str
    # Statements about this group that could not be settled, by reason.
    open: Mapping[str, int]


@dataclass(frozen=True)
class Evidence:
    here: str
    matched: tuple[Finding, ...] = ()
    unknown: tuple[Finding, ...] = ()
    # Text without a condition. It explains, it proves nothing about this chart.
    background: tuple[Unit, ...] = ()
    coverage: Mapping[str, Coverage] = field(default_factory=dict)


# --- Which condition contains which


def implies(first: Node, second: Node) -> bool:
    """Whether the first condition contains the second. False when the shape does not show it."""
    if first == second:
        return True
    if "all" in second:
        return all(implies(first, part) for part in second["all"])
    if "any" in first:
        return all(implies(part, second) for part in first["any"])
    if "agree" in second:
        return all(implies(first, part) for part in second["agree"])
    if "any" in second and any(implies(first, part) for part in second["any"]):
        return True
    for op in ("all", "agree"):
        if op in first:
            return any(implies(part, second) for part in first[op])
    if "not" in first and "not" in second:
        return implies(second["not"], first["not"])
    return "is" in first and "is" in second and _leaf_implies(first, second)


def _leaf_implies(first: Node, second: Node) -> bool:
    if first.get("of") != second.get("of"):
        return False
    kind, other = first["is"], second["is"]
    if "at" in first and "at" in second:
        counts = set(DISTANCE[first["at"]][0]) <= set(DISTANCE[second["at"]][0])
        if kind == other == "hoa":
            return counts and first["hoa"] == second["hoa"]
        if kind not in ("star", "level") or other not in ("star", "level"):
            return False
        if not counts or first["star"] != second["star"]:
            return False
        return other == "star" or (kind == "level" and set(first["in"]) <= set(second["in"]))
    if kind != other or "in" not in first or "in" not in second:
        return False
    rest = {key: value for key, value in first.items() if key != "in"}
    return rest == {key: value for key, value in second.items() if key != "in"} and set(
        first["in"]
    ) <= set(second["in"])


# --- Looking statements up


def _keys(node: Node) -> frozenset[str] | None:
    """Names of which at least one must be in the palace, or the condition cannot hold."""
    if "is" in node:
        if "of" in node:
            return None
        if node["is"] == "marker":
            return frozenset({node["marker"]})
        if node.get("at") != "here":
            return None
        if node["is"] == "hoa":
            return frozenset({f"Hóa {node['hoa']}"})
        names = node.get("stars") or ([node["star"]] if "star" in node else None)
        return frozenset(names) if names else None
    if "not" in node:
        return None
    if "all" in node:
        known = [keys for part in node["all"] if (keys := _keys(part)) is not None]
        return min(known, key=len, default=None)
    parts = [_keys(part) for part in node.get("any") or node["agree"]]
    if any(keys is None for keys in parts):
        return None
    return frozenset().union(*(keys for keys in parts if keys is not None))


class ByKey:
    """Finds statements by the stars that have to sit in the palace."""

    def __init__(self, units: Iterable[Unit]) -> None:
        self.all: dict[str, list[str]] = {}
        self.free: dict[str, list[str]] = {}
        self.by_key: dict[tuple[str, str], list[str]] = {}
        for unit in units:
            keys = _keys(unit["when"]) if unit["when"] else frozenset()
            for here in unit["scope"]:
                self.all.setdefault(here, []).append(unit["id"])
                if keys is None:
                    self.free.setdefault(here, []).append(unit["id"])
                for key in keys or ():
                    self.by_key.setdefault((here, key), []).append(unit["id"])

    def propose(self, ask: Ask) -> Iterable[str]:
        facts, here = ask.facts, ask.here
        if here == "than" and facts.body is None:
            return self.all.get(here, [])
        palace = facts.palace(here)
        names = {*palace.stars, *ask.doubts, *(STARS - facts.where.keys())}
        # An empty palace may borrow the major stars opposite, and their transformations with them.
        seats = (palace,) if palace.majors else (palace, facts.opposite(here))
        names |= {f"Hóa {kind}" for kind in rules.HOA_TYPES if facts.hoa.get(kind, palace) in seats}
        names |= {"Tuần", "Triệt"} if palace.markers is None else palace.markers
        if not palace.majors:
            names |= {"Vô chính diệu", *facts.opposite(here).majors}
        found = list(self.free.get(here, []))
        for name in names:
            found += self.by_key.get((here, name), ())
        return found


# --- What a source or a rule release draws differently

_STARS_OF_ROW = {
    "khoi_viet": ("Thiên Khôi", "Thiên Việt"),
    "luu_ha": ("Lưu Hà",),
    "thien_tru": ("Thiên Trù",),
    "thien_quan": ("Thiên Quan",),
    "thien_phuc": ("Thiên Phúc",),
}


def moved(ruleset: RuleSet, facts: Facts) -> frozenset[str]:
    """Names a rule release changed for this chart since the sources were compared with it."""
    if ruleset is BUILTIN:
        return frozenset()
    options = facts.chart["options"]
    names: set[str] = set()
    for row in compare(replace(BUILTIN, options=options), replace(ruleset, options=options)):
        table, before, after = row["table"], row["before"], row["after"]
        if table == "brightness":
            seat = facts.where[row["row"]].branch
            if before[seat] != after[seat]:
                names.add(f"độ sáng của {row['row']}")
        elif row["row"] == facts.stem:
            stars = (
                [f"Hóa {kind}" for kind in rules.HOA_TYPES]
                if table == "tu_hoa"
                else _STARS_OF_ROW[table]
            )
            names |= {
                star for star, old, new in zip(stars, before, after, strict=True) if old != new
            }
    return frozenset(names)


def _differs(source: Source, facts: Facts) -> frozenset[str]:
    """Names this source places differently for this birth year."""
    return frozenset(
        star
        for cell in source["differences"]
        if facts.stem in cell.get("stems", [facts.stem])
        and facts.year in cell.get("years", [facts.year])
        for star in cell["stars"]
    )


def compatible(source: Source, options: Mapping[str, str]) -> bool:
    """A source serves only charts cast the way it says it casts them."""
    return all(options[key] in source["options"].get(key, ()) for key in rules.OPTIONS)


# --- The library


def _milder(unit: Unit) -> Unit:
    """Only the heavy sentences of a statement are kept from a reader, not all of it. A label whose
    reason no word shows covers the whole."""
    quote = mild(unit["quote"]) if unit["care"] else ""
    if quote in ("", unit["quote"]):
        return unit
    return {**unit, "quote": quote, "care": [], "polarity": _tone(quote)}


def _tone(quote: str) -> str:
    # As in the pack, the words of the condition count for nothing, and a gap ends a sentence.
    said = quote.partition(":")[2] or quote
    return polarity(said.replace(CUT, "."))


def _printed(unit: Unit) -> Unit:
    return _milder(unit) | {"partial": _partial(unit)}


def _told_to(unit: Unit, printed: Unit, sex: str) -> Unit | None:
    """The statement for a man or for a woman, None when it speaks of the other one alone.
    printed: as everybody reads it. Most are about everybody, and reading one takes a while."""
    if not ABOUT_THEM.issuperset(unit["scope"]):
        return printed
    quote = theirs(unit["quote"], sex)
    if quote is None or quote == unit["quote"]:
        return printed if quote else None
    # Labels that no word explains stay, the others go with their words.
    gone = {*care(unit["quote"])} - {*care(quote)}
    left = [label for label in unit["care"] if label not in gone]
    return _printed({**unit, "quote": quote, "care": left, "polarity": _tone(quote)})


# What an unread remark in a condition may quote is no name that was checked.
_NAMED = ("star", "stars", "marker", "hoa", "in")
_SAT = re.compile(r"Sát (?:tinh|diệu)\b")
# "Tọa thủ" opens a line, "Bắc Đẩu tinh" is a kind of stars, "Âm cung" a side of the chart.
_NO_STAR = re.compile(r"Tọa thủ\b|Đẩu tinh\b|(?:Âm|Dương)\b")
_ON_A_CHART = frozenset(
    (*STARS, *(f"Hóa {name}" for name in rules.HOA_TYPES), "Tuần", "Triệt", "Sát tinh")
    + BRANCHES
    + STEMS
)


def _checked(unit: Unit) -> set[str]:
    """Every name the condition of a statement looks at, and those its headings give."""
    found: set[str] = set()
    for leaf in leaves(unit["when"]):
        for key in _NAMED:
            value = leaf.get(key, ())
            found.update([value] if isinstance(value, str) else value)
    found |= {f"Hóa {name}" for name in rules.HOA_TYPES if name in found}
    if found.issuperset(SAT_TINH):
        found.add("Sát tinh")
    return found.union(*map(_named, unit["path"]))


@lru_cache(maxsize=4096)
def _named(heading: str) -> frozenset[str]:
    """One heading stands above many statements."""
    return frozenset().union(*(mention.names for mention in find(plain(heading))))


def _partial(unit: Unit) -> bool:
    """Whether a statement names a star, a year or a place that its condition does not look at.
    "Mờ ám, nhưng đối với tuổi Đinh lại tốt đẹp" holds as a whole for nobody we know of."""
    if not unit["when"]:
        return False
    checked, text = _checked(unit), plain(unit["quote"])
    for mention in find(text):
        if "cung Thân" in mention.names or _NO_STAR.match(text, mention.start):
            continue
        names = {re.sub("^(?:can|chi|hành) ", "", name) for name in mention.names}
        if _SAT.match(text, mention.start):
            names = {"Sát tinh"}
        if names & _ON_A_CHART and not names & checked:
            return True
    return False


class Library:
    """The statements of one release. Built once, then asked for many charts."""

    def __init__(
        self,
        sources: Iterable[Source],
        units: Iterable[Unit],
        retrievers: Sequence[Callable[[Iterable[Unit]], Retriever]] = (ByKey,),
    ) -> None:
        self.sources = {source["id"]: source for source in sources}
        units = list(units)
        self.units: dict[str, Unit] = {unit["id"]: _printed(unit) for unit in units}
        # Who the chart was cast for decides which words of a statement are about them.
        self._told: dict[str, dict[str, Unit]] = {
            sex: {
                unit["id"]: told
                for unit in units
                if (told := _told_to(unit, self.units[unit["id"]], sex))
            }
            for sex in ("male", "female")
        }
        if any(unit["source"] not in self.sources for unit in self.units.values()):
            raise ValueError("A statement without its source")
        self._order = {ident: at for at, ident in enumerate(self.units)}
        self._groups = {
            ident: groups(unit["when"]) if unit["when"] else set()
            for ident, unit in self.units.items()
        }
        self._contained: dict[tuple[str, str], bool] = {}
        self.retrievers = [make(self.units.values()) for make in retrievers]

    def told_to(self, sex: str | None) -> Mapping[str, Unit]:
        """The statements as this person reads them. What is said of the other sex is not there."""
        return self._told.get(sex or "", self.units)

    def palace(self, facts: Facts, here: str, ruleset: RuleSet = BUILTIN) -> Evidence:
        return self._palace(facts, here, self._doubts(facts, ruleset))

    def chart(
        self, facts: Facts, places: Iterable[str], ruleset: RuleSet = BUILTIN
    ) -> dict[str, Evidence]:
        doubts = self._doubts(facts, ruleset)
        return {here: self._palace(facts, here, doubts) for here in places}

    def _doubts(self, facts: Facts, ruleset: RuleSet) -> dict[str, frozenset[str]]:
        """Sources that may speak about this chart, each with the names to leave open."""
        changed = moved(ruleset, facts)
        return {
            ident: _differs(source, facts) | changed
            for ident, source in self.sources.items()
            if compatible(source, facts.chart["options"])
        }

    def _palace(self, facts: Facts, here: str, doubts: Mapping[str, frozenset[str]]) -> Evidence:
        units = self.told_to(facts.sex)
        usable = [
            unit
            for unit in units.values()
            if unit["when"] is None and here in unit["scope"] and unit["source"] in doubts
        ]
        ask = Ask(facts, here, frozenset().union(*doubts.values()))
        proposed = {ident for item in self.retrievers for ident in item.propose(ask)}
        matched: list[Finding] = []
        unknown: list[Finding] = []
        for ident in sorted(proposed & units.keys(), key=self._order.__getitem__):
            unit = units[ident]
            if not unit["when"] or here not in unit["scope"] or unit["source"] not in doubts:
                continue
            context = Context(facts, here, doubts[unit["source"]], unit["borrow"])
            result = evaluate(unit["when"], context)
            if result.truth is not Truth.NOT_MATCH:
                kept = matched if result.truth is Truth.MATCH else unknown
                kept.append(
                    Finding(unit, result.truth, result.facts, result.reasons, result.borrowed)
                )
        matched = self._related(matched)
        return Evidence(
            here,
            tuple(matched),
            tuple(unknown),
            tuple(usable),
            self._coverage(facts, here, matched, unknown),
        )

    def _contains(self, first: str, second: str) -> bool:
        key = (first, second)
        if key not in self._contained:
            self._contained[key] = implies(self.units[first]["when"], self.units[second]["when"])
        return self._contained[key]

    def _related(self, matched: list[Finding]) -> list[Finding]:
        """Marks statements behind a narrower one, and pairs that say the opposite."""
        found = []
        for item in matched:
            me = item.unit["id"]
            general, opposed = False, []
            for other in matched:
                them = other.unit["id"]
                if me == them or not self._contains(them, me):
                    continue
                if not self._contains(me, them):
                    general = True
                elif {item.unit["polarity"], other.unit["polarity"]} == {"tot", "xau"}:
                    opposed.append(them)
            found.append(replace(item, general=general, opposed=tuple(opposed)))
        return found

    def _voice(self, finding: Finding) -> str:
        """Books that copy each other count as one voice."""
        return str(self.sources[finding.unit["source"]]["lineage"])

    def _coverage(
        self, facts: Facts, here: str, matched: list[Finding], unknown: list[Finding]
    ) -> dict[str, Coverage]:
        if here == "than" and facts.body is None:
            return {}
        palace = facts.palace(here)
        empty = f"{palace.id}.chinh_tinh"
        own: dict[str, list[str]] = {group: [] for group in GROUPS}
        for name in palace.stars:
            own[star_group(name)].append(f"{palace.id}.sao.{slug(name)}")
        if not palace.majors:
            own["chinh_tinh"].append(empty)
        own["tu_hoa"] += [
            f"{palace.id}.hoa.{slug(kind)}" for kind, there in facts.hoa.items() if there is palace
        ]
        own["tuan_triet"] += [f"{palace.id}.{slug(name)}" for name in sorted(palace.markers or ())]
        rests = [
            (item, {*item.facts, empty} if item.borrowed else set(item.facts)) for item in matched
        ]
        voice = {item.unit["id"]: self._voice(item) for item in matched}
        result = {}
        for group, named in own.items():
            about = [item for item, cited in rests if not cited.isdisjoint(named)]
            voices = {voice[item.unit["id"]] for item in about}
            split = any(
                voice[other] != voice[item.unit["id"]] for item in about for other in item.opposed
            )
            reasons = Counter(
                code
                for item in unknown
                if group in self._groups[item.unit["id"]]
                for code in {reason.code for reason in item.reasons}
            )
            result[group] = Coverage(
                tuple(named),
                tuple(name for name in named if any(name in cited for _, cited in rests)),
                "trai_nhau"
                if split
                else ("chua_co", "mot_nguon", "nhieu_nguon")[min(len(voices), 2)],
                dict(sorted(reasons.items())),
            )
        return result
