"""The format of a knowledge pack and the check it must pass before it is stored.

A pack holds the profile of one source, every printed line of the imported chapters and the
statements read from them. verify() recomputes quotes, pages, coverage and the technical problems
from those lines, so the importer does not have to trust whoever built the pack.

The technical verdict says that a program read the text consistently. It says nothing about
whether the book is right: that is the separate expert status, which no program may set.
"""

import json
import re
from collections.abc import Iterable, Mapping
from functools import cache
from hashlib import sha256
from typing import Any

from src.domain import tuvi_rules as rules
from src.domain.knowledge.conditions import Context, Node, Truth, check, evaluate, layer, leaves
from src.domain.knowledge.facts import BRANCHES, STEMS, Facts, frame
from src.domain.knowledge.names import STARS
from src.domain.knowledge.tone import CARE, polarity

FORMAT = 1
HEADING = "đề mục"
# Raise when the reading or the checks change, so an old verdict is not mistaken for a new one.
CHECKER = "2027.01.01.4"
KINDS = ("luat", "ban_cau_truc", "doan_van")
LAYERS = ("khung", "rieng", "nen")
POLARITY = ("tot", "xau", "lan", "khong_ro")
PROBLEMS = {
    "impossible": "Không lá số nào thỏa được điều kiện, nên câu chữ có lỗi",
    "overlap": "Hai gạch cùng đề mục nhận cùng một trường hợp mà nói khác nhau",
    "casting": "Câu dạy cách an sao, không phải lời luận",
    "naming": "Câu chỉ đặt tên cho một thế sao, không có lời luận",
}
SOURCE_TEXTS = ("id", "title", "author", "lineage", "school", "rights")
SOURCE_CHOICES = {
    "edition": ("trang_in", "go_lai", "ocr", "dich", "dich_may"),
    "authorship": ("co_ten", "gan_ten", "khong_ro"),
}
PALACES = (*(ident for ident, _ in rules.PALACES), "than")
_CASTING = re.compile(r"đếm theo chiều (?:thuận|nghịch)|kể là (?:giờ|tháng|năm) \w+", re.IGNORECASE)
# Asked to explain such a sentence, a writer makes up a trait for the reader.
_NAMING = re.compile(r"[^.:;]+ gọi (?:tắt )?là [^.:;]+\.")
_PARTS = {"format", "checker", "source", "text_sha256", "lines", "units"}
_UNIT = {
    "id", "scope", "path", "pages", "lines", "quote", "verse", "when", "borrow", "kind", "layer",
    "polarity", "care", "nested", "notes", "problems",
}  # fmt: skip


def canon(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def unit_id(source: str, unit: Mapping[str, Any]) -> str:
    """The content decides the ID, so importing the same statement twice changes nothing."""
    parts = [source, *(unit[key] for key in ("scope", "path", "quote", "verse", "when", "borrow"))]
    return sha256(canon(parts).encode()).hexdigest()[:20]


def kind(when: Node | None) -> str:
    if when is None:
        return "doan_van"
    return "ban_cau_truc" if any(leaf["is"] == "unread" for leaf in leaves(when)) else "luat"


def printed(lines: list[dict[str, Any]], start: int, end: int) -> str:
    """The words of a run of lines as one text, without page headers."""
    texts = [line["text"] for line in lines[start:end] if line["use"] == "unit"]
    return re.sub(r"\s+", " ", " ".join(texts)).strip()


# --- What a program can find wrong with a statement


@cache
def frames() -> tuple[Facts, ...]:
    return tuple(frame(menh, tu_vi) for menh in range(12) for tu_vi in range(12))


def judged(
    when: Node, scope: Iterable[str], borrow: bool
) -> Iterable[tuple[tuple[str, int], Truth]]:
    """The condition on each of the 144 frames of major stars."""
    # The palace of Thân can be any of the twelve, and each of them is some Mệnh.
    for here in dict.fromkeys("menh" if ident == "than" else ident for ident in scope):
        for i, facts in enumerate(frames()):
            yield (here, i), evaluate(when, Context(facts, here, borrow=borrow)).truth


def problems_of(quote: str, when: Node | None, scope: Iterable[str], borrow: bool) -> list[str]:
    """Problems that show in the statement alone. "overlap" needs its neighbours."""
    found = []
    if when and all(truth is Truth.NOT_MATCH for _, truth in judged(when, scope, borrow)):
        found.append("impossible")
    if _CASTING.search(quote):
        found.append("casting")
    if _NAMING.fullmatch(quote) and polarity(quote) == "khong_ro":
        found.append("naming")
    return found


# --- Checking a pack


def _source_problems(source: Any) -> list[str]:
    if type(source) is not dict:
        return ["source"]
    wrong = [
        key for key in SOURCE_TEXTS if type(source.get(key)) is not str or not source[key].strip()
    ]
    if not wrong and not re.fullmatch(r"[a-z0-9-]{2,40}", source["id"]):
        wrong.append("id")
    wrong += [key for key, allowed in SOURCE_CHOICES.items() if source.get(key) not in allowed]
    options = source.get("options")
    if type(options) is not dict or set(options) != set(rules.OPTIONS):
        wrong.append("options")
    elif any(
        type(v) is not list or not set(v) <= set(rules.OPTIONS[k]) for k, v in options.items()
    ):
        wrong.append("options")
    differences = source.get("differences", [])
    if type(differences) is not list or not all(map(_difference, differences)):
        wrong.append("differences")
    relations = source.get("relations", [])
    if type(relations) is not list or not all(map(_relation, relations)):
        wrong.append("relations")
    measured = source.get("measured", {})
    if type(measured) is not dict or not all(type(value) is int for value in measured.values()):
        wrong.append("measured")
    known = {*SOURCE_TEXTS, *SOURCE_CHOICES, "options", "differences", "relations", "measured"}
    wrong += sorted(set(source) - known)
    return [f"source.{key}" for key in dict.fromkeys(wrong)]


def _difference(item: Any) -> bool:
    """A cell of the casting tables that the source prints differently."""
    if type(item) is not dict or not set(item) <= {"stems", "years", "stars", "why"}:
        return False
    lists = [item.get(key, []) for key in ("stems", "years", "stars")]
    if any(type(value) is not list or not all(type(x) is str for x in value) for value in lists):
        return False
    stems, years, stars = map(set, lists)
    return (
        type(item.get("why")) is str
        and bool(item["why"].strip())
        and bool(stars)
        and stars <= {*STARS, *(f"Hóa {kind}" for kind in rules.HOA_TYPES)}
        and bool(stems or years)
        and stems <= set(STEMS)
        and years <= set(BRANCHES)
    )


def _relation(item: Any) -> bool:
    """Palaces the book itself says to weigh together with another one, and where it says so."""
    return (
        type(item) is dict
        and set(item) == {"palace", "with", "page", "quote"}
        and item["palace"] in PALACES
        and _texts(item["with"])
        and bool(item["with"])
        and set(item["with"]) <= set(PALACES) - {item["palace"]}
        and type(item["page"]) is int
        and type(item["quote"]) is str
        and bool(item["quote"].strip())
    )


def _texts(value: Any) -> bool:
    return type(value) is list and all(type(item) is str and item for item in value)


def _unit_problems(unit: Any, lines: list[dict[str, Any]], source: str) -> list[str]:
    if type(unit) is not dict or set(unit) != _UNIT:
        return ["shape"]
    where = unit["lines"]
    if type(where) is not list or len(where) != 2 or not all(type(i) is int for i in where):
        return ["lines"]
    start, end = where
    if not 0 <= start < end <= len(lines):
        return ["lines"]
    wrong = [key for key in ("path", "notes", "care", "scope") if not _texts(unit[key])]
    wrong += [key for key in ("borrow", "nested") if type(unit[key]) is not bool]
    wrong += [key for key in ("quote", "verse") if type(unit[key]) is not str]
    if unit["when"] is not None and check(unit["when"]):
        wrong.append("when")
    if wrong:
        return wrong
    if not unit["scope"] or not set(unit["scope"]) <= set(PALACES):
        wrong.append("scope")
    words = printed(lines, start, end)
    wrong += [
        key
        for key, text in (("quote", unit["quote"].strip()), ("verse", unit["verse"] or words))
        if not text or text not in words
    ]
    if unit["pages"] != [lines[start]["page"], lines[end - 1]["page"]]:
        wrong.append("pages")
    if wrong:
        return wrong
    if unit["kind"] != kind(unit["when"]):
        wrong.append("kind")
    if unit["layer"] != (layer(unit["when"]) if unit["when"] else "nen"):
        wrong.append("layer")
    if unit["polarity"] not in POLARITY or not set(unit["care"]) <= set(CARE):
        wrong.append("tone")
    found = problems_of(unit["quote"], unit["when"], unit["scope"], unit["borrow"])
    if not _texts(unit["problems"]) or not set(found) <= set(unit["problems"]) <= set(PROBLEMS):
        wrong.append("problems")
    if unit["id"] != unit_id(source, unit):
        wrong.append("id")
    return wrong


def _line(line: Any) -> bool:
    return (
        type(line) is dict
        and set(line) == {"page", "text", "use"}
        and type(line["page"]) is int
        and all(type(line[key]) is str and bool(line[key].strip()) for key in ("text", "use"))
    )


def verify(pack: Any) -> list[str]:
    """Reasons to refuse a pack. It is imported whole or not at all."""
    if type(pack) is not dict or pack.get("format") != FORMAT:
        return ["format"]
    if set(pack) != _PARTS or type(pack["checker"]) is not str:
        return ["shape"]
    if not re.fullmatch(r"[0-9a-f]{64}", str(pack["text_sha256"])):
        return ["text_sha256"]
    if problems := _source_problems(pack["source"]):
        return problems
    lines, units = pack["lines"], pack["units"]
    if type(lines) is not list or type(units) is not list or not lines or not units:
        return ["shape"]
    if problems := [f"lines.{i}" for i, line in enumerate(lines) if not _line(line)]:
        return problems
    blocks: dict[tuple[int, int], set[str]] = {}
    seen: set[str] = set()
    for i, unit in enumerate(units):
        wrong = _unit_problems(unit, lines, pack["source"]["id"])
        problems += [f"units.{i}.{item}" for item in wrong]
        if not wrong:
            start, end = unit["lines"]
            blocks.setdefault((start, end), set()).update((unit["verse"], unit["quote"]))
            if unit["id"] in seen:
                problems.append(f"units.{i}.duplicate")
            seen.add(unit["id"])
    problems += [
        f"source.relations.{i}"
        for i, item in enumerate(pack["source"].get("relations", ()))
        if not _says(lines, item)
    ]
    return problems or _lost(lines, blocks) + _bare_headings(lines, units)


def _says(lines: list[dict[str, Any]], relation: Mapping[str, Any]) -> bool:
    """Whether the sentence is printed where the relation says, up to the end of the next page."""
    near = [
        line["text"]
        for line in lines
        if 0 <= line["page"] - relation["page"] <= 1 and line["use"] in ("unit", HEADING)
    ]
    return " ".join(relation["quote"].split()) in " ".join(" ".join(near).split())


def _bare_headings(lines: list[dict[str, Any]], units: Iterable[Mapping[str, Any]]) -> list[str]:
    """Headings above no statement. Either something below was lost, or it is no heading."""
    used = "\n".join(sorted({part for unit in units for part in unit["path"]}))
    problems = []
    for i, line in enumerate(lines):
        if line["use"] != HEADING or line["text"] in used:
            continue
        # "4.1. ..." right above "4.1.1. ..." only opens the next level.
        number = re.match(r"(?:\d+\.)+", line["text"])
        below = lines[i + 1]["text"] if i + 1 < len(lines) else ""
        if not (number and below.startswith(number[0]) and below[len(number[0])].isdigit()):
            problems.append(f"lines.{i}.heading")
    return problems


def _lost(lines: list[dict[str, Any]], blocks: Mapping[tuple[int, int], set[str]]) -> list[str]:
    """Lines and words of the book that no statement holds."""
    covered = {i for start, end in blocks for i in range(start, end)}
    problems = [
        f"lines.{i}.use"
        for i, line in enumerate(lines)
        if line["use"] == "unit" and i not in covered
    ]
    for (start, end), texts in blocks.items():
        left = printed(lines, start, end)
        for text in sorted(texts - {""}, key=len, reverse=True):
            left = left.replace(text, " ", 1)
        if re.sub(r"[-•+\s]", "", left):
            problems.append(f"lines.{start}.words")
    return problems
