"""Builds a knowledge pack from the text of a book and its profile.

This runs on the owner's machine, never inside the API or the worker. The server only sees the
finished pack and checks it again with pack.verify().
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import replace
from hashlib import sha256
from typing import Any

from src.domain.knowledge import tone
from src.domain.knowledge.conditions import Truth, layer
from src.domain.knowledge.pack import CHECKER, FORMAT, judged, kind, problems_of, unit_id
from src.domain.knowledge.passages import Book, Line, Passage, load, span
from src.domain.knowledge.phrases import Node

REPEATED = "lặp lại câu đã có"
# Branches that differ by one stroke in print.
_LOOKALIKE = {"Tý": "Tỵ", "Tỵ": "Tý", "Thân": "Thìn", "Thìn": "Thân"}


def build(text: str, profile: Mapping[str, Any]) -> dict[str, Any]:
    """Reads the chapters of a profile. Raises ValueError when a line has no place."""
    lines = load(text, [item["text"] for item in profile.get("skip", ())])
    book = Book(lines, profile)
    source = {key: value for key, value in profile["source"].items() if key != "text"}
    printed: list[dict[str, Any]] = []
    units: dict[str, dict[str, Any]] = {}
    corrections = 0
    for section in profile["section"]:
        first, last = span(lines, section["from"], section["to"])
        shift = len(printed) - first
        passages, rest = book.read(section)
        passages = [_fitting(passage, section) for passage in passages]
        overlapping = _settle(passages, section) if section["style"] == "outline" else set()
        used = {i for passage in passages for i in range(passage.start, passage.end)}
        kept: set[int] = set()
        for at, passage in enumerate(passages):
            unit = _unit(passage, section, lines, shift, at in overlapping)
            unit["id"] = unit_id(source["id"], unit)
            if unit["id"] not in units:
                units[unit["id"]] = unit
                kept.update(range(passage.start, passage.end))
                corrections += len(passage.notes)
        for i in range(first, last):
            use = rest.get(i) or ("unit" if i in kept else REPEATED if i in used else None)
            if use is None:
                raise ValueError(f"Line without a place: {lines[i].text[:80]}")
            printed.append({"page": lines[i].page, "text": lines[i].text, "use": use})
    if unused := [item["starts"] for i, item in enumerate(book.fixes) if i not in book.used]:
        raise ValueError(f"Corrections that match nothing: {unused}")
    source["measured"] = {
        "corrections": corrections,
        "characters": sum(len(line["text"]) for line in printed),
    }
    return {
        "format": FORMAT,
        "checker": CHECKER,
        "source": source,
        "text_sha256": sha256(text.encode()).hexdigest(),
        "lines": printed,
        "units": list(units.values()),
    }


def _unit(
    passage: Passage, section: Mapping[str, Any], lines: list[Line], shift: int, overlaps: bool
) -> dict[str, Any]:
    scope = list(passage.scope or section["scope"])
    borrow = bool(section.get("borrow")) and passage.when is not None
    problems = problems_of(passage.quote, passage.when, scope, borrow)
    return {
        "scope": scope,
        "path": list(passage.path),
        "pages": [lines[passage.start].page, lines[passage.end - 1].page],
        "lines": [passage.start + shift, passage.end + shift],
        "quote": passage.quote,
        "verse": passage.verse,
        "when": passage.when,
        "borrow": borrow,
        "kind": kind(passage.when),
        "layer": layer(passage.when) if passage.when else "nen",
        "polarity": tone.polarity(passage.meaning),
        "care": tone.care(passage.quote),
        "nested": passage.nested,
        "notes": passage.notes,
        "problems": [*problems, *(["overlap"] if overlaps else [])],
    }


# --- What the placement of the major stars rules out


def _fitting(passage: Passage, section: Mapping[str, Any]) -> Passage:
    """A list no chart can hold as a whole, such as eight major stars, means any of them."""
    scope, borrow = passage.scope or section["scope"], bool(section.get("borrow"))

    def fits(when: Node) -> bool:
        return any(truth is not Truth.NOT_MATCH for _, truth in judged(when, scope, borrow))

    def reduced(when: Node) -> tuple[Node, str] | None:
        for path, spot in _spots(when):
            if spot.get("why") == "partial":
                left = [part for part in spot["agree"] if fits(_put(when, path, part))]
                if len(left) == 1:
                    return _put(when, path, left[0]), spot["text"]
        return None

    while passage.when and (found := reduced(passage.when)):
        note = f"không lá số nào có đủ {found[1]} như câu này, nên hiểu là một trong các sao đó"
        passage = replace(passage, when=found[0], notes=[*passage.notes, note])
    return passage


# --- Misprints that only show up against the neighbours


def _settle(passages: list[Passage], section: Mapping[str, Any]) -> set[int]:
    """Uses the separate cases under one heading to correct each other.

    Returns the passages that still claim the same case.
    """
    groups: dict[tuple[str, ...], list[int]] = {}
    for i, passage in enumerate(passages):
        if passage.when and layer(passage.when) == "khung" and not passage.nested:
            groups.setdefault(passage.path, []).append(i)
    borrow = bool(section.get("borrow"))

    def matched(when: Node) -> set[tuple[str, int]]:
        return {at for at, truth in judged(when, section["scope"], borrow) if truth is Truth.MATCH}

    overlapping: set[int] = set()
    for group in groups.values():
        whens = {i: passages[i].when or {} for i in group}
        sure = {i: matched(when) for i, when in whens.items() if not _typos(when)}
        for i in group:
            for path, spot in _typos(whens[i]):
                options = [
                    option
                    for option in spot["agree"]
                    if (cases := matched(_put(whens[i], path, option)))
                    and not any(cases & taken for taken in sure.values())
                ]
                if len(options) == 1:
                    whens[i] = _put(whens[i], path, options[0])
                    _correct(
                        passages,
                        i,
                        whens[i],
                        "vị trí in lỗi, các gạch bên cạnh chỉ còn cho "
                        + ", ".join(options[0]["in"]),
                    )
        order = sorted(sure)
        for at, i in enumerate(order):
            for j in order[at + 1 :]:
                if sure[i] & sure[j] and passages[i].quote != passages[j].quote:
                    if not _doubt_branch(passages, i, j, group):
                        overlapping |= {i, j}
    return overlapping


def _correct(passages: list[Passage], i: int, when: Node, note: str) -> None:
    passages[i] = replace(passages[i], when=when, notes=[*passages[i].notes, note])


def _spots(when: Node, path: tuple[Any, ...] = ()) -> Iterable[tuple[tuple[Any, ...], Node]]:
    """Every part of a condition, with the way to reach it."""
    yield path, when
    for op in ("all", "any", "agree"):
        for i, part in enumerate(when.get(op, ())):
            yield from _spots(part, (*path, op, i))
    if "not" in when:
        yield from _spots(when["not"], (*path, "not"))


def _put(when: Node, path: tuple[Any, ...], part: Node) -> Node:
    if not path:
        return part
    copy: Node = json.loads(json.dumps(when))
    spot: Any = copy
    for step in path[:-1]:
        spot = spot[step]
    spot[path[-1]] = part
    return copy


def _typos(when: Node) -> list[tuple[tuple[Any, ...], Node]]:
    return [
        (path, part)
        for path, part in _spots(when)
        if part.get("why") == "typo" and all(o.get("is") == "branch" for o in part["agree"])
    ]


def _doubt_branch(passages: list[Passage], i: int, j: int, group: list[int]) -> bool:
    """Two lines claim the same position. If its look-alike is free, one of them is misprinted."""
    spots: dict[int, tuple[tuple[Any, ...], Node]] = {}
    claimed: set[str] = set()
    for k in group:
        for path, part in _spots(passages[k].when or {}):
            if part.get("is") == "branch":
                claimed |= set(part["in"])
                if k in (i, j):
                    spots[k] = (path, part)
    if len(spots) < 2:
        return False
    shared = set(spots[i][1]["in"]) & set(spots[j][1]["in"])
    if len(shared) != 1:
        return False
    name = shared.pop()
    other = _LOOKALIKE.get(name)
    if other is None or other in claimed:
        return False
    for k, (path, part) in spots.items():
        swapped = {**part, "in": [other if item == name else item for item in part["in"]]}
        both = {"agree": [part, swapped], "why": "typo", "text": f"{name} hay {other}"}
        when = _put(passages[k].when or {}, path, both)
        _correct(passages, k, when, f"hai gạch cùng nhận {name}, chưa rõ gạch nào là {other}")
    return True
