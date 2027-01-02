"""Checks an essay, or an answer written like one, against the points it was written from. No model
takes part.

An essay is one piece of prose about one palace, told from the points the chart satisfies. It names
the stars behind a judgment, so the check asks whether the chart really has them and with that light.
It names no book: what the library knows went into the points, and readers get them as the judgment
of this site. Whether the prose is true to its points takes a reader: see rereading.py.

Problems are placed at "claims.N", counted like the claims of an article, so that whatever counts
and lists them need not know which of the two it has.
"""

import re
from collections.abc import Iterable, Iterator, Mapping
from functools import lru_cache
from typing import Any, NamedTuple

from src.domain.knowledge.mentions import find, plain
from src.domain.knowledge.verify import (
    _MANY,
    _STRANGE,
    _WORDS,
    OUTSIDE,
    Problem,
    Verdict,
    _foreign,
    _form,
    _json,
    _keyed,
    _problem,
    _texts,
    _tidy,
)
from src.domain.knowledge.wording import Seat, unfit

VERSION = 2
_PARTS: dict[str, Any] = {
    "summary": _WORDS,
    "sections": {
        "type": "array",
        "items": _form(title=_WORDS, paragraphs=_MANY, point_ids=_MANY, note_ids=_MANY),
    },
    "follow_ups": _MANY,
}
SHAPE = _form(**_PARTS)
# First, so that a model decides before it writes.
ANSWER = _form(outside=_WORDS | {"enum": list(OUTSIDE)}, **_PARTS)
PARAGRAPHS, CITED = (1, 4), (1, 6)


class Size(NamedTuple):
    """How many parts and questions there are, and the characters of the summary."""

    sections: tuple[int, int]
    follow_ups: tuple[int, int]
    summary: tuple[int, int]


_ESSAY, _ANSWER = Size((2, 7), (2, 4), (120, 900)), Size((1, 3), (1, 3), (60, 800))
# Characters.
TITLE, PARAGRAPH, QUESTION = (6, 110), (80, 1100), (10, 200)
# More words in a row than this are somebody else's sentence.
_BORROWED = 9
_DOUBTS = 8


def check(text: str, pack: Mapping[str, Any]) -> Verdict:
    """pack["plan"]: points {id, lead, facts, ...} and seats {star: [palace, light]}. pack
    ["statements"]: notes the writer was given besides, each with id and quote. With a question in
    it the text is an answer: shorter, free to leave points out, and it may say that the question is
    not one to answer."""
    value, asked = _json(text), "question" in pack
    if asked:
        said = value.pop("outside", None) if isinstance(value, dict) else None
        if not isinstance(said, str) or said not in OUTSIDE:
            return Verdict(None, (_problem("shape", ""),))
        if reason := OUTSIDE[said]:
            return Verdict(None, outside=reason)
    size = _ANSWER if asked else _ESSAY
    article = _read(value, size)
    if article is None:
        return Verdict(None, (_problem("shape", ""),))
    plan = pack["plan"]
    points = {point["id"]: point for point in plan["points"]}
    notes = {item["id"]: plain(item["quote"]) for item in pack["statements"]}
    names = given(pack)
    seats = {star: Seat(*seat) for star, seat in plan["seats"].items()}
    problems = [*_lengths(article, size)]

    def words(at: str, text: str) -> Iterator[Problem]:
        if len(text) > PARAGRAPH[1]:
            return  # Refused for its length, and the patterns take their time over a long text.
        strange = _STRANGE.search(text) or next(filter(_foreign, re.finditer(r"\w", text)), None)
        if strange or "\n" in text or "\t" in text:
            yield _problem("markup", at, strange[0] if strange else "")
        for item in unfit(plain(text), names, seats):
            yield _problem(item.code, at, item.near if item.doubt else item.words, item.doubt)
        for note in notes.values():
            if copied := _shared(plain(text), note):
                yield _problem("copied", at, copied)

    problems += words("summary.text", article["summary"])
    used: set[str] = set()
    for at, section in enumerate(article["sections"]):
        here = f"claims.{at}"
        for kind, known in (("point_ids", points), ("note_ids", notes)):
            for ident in section[kind]:
                if ident not in known:
                    problems.append(_problem("unknown_point", f"{here}.{kind}", ident[:80]))
        used.update(section["point_ids"])
        problems += words(f"{here}.title", section["title"])
        for number, paragraph in enumerate(section["paragraphs"]):
            problems += words(f"{here}.paragraphs.{number}", paragraph)
        told = plain(" ".join([section["title"], *section["paragraphs"]]))
        if not any(mention.names & names for mention in find(told)):
            problems.append(_problem("ungrounded", here))
    for ident, point in points.items():
        if point["lead"] and ident not in used and not asked:
            problems.append(_problem("missing_point", "claims", f"{ident}: {point['title']}"))
    for at, line in enumerate(article["follow_ups"]):
        problems += words(f"follow_ups.{at}", line)
    doubts = [item for item in problems if item.doubt]
    found = problems if len(doubts) > _DOUBTS else [item for item in problems if not item.doubt]
    if found:
        return Verdict(None, tuple(dict.fromkeys(found)))
    return Verdict(article, doubts=tuple(doubts))


def given(pack: Mapping[str, Any]) -> frozenset[str]:
    """Every name the writer was given, as names of Mention. "Tử Vi" is also what all this is."""
    plan = pack["plan"]
    texts = [plan["about"], *plan["facts"].values()]
    texts += [point[part] for point in plan["points"] for part in ("judgment", "why", "when")]
    for other in plan["around"]:
        texts += [f"cung {other['name']}", *other["facts"], other["judgment"]]
    palaces = {f"cung {one['name']}" for one in (pack["palace"], *plan.get("palaces", ()))}
    return _named(tuple(texts)) | palaces | {"cung Mệnh", "Tử Vi"}


@lru_cache(maxsize=64)
def _named(texts: tuple[str, ...]) -> frozenset[str]:
    return frozenset(name for text in texts for item in find(plain(text)) for name in item.names)


def _read(value: Any, size: Size) -> dict[str, Any] | None:
    if not _keyed(value, "summary", "sections", "follow_ups"):
        return None
    sections = value["sections"]
    if (
        not isinstance(value["summary"], str)
        or not isinstance(sections, list)
        or not size.sections[0] <= len(sections) <= size.sections[1]
        or not all(_keyed(one, "title", "paragraphs", "point_ids", "note_ids") for one in sections)
        or not all(isinstance(one["title"], str) for one in sections)
        or not all(_texts(one["paragraphs"], *PARAGRAPHS) for one in sections)
        or not all(_texts(one["point_ids"], *CITED) for one in sections)
        or not all(_texts(one["note_ids"], 0, CITED[1]) for one in sections)
        or not _texts(value["follow_ups"], *size.follow_ups)
    ):
        return None
    return {
        "version": VERSION,
        "summary": _tidy(value["summary"]),
        "sections": [
            {
                "title": _tidy(one["title"]).rstrip("."),
                "paragraphs": [_tidy(text) for text in one["paragraphs"]],
                "point_ids": list(dict.fromkeys(one["point_ids"])),
                "note_ids": list(dict.fromkeys(one["note_ids"])),
            }
            for one in sections
        ],
        "follow_ups": [_tidy(line) for line in value["follow_ups"]],
    }


def _lengths(article: Mapping[str, Any], size: Size) -> Iterable[Problem]:
    parts = [("summary.text", article["summary"], size.summary)]
    for at, section in enumerate(article["sections"]):
        parts.append((f"claims.{at}.title", section["title"], TITLE))
        parts += [
            (f"claims.{at}.paragraphs.{number}", text, PARAGRAPH)
            for number, text in enumerate(section["paragraphs"])
        ]
    parts += [(f"follow_ups.{at}", line, QUESTION) for at, line in enumerate(article["follow_ups"])]
    for place, text, (least, most) in parts:
        asks = place.startswith("follow_ups")
        if not least <= len(text) <= most or (asks and not text.endswith("?")):
            yield _problem("length", place)


def _shared(text: str, note: str) -> str:
    """Words in a row that text has from note, or nothing when they are few enough."""
    theirs = re.findall(r"\w+", note.casefold())
    runs = {tuple(theirs[at : at + _BORROWED]) for at in range(len(theirs) - _BORROWED + 1)}
    ours = re.findall(r"\w+", text.casefold())
    for at in range(len(ours) - _BORROWED + 1):
        if tuple(ours[at : at + _BORROWED]) in runs:
            return " ".join(ours[at : at + _BORROWED])
    return ""
