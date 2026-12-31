"""Cuts chapters of a book into statements and reads the condition of each one.

Every printed line of the imported chapters ends up in a statement, in a heading, or is skipped
with a reason. That ledger travels with the pack, so nothing can get lost without being seen.

A profile (plain data, one per book) says which chapters to read, which palace each is about and
how it is laid out. A new book needs a profile, not new code.
"""

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from src.domain.knowledge.conditions import leaves
from src.domain.knowledge.facts import BRANCHES, MAJORS
from src.domain.knowledge.names import SHORT
from src.domain.knowledge.phrases import (
    Node,
    Reader,
    Topic,
    all_of,
    exclusive,
    for_both_sexes,
    names_chart,
    names_of,
    opens_with_chart,
    read_case,
    read_heading,
    read_places,
    read_sentence,
    speaks_of_chart,
    tokenize,
    unread,
)

PAGE = re.compile(r"<!-- trang-pdf: (\d+)")
# "5.2.1. Tử Vi", also set too tight or too loose: "5.2.1.Tử Vi", "5.2.1 . Tử Vi", "5.2.1 Tử Vi".
_HEADING = re.compile(r"((?:\d+\.)+\d+)(?: ?\. ?| )(?=[^\W\d_])")
_SEX = {"nam mệnh": "male", "nữ mệnh": "female"}
_PLAIN_HEADS = {"đại cương", "phú giải"}
# "Ảnh hưởng của Nhật, Nguyệt tại các vị trí trên bản đồ 12 cung": the sections below place the
# two stars on the chart, not in the palace of the chapter, and say themselves when each is bright.
_CHART_WIDE = re.compile(r"\btrên bản đồ\b")
# "Coi Thiên Đồng (Nguyệt đồng cung tại Tý; ...) – ...": a reference. The lines it names stand
# under the other star and hold for the same charts.
_ELSEWHERE = re.compile(rf"Coi (?:{'|'.join(MAJORS)}) \(")
HEADING = "đề mục"
OPENS = "đề mục chỉ mở các mục con"


@dataclass(frozen=True)
class Line:
    page: int
    text: str


@dataclass
class Block:
    kind: str  # title, heading, sub, dash, plus, point, text, verse
    text: str
    start: int
    end: int
    verse: str = ""


@dataclass
class Passage:
    """One statement of the book with the condition the book puts on it."""

    path: tuple[str, ...]
    quote: str
    meaning: str
    when: Node | None
    start: int
    end: int
    verse: str = ""
    # Corrections of misprints that were applied to read the condition, never to the quote.
    notes: list[str] = field(default_factory=list)
    # The statement speaks about more of the chart than its condition covers.
    nested: bool = False
    # Palaces the statement is about. Empty means those of the chapter.
    scope: tuple[str, ...] = ()
    # The statement adds nothing to the condition of the headings above it.
    bare: bool = False


def load(text: str, headers: Iterable[str] = ()) -> list[Line]:
    """Printed lines with their page. A page header stuck to a line becomes a line of its own."""
    lines: list[Line] = []
    page = 0
    for raw in unicodedata.normalize("NFC", text).splitlines():
        if found := PAGE.match(raw):
            page = int(found[1])
        elif raw.strip():
            lines.append(Line(page, raw.strip()))
    for header in headers:
        lines = _lift(lines, header)
    return lines


def _lift(lines: list[Line], header: str) -> list[Line]:
    out: list[Line] = []
    rest = list(lines)
    while rest:
        line = rest.pop(0)
        words = line.text.split()
        for at in range(1, len(words) - 2):
            tail = " ".join(words[at:])
            missing = header.removeprefix(tail).strip()
            after = rest[0].text if rest else ""
            if header.startswith(tail) and after.startswith(missing):
                out += [Line(line.page, " ".join(words[:at])), Line(line.page, header)]
                if missing:
                    more = after.removeprefix(missing).strip()
                    rest[:1] = [Line(rest[0].page, more)] if more else []
                break
        else:
            out.append(line)
    return out


def span(lines: list[Line], start: str, end: str) -> tuple[int, int]:
    """Lines of a chapter. Titles are whole lines, so a table of contents does not match."""
    first = next((i for i, line in enumerate(lines) if line.text == start), None)
    if first is None:
        raise ValueError(f"Missing title: {start}")
    last = next((i for i, line in enumerate(lines) if i > first and line.text == end), None)
    if last is None:
        raise ValueError(f"Missing title: {end}")
    return first, last


# --- Cutting


def cut(
    lines: list[Line], first: int, last: int, skip: Mapping[str, str] | None = None
) -> tuple[list[Block], dict[int, str]]:
    """Blocks of a chapter and the lines left out, with the reason."""
    blocks: list[Block] = []
    skipped: dict[int, str] = {}
    verse = False
    for i in range(first, last):
        text = lines[i].text
        if i > first and skip and text in skip:
            skipped[i] = skip[text]
            continue
        kind = "title" if i == first else _kind(text)
        if kind in ("heading", "sub"):
            verse = text.lstrip("☯ ").casefold() == "phú giải"
        if kind:
            blocks.append(Block(kind, text, i, i + 1))
        elif verse:
            blocks.append(Block("verse", text, i, i + 1))
        elif blocks[-1].kind in ("title", "heading") and _runs_on(blocks[-1].text, text):
            blocks[-1].text += " " + text
            blocks[-1].end = i + 1
        elif blocks[-1].kind in ("title", "heading", "sub"):
            blocks.append(Block("text", text, i, i + 1))
        else:
            blocks[-1].text += " " + text
            blocks[-1].end = i + 1
    return _split_plus(_pair_verses(blocks)), skipped


def _kind(text: str) -> str:
    if (number := _HEADING.match(text)) and text[number.end()].isupper():
        return "heading"
    if text.startswith("☯"):
        return "sub"
    return {"- ": "dash", "• ": "dash", "+ ": "plus", "* ": "point"}.get(text[:2], "")


# A line belongs to the nearest line above it that stands further out.
_DEPTH = {"dash": 1, "plus": 2, "point": 3}


_UNFINISHED = re.compile(r"(?:,|\b(?:và|có|hay|hoặc|gặp|tại))$")


def _runs_on(heading: str, line: str) -> bool:
    """A long heading takes a second line: "8.27. Cơ, Nguyệt gặp Xương, Khúc," + "Tả, Hữu"."""
    unfinished = _UNFINISHED.search(heading) or heading.count("(") > heading.count(")")
    return bool(unfinished) or line[0].islower()


def _number(heading: str) -> str:
    found = _HEADING.match(heading)
    return found[1] if found else ""


def _opens(heading: Block, below: Block) -> bool:
    """ "4.1. ..." right above "4.1.1. ..." only opens the next level."""
    outer = _number(heading.text)
    return bool(outer) and _number(below.text).startswith(outer + ".")


_ABOUT = re.compile(r"(?:Ảnh hưởng|Nhận định)\b")


def _everyday(heading: str) -> bool:
    """ "Tiên quyết", "Ảnh hưởng của những sao ...": a title in plain words puts no condition.

    In the name of a star, even a misspelled one, every word has a capital.
    """
    words = tokenize(heading)[:2]
    plain = [word.kind for word in words] == ["word", "word"] and words[1].text[0].islower()
    return bool(_ABOUT.match(heading)) or (plain and not names_chart(heading))


def _pair_verses(blocks: list[Block]) -> list[Block]:
    """Old verse lines come before the sentence that explains them."""
    out: list[Block] = []
    run: list[Block] = []
    for block in [*blocks, None]:
        if block and block.kind == "verse":
            run.append(block)
            continue
        out += _verses(run)
        run = []
        if block:
            out.append(block)
    return out


# Words of everyday Vietnamese. The verses are written in Sino-Vietnamese and have none of them.
_EVERYDAY = frozenset(
    "là có nên được những của và hay gặp rất cũng người mà thì nhiều không với cho một hơn lại "
    "phải đến ở nếu ví các ngoài trong".split()
)
_EXPLAINS = re.compile(r"(?:Nếu )?(?:Cung [Mm]ệnh|Đàn bà|Đàn ông|Người)\b")


def _verses(run: list[Block]) -> list[Block]:
    out: list[Block] = []
    verse: list[Block] = []
    told: list[Block] = []

    def close() -> None:
        kind = "verse" if told else "text"
        if verse or told:
            block = _merge(kind, told or verse, " ".join(b.text for b in verse) if told else "")
            out.append(replace(block, start=(verse or told)[0].start))
        verse.clear()
        told.clear()

    for at, block in enumerate(run):
        plain = not _EVERYDAY.isdisjoint(re.findall(r"[^\W\d_]+", block.text))
        capital = block.text[0].isupper()
        before = run[at - 1].text if at else "."
        after = run[at + 1].text if at + 1 < len(run) else ""
        ended = before.endswith((".", ")", ":"))
        # Some explanations lack a full stop. The next one tells that a verse stands between.
        ended = ended or (bool(_EXPLAINS.match(after)) and not block.text.endswith((".", ",")))
        if told and ended and capital and not plain:
            close()
        (told if told or (plain and capital) else verse).append(block)
    close()
    return out


def _merge(kind: str, run: list[Block], verse: str) -> Block:
    return Block(kind, " ".join(b.text for b in run), run[0].start, run[-1].end, verse)


def _split_plus(blocks: list[Block]) -> list[Block]:
    """A "+" that lost its own line: "... thịnh vượng. + Tuần, Triệt án ngữ: ..."."""
    out: list[Block] = []
    for block in blocks:
        parts = re.split(r"(?<=[.:]) (?=\+ )", block.text) if block.kind == "plus" else []
        if len(parts) < 2:
            out.append(block)
            continue
        out += [Block("plus", part, block.start, block.end) for part in parts]
    return out


_BRANCH_ENDS = re.compile(rf"\b(?:{'|'.join(BRANCHES)})\.$")
_BRANCH_OPENS = re.compile(rf"(?:{'|'.join(BRANCHES)})\b")


def sentences(text: str) -> list[str]:
    parts: list[str] = []
    for part in re.split(r"(?<=[.;]) ", text):
        # "Đơn thủ tại Tỵ. Ngọ. Mùi: ..." is one sentence with full stops for commas.
        listed = parts and _BRANCH_ENDS.search(parts[-1]) and _BRANCH_OPENS.match(part)
        if parts and (listed or not part[:1].isupper()):
            parts[-1] += " " + part
        else:
            parts.append(part)
    return parts


# --- Reading


@dataclass
class Said:
    """A statement while it is being put together from sentences."""

    quote: list[str]
    meaning: list[str]
    when: Node | None
    notes: list[str]
    scope: tuple[str, ...] = ()
    # The part of the condition that a later sentence does not lean on.
    needed: Node | None = None


class Book:
    def __init__(self, lines: list[Line], profile: Mapping[str, Any]) -> None:
        self.lines = lines
        # Plain words, not patterns: a profile is data.
        self.typos = [
            (re.compile(rf"(?<!\w){re.escape(find)}(?!\w)"), find, item["put"])
            for item in profile.get("typo", ())
            for find in item["find"]
        ]
        self.fixes: list[Mapping[str, Any]] = list(profile.get("fix", ()))
        self.used: set[int] = set()
        # Stars the book describes under one entry of its own star list.
        self.pairs = frozenset(frozenset(item) for item in profile.get("pairs", ()))
        # Page headers and the like: whole lines that are not part of the text.
        self.skip = {item["text"]: item["why"] for item in profile.get("skip", ())}

    def corrected(self, text: str, notes: list[str]) -> str:
        for pattern, find, put in self.typos:
            text, count = pattern.subn(put, text)
            if count:
                notes.append(f"{find} → {put}")
        return text

    def fix(self, path: tuple[str, ...], text: str) -> Mapping[str, Any] | None:
        """A correction of one statement, written by hand in the profile with its reason."""
        for i, item in enumerate(self.fixes):
            if text.startswith(item["starts"]) and any(item["under"] in head for head in path):
                self.used.add(i)
                return item
        return None

    # -- One chapter

    def read(self, section: Mapping[str, Any]) -> tuple[list[Passage], dict[int, str]]:
        """Statements of a chapter, and what became of the lines that are in none of them."""
        first, last = span(self.lines, section["from"], section["to"])
        blocks, rest = cut(self.lines, first, last, self.skip)
        passages: list[Passage] = []
        title = head = sub = wide = ""
        base: Node | None = None
        person: Node | None = None
        before: Node | None = None
        over: tuple[Above, ...] = ()
        stars: tuple[str, ...] = ()
        here = tuple(section["here"])
        for at, block in enumerate(blocks):
            if block.kind in ("title", "heading", "sub"):
                # A checker that goes line by line cannot see this for a heading of several lines.
                several = block.end - block.start > 1 and at + 1 < len(blocks)
                opens = several and _opens(block, blocks[at + 1])
                self.leave_out(block, rest, OPENS if opens else HEADING)
            if block.kind == "title":
                title = block.text
            elif block.kind == "heading":
                head, sub, over = block.text, "", ()
                person = base = None
                stars = ()
                if not section.get("plain_headings"):
                    name = _HEADING.sub("", block.text, 1)
                    if _CHART_WIDE.search(name):
                        wide = _number(head)
                    elif not (wide and _number(head).startswith(wide + ".")):
                        wide = ""
                    base, stars = (wide and read_places(name)) or self.heading(name, (title, head))
            elif block.kind == "sub":
                sub, over, person = block.text, (), None
                name = block.text.lstrip("☯ ")
                if name.casefold() in _SEX:
                    person = {"is": "sex", "sex": _SEX[name.casefold()]}
                elif name.casefold() not in _PLAIN_HEADS:
                    base, stars = self.heading(name, (title, head, sub))
                elif about := self.about(blocks, at):
                    base, stars = None, about
            else:
                depth = _DEPTH.get(block.kind, 0)
                over = tuple(item for item in over if item.depth < depth)
                topic = Topic(stars, here, either=frozenset(stars) in self.pairs)
                path = tuple(item for item in (title, head, sub) if item)
                style = "wide" if wide else section["style"]
                context = Context(path, base, person, over, topic, style, before)
                below = blocks[at + 1].kind if at + 1 < len(blocks) else ""
                children = _DEPTH.get(below, 0) > max(depth, 1)
                found, before = self.block(block, context, children)
                passages += found
                if not found:
                    self.leave_out(block, rest)
                if depth and children:
                    over = (*over, Above(depth, block.text, before))
        return passages, rest

    @staticmethod
    def leave_out(block: Block, rest: dict[int, str], why: str = HEADING) -> None:
        rest |= {i: why for i in range(block.start, block.end) if i not in rest}

    def heading(self, text: str, path: tuple[str, ...]) -> tuple[Node | None, tuple[str, ...]]:
        """The condition a heading puts on its lines, and the stars it is about."""
        text = self.corrected(text, []).rstrip(".")
        if item := self.fix(path, text):
            if "when" in item:
                return json.loads(item["when"]), tuple(item.get("stars", ()))
            text = item["read"]
        if _everyday(text):
            return None, ()
        return read_heading(text, self.pairs)

    @staticmethod
    def about(blocks: list[Block], at: int) -> tuple[str, ...]:
        """Verses after several star sub-headings are about all of those stars."""
        names: list[str] = []
        i = at - 1
        while i >= 0 and blocks[i].kind != "heading":
            if blocks[i].kind == "sub":
                name = blocks[i].text.lstrip("☯ ")
                if name.casefold() not in _SEX and name.casefold() not in _PLAIN_HEADS:
                    names += read_heading(name)[1]
            i -= 1
        return tuple(dict.fromkeys(names))

    # -- One block

    def block(
        self, block: Block, ctx: "Context", parent: bool
    ) -> tuple[list[Passage], Node | None]:
        """Statements of a block and the condition its sub-items inherit."""
        # The check of a pack knows the marks "-", "•" and "+", so a quote keeps its "*".
        quote = re.sub(r"^[-•+] ", "", block.text)
        body = self.corrected(quote, [])
        if _ELSEWHERE.match(body):
            elsewhere = Passage(ctx.path, quote, body, None, block.start, block.end, block.verse)
            return [elsewhere], None
        quotes, bodies = sentences(quote), sentences(body)
        if len(quotes) != len(bodies):
            quotes, bodies = [quote], [body]
        first = self.first(quotes[0], block, ctx)
        fixed = self.fix(ctx.path, first.quote[0])
        free = bool(fixed and fixed.get("free"))
        if not free and (placed := ctx.beside(first.when)) is not ctx:
            ctx = placed
            first.notes.append("không lá số nào thỏa cả gạch này lẫn gạch in phía trên nó")
        if parent and len(quotes) == 1 and not first.meaning[0]:
            return [], first.when
        said = [first]
        for printed in quotes[1:]:
            more = self.later(printed, first, ctx)
            if more:
                said.append(more)
            else:
                said[-1].quote.append(printed)
                said[-1].meaning.append(self.corrected(printed, said[-1].notes))
        printed_in = ctx
        if free:
            # The line is printed under a parent it does not seem to belong to.
            ctx = replace(ctx, over=())
        passages = []
        for item in said:
            when = ctx.whole(item.when)
            if when and fixed and free:
                places = [when, printed_in.whole(item.when)]
                when = {"agree": places, "why": "typo", "text": fixed["why"]}
            if when and any(x["is"] == "body" and x["in"] != ["menh"] for x in leaves(when)):
                # "Thân cư Thiên Di" and its sub-items speak about the palace that holds Thân.
                item.scope = ("than",)
            told = [text for text in item.meaning if not re.search(r"\w+ ở đây\b", text)]
            passages.append(
                Passage(
                    ctx.path,
                    " ".join(item.quote),
                    " ".join(item.meaning),
                    when,
                    block.start,
                    block.end,
                    block.verse,
                    list(dict.fromkeys(item.notes)),
                    any(names_chart(text) for text in told),
                    item.scope,
                    item.when is None,
                )
            )
        return passages, first.when

    def first(self, printed: str, block: Block, ctx: "Context") -> Said:
        """The first sentence of a block carries the condition the others lean on."""
        notes: list[str] = []
        body = self.corrected(printed, notes).removeprefix("* ")
        if fixed := self.fix(ctx.path, printed):
            notes.append(fixed["why"])
            if "when" in fixed:
                # A row of a table may only name the case of the lines under it, and say nothing.
                told = "" if fixed.get("case") else body
                return Said([printed], [told], json.loads(fixed["when"]), notes)
            if "read" in fixed:
                body = fixed["read"] + body[len(fixed["starts"]) :]
        if block.kind == "text" and ctx.base is None:
            return Said([printed], [body], None, notes)
        if ctx.style == "wide":
            case, _, meaning = body.partition(":")
            return Said([printed], [meaning.strip()], unread(case), notes)
        if ctx.style == "outline":
            node, meaning = _outline(body, ctx)
            return Said([printed], [meaning], node, notes)
        same = _SAME_AS_ABOVE.match(body) if ctx.before else None
        reading = read_sentence(body[same.end() :] if same else body, ctx.topic)
        node = _with_verse(reading.node, block.verse) if block.verse else reading.node
        if same and ctx.before:
            node = all_of([ctx.before, *_parts(node)])
        elif block.kind != "verse":
            node = ctx.seated(node)
        scope = ctx.scope(reading.named)
        return Said([printed], [reading.rest], node, notes, scope, reading.needed)

    def later(self, printed: str, first: Said, ctx: "Context") -> Said | None:
        """A later sentence becomes a statement when it adds a condition of its own."""
        notes: list[str] = []
        body = self.corrected(printed, notes)
        if fixed := self.fix(ctx.path, printed):
            notes.append(fixed["why"])
            if "when" in fixed:
                return Said([printed], [body], json.loads(fixed["when"]), notes)
            body = fixed.get("read", fixed["starts"]) + body[len(fixed["starts"]) :]
        goes_on = _GOES_ON.search(body)
        body = _SAME_CASE.sub("", _LINK.sub("", body))
        if not _conditional(body) or (ctx.style == "outline" and _of_all(body, ctx.topic)):
            return None
        reading = read_sentence(body, ctx.topic)
        parts = _parts(reading.node)
        needed = [] if goes_on else _parts(first.needed)
        known = [part for part in _parts(first.when) if part not in needed]
        if not any(not _known(part, known) for part in parts):
            return None
        said_leaves = _flat(parts)
        if not reading.rest and all(leaf["is"] in _PEOPLE for leaf in said_leaves):
            return None
        # Words nobody read may seat a star too. A sentence that starts over borrows nothing.
        over = any(leaf.get("at") == "here" or _is_unread(leaf) for leaf in said_leaves)
        over = over or _left(parts, known)
        if reading.named and over and not goes_on:
            return Said([printed], [reading.rest], reading.node, notes, ctx.scope(reading.named))
        before = {name: at for name, at in _seats(known) if name not in ctx.topic.stars}
        parts = [_moved(part, before) for part in parts]
        said = [_subject(part) for part in parts]
        kept = [part for part in known if _subject(part) not in said]
        return Said([printed], [reading.rest], all_of([*kept, *parts]), notes, first.scope)


@dataclass(frozen=True)
class Above:
    """A line with lines of its own below it."""

    depth: int
    text: str
    when: Node | None


@dataclass(frozen=True)
class Context:
    """What the headings and lines above a block already say."""

    heads: tuple[str, ...]
    base: Node | None
    person: Node | None
    over: tuple[Above, ...]
    topic: Topic
    # prose, outline, or wide: lines under stars placed on the chart, see _CHART_WIDE.
    style: str
    # Condition of the passage before, for "Cũng như trên".
    before: Node | None = None

    @property
    def path(self) -> tuple[str, ...]:
        return (*self.heads, *(item.text for item in self.over))

    def beside(self, own: Node | None) -> "Context":
        """Without the lines above that no chart can hold together with this one."""
        if self.style != "outline":
            return self
        base = [self.base] if self.base else []
        near = [*base, *([own] if own else [])]
        kept: tuple[Above, ...] = ()
        for item in reversed(self.over):
            if item.when and exclusive([*base, item.when], near, self.topic.judged_at):
                continue
            kept = (item, *kept)
            near += [item.when] if item.when else []
        return self if len(kept) == len(self.over) else replace(self, over=kept)

    def seated(self, node: Node | None) -> Node | None:
        """A sentence that never names the star of its section still speaks about that star."""
        if self.base is None or (node and names_of(node) & set(self.topic.stars)):
            return node
        return all_of([self.base, node]) if node else self.base

    def whole(self, own: Node | None) -> Node | None:
        parts = [self.person, *(item.when for item in self.over), own]
        if self.style != "prose":
            parts.insert(0, self.base)
        nodes = [node for node in parts if node]
        return all_of(nodes) if nodes else None

    def scope(self, named: tuple[str, ...]) -> tuple[str, ...]:
        """Where both palaces are read alike, a sentence that tells them apart is about one."""
        if not {"menh", "than"} <= set(self.topic.here) or named in ((), ("menh",)):
            return ()
        return named[:1]


def _outline(body: str, ctx: Context) -> tuple[Node | None, str]:
    """ "- <condition>: <meaning>". Without a colon the heading alone is the condition."""
    topic = replace(ctx.topic, outline=True)
    parts = body.split(":")
    size = 1
    while (
        size < len(parts) - 1
        and re.match(r"\s*(?:hay|hoặc)\b", parts[size])
        and read_sentence(parts[size], Topic()).node
    ):
        size += 1
    if len(parts) > 1:
        node = read_case(", ".join(part.strip() for part in parts[:size]), topic)
        meaning = ":".join(parts[size:]).strip()
        person = None if _of_all(meaning, topic) else _leading_person(meaning)
        return (all_of([node, person]) if person else node), meaning
    if not opens_with_chart(body) or _of_all(body, topic):
        return None, body
    reading = read_sentence(body, topic)
    return reading.node, reading.rest if reading.node else body


def _is_unread(leaf: Mapping[str, Any]) -> bool:
    return bool(leaf["is"] == "unread" and leaf["why"] == "unread")


def _of_all(text: str, topic: Topic) -> bool:
    """Words about men or women that ask nothing of the person whose chart it is.

    "Đàn bà con gái" are the women of the family, except where the person is the subject.
    """
    kin = "menh" not in topic.here and re.match(r"[Đđ]àn bà con gái\b", text)
    return bool(kin) or for_both_sexes(text)


def _leading_person(meaning: str) -> Node | None:
    """ "Phủ đồng cung: tuổi Giáp, Canh được hưởng ...": the age belongs to the condition."""
    reader = Reader(tokenize(meaning), Topic())
    if reader.kind() not in ("age", "sex"):
        return None
    return reader.attempt(reader.person) or unread(meaning.split(",")[0])


# --- Later sentences

_LINK = re.compile(
    r"^(?:(?:Vậy cho nên|Vậy|Nhưng riêng|Nhưng|Còn|Riêng|Đây|Đâu|Trái lại|cho nên|riêng|hai|"
    r"Người(?= sinh năm))\b,? ?)+"
)
# "cung Mệnh có cách này" points at the first sentence and adds nothing to it.
_SAME_CASE = re.compile(r"(?:\bmà )?(?:\b[Cc]ung [Mm]ệnh )?\b(?:[Cc]ó|[Gg]ặp) cách này\b,? ?")
# "Trong trường hợp này nếu cung Mệnh có thêm Kiếp": the case before goes on.
_GOES_ON = re.compile(
    r"trường hợp này|cách này|[Cc]ung (?:[Mm]ệnh|Thân) (?:lại có|(?:lại )?có thêm)\b"
)
_PEOPLE = frozenset(("stem", "year", "sex"))
# What a sentence that adds a condition may begin with, after "nếu", "trong trường hợp này".
_OPENS = frozenset("age sex polar palace at mark group many vague menh_cuc".split())
_HOLDS = frozenset(("with", "no", "has"))
_SEATED = frozenset("seat level solo with no light rel".split())


def _conditional(text: str) -> bool:
    tokens = tokenize(text)
    while tokens and tokens[0].kind == "and":
        tokens = tokens[1:]
    if not tokens:
        return False
    if tokens[0].kind in _OPENS:
        return True
    if tokens[0].kind in _HOLDS:
        # "Có tài tổ chức" tells what a person has. A capital letter may be a misspelled star.
        return len(tokens) > 1 and speaks_of_chart(tokens, 1)
    # A star name counts only when something is said about its place: "Phúc thọ song toàn" is not.
    at = 0
    while at < len(tokens) and tokens[at].kind in ("star", "pair", "and", "or"):
        at += 1
    if at < len(tokens) and tokens[at].text == "cũng":
        at += 1
    return at > 0 and at < len(tokens) and tokens[at].kind in _SEATED


def _parts(node: Node | None) -> list[Node]:
    return list(node.get("all", [node])) if node else []


def _flat(parts: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [leaf for part in parts for leaf in leaves(part)]


def _known(part: Node, known: list[Node]) -> bool:
    """Whether the first sentence already says this."""
    if part in known:
        return True
    return part.get("is") == "star" and any(
        item.get("is") in ("level", "light")
        and part["star"] in (item.get("star"), *item.get("stars", ()))
        and item["at"] == part["at"]
        for item in _flat(known)
    )


def _seats(parts: Iterable[Mapping[str, Any]]) -> list[tuple[str, str]]:
    """Stars with the relation a condition gives them."""
    return [
        (name, leaf["at"])
        for leaf in _flat(parts)
        if "at" in leaf
        for name in (leaf.get("star"), *leaf.get("stars", ()))
        if name
    ]


def _left(parts: list[Node], known: list[Node]) -> bool:
    """Whether a star that sat in the palace is now said to stand in another one."""
    here = {name for name, at in _seats(known) if at == "here"}
    away = {name for name, at in _seats(parts) if at in ("opposite", "trine", "aspect", "pair")}
    return not here.isdisjoint(away)


def _moved(part: Node, before: Mapping[str, str]) -> Node:
    """ "Nếu Tử, Phủ hãm địa" after "gặp Tử, Phủ hội hợp" still speaks of stars that meet."""
    for op in ("all", "any", "agree"):
        if op in part:
            return {**part, op: [_moved(item, before) for item in part[op]]}
    if part.get("at") == "here" and part.get("star") in before:
        return {**part, "at": before[part["star"]]}
    return part


def _subject(part: Node) -> frozenset[tuple[str, ...]]:
    """What a part speaks about. A later sentence replaces what it says again."""
    found: set[tuple[str, ...]] = set()
    for leaf in leaves(part):
        of = str(leaf.get("of", ""))
        if leaf["is"] in ("star", "level", "light"):
            found |= {("star", name, leaf["at"], of) for name, _ in _seats([leaf])}
        elif leaf["is"] in ("branch", "stem", "year", "sex", "body", "menh_cuc"):
            found.add((leaf["is"], of))
        else:
            found.add((json.dumps(leaf, ensure_ascii=False, sort_keys=True),))
    return frozenset(found)


_SAME_AS_ABOVE = re.compile(r"Cũng như trên,? ?")


def _with_verse(node: Node | None, verse: str) -> Node | None:
    """The verse and its explanation speak about one case, so each helps to read the other."""
    return _against_verse(_spelled_out(node, verse), verse) if node else node


def _spelled_out(node: Node, verse: str) -> Node:
    """ "gặp Lộc" under a verse that prints "Lộc Tồn" means Lộc Tồn."""
    if node.get("why") == "star_name":
        printed = [
            part for part in node["agree"] if names_of(part) and names_of(part) <= _in(verse)
        ]
        return printed[0] if len(printed) == 1 else node
    for op in ("all", "any", "agree"):
        if op in node:
            return {**node, op: [_spelled_out(part, verse) for part in node[op]]}
    if "not" in node:
        return {"not": _spelled_out(node["not"], verse)}
    name = node.get("star")
    if name and not any(name in SHORT[printed] for printed in _names(verse)):
        # The neighbours made "Tướng" Thiên Tướng, but the verse only knows Tướng Quân.
        shared = {other for names in SHORT.values() if name in names for other in names}
        if len(meant := shared & _in(verse)) == 1:
            return {**node, "star": meant.pop()}
    return node


def _names(verse: str) -> list[str]:
    return [token.text for token in tokenize(verse) if token.kind == "star"]


def _in(verse: str) -> set[str]:
    """Full names printed in a verse. A one-word name may stand for several stars."""
    return {SHORT[name][0] for name in _names(verse) if " " in name and len(SHORT[name]) == 1}


def _against_verse(node: Node, verse: str) -> Node:
    """A palace position that the verse prints differently stays open between the two."""
    said = {
        name
        for token in tokenize(verse)
        if token.kind == "branches" and len(token.value) == 1
        for name in token.value
    }
    parts = node.get("all", [node])
    for i, part in enumerate(parts):
        if part.get("is") == "branch" and said and set(part["in"]) != said:
            if len(said) == len(part["in"]) and len(said ^ set(part["in"])) == 2:
                other = {"is": "branch", "in": sorted(said)}
                text = "câu phú và câu giải in khác vị trí"
                both: Node = {"agree": [part, other], "why": "typo", "text": text}
                return all_of([*parts[:i], both, *parts[i + 1 :]])
    return node


__all__ = ["HEADING", "Block", "Book", "Line", "Passage", "cut", "load", "sentences", "span"]
