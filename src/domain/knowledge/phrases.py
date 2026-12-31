"""Reads the condition part of a book sentence into a condition tree.

A clause is accepted only when every word of it is understood. Whatever is left before the
meaning starts becomes an "unread" leaf, so a half-understood sentence can never match a chart.
Where the book has more than one reading the tree keeps all of them under "agree".
docs/tuvi/knowledge-register.md, group R, lists the readings chosen here.
"""

import json
import re
import unicodedata
from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from src.domain.knowledge.conditions import Truth, leaves
from src.domain.knowledge.facts import BRANCHES, MAJORS, STEMS
from src.domain.knowledge.names import SAT_TINH, SHORT, STARS, resolve
from src.domain.knowledge.pack import judged

Node = dict[str, Any]
BRIGHT = ["Miếu", "Vượng", "Đắc"]


@dataclass(frozen=True)
class Token:
    kind: str
    value: Any
    text: str


@dataclass(frozen=True)
class Topic:
    """What the headings above a line already say."""

    # Meanings of the stars a section is about, in SHORT's notation.
    stars: tuple[str, ...] = ()
    # Palace names that mean the palace under judgement.
    here: tuple[str, ...] = ("menh", "than")
    # Keyword lines such as "Đơn thủ tại Ngọ, Phủ đồng cung", where a comma lists cases.
    outline: bool = False
    # The section is about each of its stars, not about the set they make.
    either: bool = False

    @property
    def judged_at(self) -> str:
        return "menh" if "menh" in self.here else self.here[0]


@dataclass(frozen=True)
class Reading:
    node: Node | None
    # Text after the condition.
    rest: str
    # Palaces of Topic.here that the condition names, the one under judgement first.
    named: tuple[str, ...] = ()
    # The part of the condition that only this meaning waits for.
    needed: Node | None = None


# --- Words

# Names that stand for two stars.
_PAIRS = {
    "Hao": ("Đại Hao", "Tiểu Hao"),
    "Song Hao": ("Đại Hao", "Tiểu Hao"),
    "Song Lộc": ("Hóa Lộc", "Lộc Tồn"),
    "Thiên , Địa Không": ("Thiên Không", "Địa Không"),
}
# Major stars of the southern and the northern dipper, by the headings of section 3, pages 33 to 38.
# Tử Vi is of both.
_DIPPERS = {
    "nam": ("Thiên Phủ", "Thiên Tướng", "Thiên Lương", "Thất Sát", "Thiên Đồng", "Thái Dương",
            "Thiên Cơ"),
    "bắc": ("Thái Âm", "Tham Lang", "Cự Môn", "Liêm Trinh", "Vũ Khúc", "Phá Quân"),
}  # fmt: skip
_BRIGHT = ("sáng sủa tốt đẹp", "sáng sủa", "rực rỡ tốt đẹp")
_DARK = ("mờ ám xấu xa", "mờ ám")
_WORDS: dict[str, tuple[str, Any]] = {
    **{
        word: ("at", None)
        for word in ("tại", "an tại", "an", "ở", "cư", "tại cung", "an tại cung", "ở cung")
    },
    **{word: ("solo", None) for word in ("đơn thủ", "độc thủ")},
    **{word: ("seat", None) for word in ("tọa thủ", "thủ")},
    **{word: ("seat", "menh") for word in ("thủ mệnh", "tọa thủ mệnh")},
    "đồng cung": ("rel", "here"),
    "xung chiếu": ("rel", "opposite"),
    "hợp chiếu": ("rel", "trine"),
    "nhị hợp": ("rel", "pair"),
    "xâm phạm": ("rel", "near"),
    **{word: ("rel", "meet") for word in ("hội hợp", "giao hội", "trùng phùng", "hội")},
    **{word: ("rel", "aspect") for word in ("hội chiếu", "phối chiếu", "chiếu")},
    **{
        word: ("with", "near")
        for word in ("gặp", "có gặp", "gặp thêm", "lại gặp", "lại gặp thêm", "gặp lại", "bị")
    },
    "hội hợp với": ("with", "meet"),
    **{
        word: ("no", "near")
        for word in (
            *("không gặp", "không bị", "không có", "không gặp thêm"),
            *("xa lánh", "xa lánh được"),
        )
    },
    **{word: ("or", None) for word in ("hay", "hoặc", "hay là")},
    **{
        word: ("and", None)
        for word in (
            *(",", "và", "mà", "lại", "mà lại", "nếu", "nhưng", "nhưng nếu", "may mắn lại"),
            *("cùng với", "cùng", "bất cứ tại vị trí nào", "cũng trong trường hợp này"),
            *("trong trường hợp này", "trường hợp này", "nếu ngược lại", "trong cách này"),
            *("có cách này", "gặp cách này", "trong số", "mà trong số", "cứu giải"),
            "vì có sự ứng hợp",
        )
    },
    **{word: ("light", "bright") for word in _BRIGHT},
    **{word: ("light", "dark") for word in _DARK},
    **{f"sao {word}": ("vague", None) for word in (*_BRIGHT, *_DARK)},
    "xấu xa ác độc": ("harsh", None),
    **{word: ("level", "Miếu") for word in ("miếu địa", "miếu")},
    **{word: ("level", "Vượng") for word in ("vượng địa", "vượng")},
    **{word: ("level", "Đắc") for word in ("đắc địa", "đắc")},
    **{word: ("level", "Hãm") for word in ("hãm địa", "hãm")},
    **{word: ("level", "Bình") for word in ("bình hòa", "bình hòa địa")},
    **{word: ("though", None) for word in ("dù", "dù ở")},
    "án ngữ": ("void", None),
    **{word: ("empty", None) for word in ("vô chính diệu", "không có chính diệu tọa thủ")},
    "cung mệnh và cung thân đồng nhất": ("same", None),
    "người có mệnh": ("palace", "menh"),
    **{word: ("group", SAT_TINH) for word in ("sát tinh", "lục sát")},
    "tứ hóa": ("group", ("Hóa Lộc", "Hóa Quyền", "Hóa Khoa", "Hóa Kỵ")),
    "lục bại": (
        "group",
        ("Đại Hao", "Tiểu Hao", "Tang Môn", "Bạch Hổ", "Thiên Khốc", "Thiên Hư"),
    ),
    "tứ sát": ("group", SAT_TINH[:4]),
    **{
        f"{word}{side} đẩu tinh": ("group", names)
        for side, names in _DIPPERS.items()
        for word in ("", "chính diệu ")
    },
    "hai chính diệu": ("two", None),
    "một là": ("each", None),
    "nhiều": ("many", None),
    **{word: ("vague", None) for word in ("nhiều sao", "nhiều văn tinh", "nhiều trung tinh")},
    **{word: ("such", None) for word in ("nhất là", "hợp nhất là")},
    "từ": ("from", None),
    "đến": ("to", None),
    "đàn ông": ("sex", "male"),
    **{word: ("sex", "female") for word in ("đàn bà", "đàn bà con gái")},
    # Yang or yin of the birth year together with the sex.
    **{
        f"{kind} {word}": ("polar", (sex, list(STEMS[start::2])))
        for start, kind in enumerate(("dương", "âm"))
        for word, sex in (("nam", "male"), ("nữ", "female"))
    },
    **{
        word: ("age", None)
        for word in (
            *("tuổi", "sinh năm", "khắc tuổi", "đối với tuổi"),
            *("ứng hợp với tuổi", "ứng hợp với"),
        )
    },
    # A lifetime, not a birth year.
    "tuổi thọ": ("word", "tuổi thọ"),
    **{word: ("has", None) for word in ("có", "có thêm")},
    # The book tells the hours by their branch and never says which of them are day or night.
    **{
        f"{who}sinh ban {part}": ("daytime", None)
        for who in ("", "người ")
        for part in ("ngày", "đêm")
    },
    "giáp": ("flank", None),
    # Yang or yin of a palace goes by its branch: section 3.2, page 6.
    **{f"là {kind} cung": ("ground", BRANCHES[at::2]) for at, kind in enumerate(("dương", "âm"))},
    "tứ mộ": ("branches", ("Thìn", "Tuất", "Sửu", "Mùi")),
    "tứ sinh": ("branches", ("Dần", "Thân", "Tỵ", "Hợi")),
    "thân cư": ("body", None),
    **{
        word: ("menh_cuc", names)
        for names, words in (
            (("Mệnh sinh Cục",), ("mệnh sinh cục", "bản mệnh sinh cục")),
            (("Cục sinh Mệnh",), ("cục sinh mệnh", "cục sinh bản mệnh")),
            (("Mệnh khắc Cục",), ("mệnh khắc cục", "bản mệnh khắc cục")),
            (("Cục khắc Mệnh",), ("cục khắc mệnh", "cục khắc bản mệnh")),
            (("Mệnh Cục bình hòa",), ("mệnh cục bình hòa",)),
            (("Mệnh sinh Cục", "Cục sinh Mệnh"), ("mệnh cục tương sinh",)),
            (("Mệnh khắc Cục", "Cục khắc Mệnh"), ("mệnh cục tương khắc",)),
        )
        for word in words
    },
}
_PALACES = {
    "mệnh": "menh", "cung thân": "than", "phụ mẫu": "phu_mau", "điền trạch": "dien_trach",
    "quan lộc": "quan_loc", "nô bộc": "no_boc", "thiên di": "thien_di", "tật ách": "tat_ach",
    "tài bạch": "tai_bach", "tử tức": "tu_tuc", "phu thê": "phu_the", "thê thiếp": "phu_the",
    "phu quân": "phu_the", "huynh đệ": "huynh_de",
}  # fmt: skip
_WORDS |= {word: ("palace", ident) for word, ident in _PALACES.items()}
_WORDS |= {
    f"cung {word}": ("palace", ident) for word, ident in _PALACES.items() if word != "cung thân"
}
_WORDS |= {"cung phúc đức": ("palace", "phuc_duc")}
_WORDS |= {
    word: ("palace", "menh_than") for word in ("cung mệnh hay cung thân", "cung mệnh , thân")
}
_WORDS |= {
    "cung nhị hợp": ("side", "pair"),
    "cung xung chiếu": ("side", "opposite"),
    "cung hợp chiếu": ("side", "trine"),
}
_PALACE_IDS = frozenset(_PALACES.values()) - {"than"} | {"phuc_duc"}
_NAMES: dict[str, tuple[str, Any]] = {
    **{name: ("branches", (name,)) for name in BRANCHES},
    **{name: ("stem", name) for name in STEMS},
    # "Quý" is a star in a list of stars and a stem after "tuổi".
    **{name: ("star", name) for name in SHORT},
    **{name: ("pair", name) for name in _PAIRS},
    # One missing stroke. Two branches fit and the caller narrows them down by geometry.
    **{name: ("typo", ("Tý", "Tỵ")) for name in ("Ty", "Tỷ")},
    "Thần": ("typo", ("Thân", "Thìn")),
    # Everyday words that open a sentence with the capital of a star or a branch.
    **{
        phrase: ("word", phrase.split()[0].casefold())
        for phrase in (
            *("Bệnh ngoài", "Bệnh tật", "Bệnh ở", "Cơ nghiệp", "Cơ Nghiệp", "Giải trừ"),
            *("Không được", "Không lợi", "Không những", "Phúc thọ", "Quý nhân", "Sinh ba"),
            *("Sinh con", "Sinh hai", "Sinh nhiều", "Thần thánh", "Tuyệt tự"),
        )
    },
    "Tuần": ("mark", "Tuần"),
    "Triệt": ("mark", "Triệt"),
}
_LONGEST = max(len(phrase.split()) for phrase in (*_WORDS, *_NAMES))
# Kinds that speak about the chart. Left over before the meaning, they block a match.
_SIGNALS = frozenset(
    "star pair branches typo stem mark solo seat rel with no void empty group many vague level "
    "light flank age body palace sex polar side same menh_cuc two each daytime ground".split()
)
# What a person is, apart from the chart.
_PERSON = frozenset(("sex", "age", "polar"))
# Unread words of these kinds may open a second way to the same meaning.
_WAYS = _PERSON | {"or", "palace"}
# Words that open the meaning of a sentence.
_MEANING = frozenset(
    "nên là tất thật thì chắc cũng được suốt thân tính thường rất ví tuy phải dĩ kém vẫn càng đôi "
    "sớm trọn người về cần không chẳng hay lúc mới dễ mắc vậy như ưa ham đỡ thành tai nét "
    "biến gọi kỵ".split()
) | {"tuổi thọ"}
# Openings weak enough to carry the condition on: "là sao sáng sủa hội hợp", "cũng đồng cung".
_SOFT = frozenset(("là", "cũng", "được", "tuy"))


def clean(text: str) -> str:
    """One spelling for forms that differ only in where the tone mark sits."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"([qQ])úy", r"\1uý", text)
    text = re.sub(r"([qQ])ủa", r"\1uả", text)
    # Glosses that add nothing: "Mão, Tỵ (Âm cung)", "Tý (Khảm)", "đơn thủ (không gặp ...)".
    text = re.sub(r"\((?:\w+ cung|không gặp Chính diệu khác đồng cung|tuy [^()]*)\)", " ", text)
    text = re.sub(rf"\b({'|'.join(BRANCHES)})\s*\(\w+\)", r"\1", text)
    text = re.sub(rf"\b({'|'.join(BRANCHES)})\. (?=(?:{'|'.join(BRANCHES)})\b)", r"\1, ", text)
    # "Kiếp (Sát)" prints the rest of the name of another star than "Kiếp".
    text = re.sub(
        r"\b(\w+) \((\w+)\)",
        lambda found: name if (name := f"{found[1]} {found[2]}") in STARS else found[0],
        text,
    )
    text = re.sub(r"\(cùng (sáng sủa|mờ ám)\)", r"\1", text)
    text = re.sub(r"\((?:\w+ ){1,3}là [^()]*\)", " ", text)
    # A line that announces the cases below it.
    text = re.sub(r",? ?(?:vậy )?phải phân định (?:như sau|hai trường hợp)\b", "", text)
    # "Xương hay (Khúc)" is "Xương (hay Khúc)", and "(hay có Phá tọa thủ)" is a plain choice.
    text = re.sub(r"\bhay \((\w+)\)", r"(hay \1)", text)
    text = re.sub(r"\(hay có ([^()]*)\)", r"hay có \1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"(sáng sủa|mờ ám|rực rỡ), (tốt đẹp|xấu xa)", r"\1 \2", text)


def tokenize(text: str) -> list[Token]:
    words = re.findall(r"[^\W\d_]+|\d+|[^\w\s]", clean(text))
    tokens, i = [], 0
    while i < len(words):
        for size in range(min(_LONGEST, len(words) - i), 0, -1):
            phrase = " ".join(words[i : i + size])
            found = _NAMES.get(phrase) or _WORDS.get(phrase.casefold())
            if found:
                break
        else:
            size, phrase, found = 1, words[i], ("word", words[i].casefold())
        tokens.append(Token(*found, phrase))
        i += size
    return tokens


def spell(tokens: Collection[Token]) -> str:
    return re.sub(r"\s+([,.:;)])", r"\1", " ".join(token.text for token in tokens)).replace(
        "( ", "("
    )


# --- Small builders


def all_of(nodes: list[Node]) -> Node:
    flat = [part for node in nodes for part in (node["all"] if "all" in node else [node])]
    return flat[0] if len(flat) == 1 else {"all": flat}


def any_of(nodes: list[Node]) -> Node:
    return nodes[0] if len(nodes) == 1 else {"any": nodes}


def readings(nodes: list[Node], why: str, text: str) -> Node:
    return nodes[0] if len(nodes) == 1 else {"agree": nodes, "why": why, "text": text}


def unread(text: str, why: str = "unread") -> Node:
    return {"is": "unread", "text": text[:500], "why": why}


def with_unread(node: Node | None, left: Collection[Token]) -> Node:
    """A condition and the words behind it that nobody could read.

    Such words may add a limit, so there is no match. When they may also open another way to the
    same meaning, a failed condition proves nothing either and the whole stays open.
    """
    text = spell(left).strip(", ")
    if node is None:
        return unread(text)
    if any(token.kind in _WAYS for token in left):
        return {"agree": [node, unread(text)], "why": "unread", "text": text[:500]}
    return all_of([node, unread(text)])


# Pairs the placement rules never put in one palace.
_APART = (("Kình Dương", "Đà La"), ("Đại Hao", "Tiểu Hao"))


@cache
def _possible(condition: str, here: str) -> bool:
    """Whether some placement of the major stars leaves room for a condition, given as JSON."""
    found = judged(json.loads(condition), (here,), False)
    return any(truth is not Truth.NOT_MATCH for _, truth in found)


def _fits(nodes: list[Node], here: str) -> bool:
    return _possible(json.dumps({"all": nodes}, sort_keys=True), here)


def exclusive(first: list[Node], second: list[Node], here: str) -> bool:
    """Whether each part fits some chart and no chart fits both, so they are separate cases."""
    return _fits(first, here) and _fits(second, here) and not _fits([*first, *second], here)


def names_of(node: Node) -> set[str]:
    """Stars and transformations a condition speaks about."""
    names: set[str] = set()
    for leaf in leaves(node):
        names |= {leaf.get("star", ""), *leaf.get("stars", ())} - {""}
        if "hoa" in leaf:
            names.add(f"Hóa {leaf['hoa']}")
    return names


def _apart(names: Collection[str]) -> bool:
    return any(set(names) == set(pair) for pair in _APART)


def _leaf(meaning: str, at: str, of: str | None) -> Node:
    if meaning.startswith("Hóa "):
        node: Node = {"is": "hoa", "hoa": meaning.removeprefix("Hóa "), "at": at}
    elif meaning.startswith("@"):
        node = {"is": "stage", "stage": meaning[1:], "at": at}
    else:
        node = {"is": "star", "star": meaning, "at": at}
    return node | ({"of": of} if of else {})


@dataclass
class Item:
    """One place in a list of names. alternatives holds "Xương (hay Khúc)"."""

    alternatives: list[tuple[str, ...]]
    text: str


@dataclass
class Names:
    items: list[Item]
    either: bool

    @property
    def meanings(self) -> list[str]:
        return [name for item in self.items for names in item.alternatives for name in names]


Build = Callable[[str, str], Node]


def _pair(both: list[Node], text: str, at: str, apart: bool) -> Node:
    """ "Song Lộc" is both stars. "Song Hao" always face each other, so one of them may do."""
    if text == "Hao" or (apart and at == "here"):
        return {"any": both}
    if apart:
        return {"agree": [{"any": both}, {"all": both}], "why": "partial", "text": text}
    return {"all": both}


@dataclass
class Reader:
    tokens: list[Token]
    topic: Topic
    i: int = 0
    of: str | None = None
    # Relation of the clause before, taken over by "cùng với X".
    last: list[str] = field(default_factory=lambda: ["near"])
    # Palaces under judgement in the order the sentence names them.
    named: list[str] = field(default_factory=list)
    # Stars seated so far. They are the ones that meet others, so no group counts them.
    seated: frozenset[str] = frozenset()

    # -- Token access

    def kind(self, ahead: int = 0) -> str:
        i = self.i + ahead
        return self.tokens[i].kind if i < len(self.tokens) else "end"

    def take(self, *kinds: str) -> Token | None:
        if self.kind() in kinds:
            self.i += 1
            return self.tokens[self.i - 1]
        return None

    def take_text(self, text: str) -> Token | None:
        if self.i < len(self.tokens) and self.tokens[self.i].text == text:
            self.i += 1
            return self.tokens[self.i - 1]
        return None

    def skip(self, *kinds: str) -> None:
        while self.take(*kinds):
            pass

    def also(self) -> None:
        """Tử, Phủ [cũng] đắc địa"""
        if self.kind(1) in ("level", "light", "rel"):
            self.take_text("cũng")

    def attempt(self, read: Callable[[], Node | None]) -> Node | None:
        before = self.i, self.of, self.last, list(self.named), self.seated
        node = read()
        if node is None:
            self.i, self.of, self.last, self.named, self.seated = before
        return node

    # -- Lists

    def names(self) -> Names | None:
        """Tử, Phủ | Tử hay Phủ | Tham, Xương (hay Khúc) | Đồng Lương"""
        shorts: list[list[str]] = []
        groups: dict[str, tuple[str, ...]] = {}
        either = False
        while True:
            start = self.i
            joined = self.take("and", "or") if shorts else None
            if joined and joined.kind == "and" and joined.text not in (",", "và"):
                self.i = start
                break
            if joined and joined.text == ",":
                extra = self.take("or")
                joined = extra or joined
            token = self.take("star", "pair", *(["group"] if shorts else []))
            if token is None:
                self.i = start
                break
            either = either or bool(joined and joined.kind == "or")
            shorts.append([token.text])
            if token.kind == "group":
                groups[token.text] = token.value
            self.gloss(shorts[-1])
        if not shorts:
            return None
        flat = [short for group in shorts for short in group]
        items = []
        for group in shorts:
            if group[0] in groups:
                items.append(Item([(name,) for name in groups[group[0]]], group[0]))
                continue
            meanings = [
                _PAIRS.get(short) or resolve(short, flat, self.topic.stars) for short in group
            ]
            items.append(Item(meanings, " hay ".join(group)))
        return Names(items, either)

    def gloss(self, group: list[str]) -> None:
        """Reads "(hay Khúc)" as a second name and skips a bare "(Hình)"."""
        start = self.i
        if self.kind() != "word" or self.tokens[self.i].text != "(":
            return
        self.i += 1
        alternative = self.take("or")
        token = self.take("star")
        closed = self.kind() == "word" and self.tokens[self.i].text == ")"
        if token is None or not closed:
            self.i = start
            return
        self.i += 1
        if alternative:
            group.append(token.text)

    def branches(self) -> list[list[str]] | None:
        """Possible readings of a branch list. More than one when a branch is misspelled."""
        options: list[tuple[str, ...]] = []
        start = self.i
        if self.kind() == "from":
            self.i += 1
            first, _, last = self.take("branches"), self.take("to"), self.take("branches")
            if first and last:
                a, b = BRANCHES.index(first.value[0]), BRANCHES.index(last.value[0])
                return [[BRANCHES[(a + step) % 12] for step in range((b - a) % 12 + 1)]]
            self.i = start
            return None
        while True:
            back = self.i
            if options:
                self.take("and", "or")
            token = self.take("branches", "typo")
            if token is None:
                self.i = back
                break
            if token.kind == "typo":
                options.append(token.value)
            else:
                options += [(name,) for name in token.value]
        if not options:
            return None
        found: list[list[str]] = [[]]
        for names in options:
            found = [[*done, name] for done in found for name in names if name not in done]
        return found

    def seated_at(self) -> Node | None:
        """[tại] Tý, Ngọ"""
        start = self.i
        self.skip("at")
        found = self.branches()
        if not found:
            self.i = start
            return None
        nodes: list[Node] = [{"is": "branch", "in": names} for names in found]
        if self.of:
            nodes = [node | {"of": self.of} for node in nodes]
        return readings(nodes, "typo", "vị trí in thiếu dấu")

    def levels(self) -> list[str] | None:
        """miếu, vượng hay đắc địa | dù đắc địa hay hãm địa"""
        start = self.i
        found: list[str] = []
        if self.kind(1) in ("level", "though"):
            self.take("and")
        though = self.take("though")
        while True:
            back = self.i
            if found:
                self.skip("and")
                self.take("or")
            token = self.take("level")
            if token is None:
                self.i = back
                break
            found.append(token.value)
        if not found:
            self.i = start
            return None
        return ["*"] if though else found

    def relations(self) -> list[str] | None:
        """đồng cung | hoặc đồng cung, hoặc xung chiếu"""
        start = self.i
        found: list[str] = []
        self.take("or")
        while True:
            back = self.i
            if found:
                self.take("and")
                if not self.take("or"):
                    self.i = back
                    break
            token = self.take("rel")
            if token is None:
                self.i = back
                break
            found.append(token.value)
        if not found:
            self.i = start
            return None
        return found

    def far_relations(self) -> list[str] | None:
        """Relations that stand after a comma: "gặp Kình, hoặc đồng cung hoặc xung chiếu"."""
        back = self.i
        self.take("and")
        found = self.relations()
        if not found:
            self.i = back
        return found

    # -- Building

    def group(self, names: Names, build: Build, together: bool, at: str) -> Node:
        """Joins the names of a list. A bare comma may mean all or some of them."""
        nodes: list[Node] = []
        seen: set[str] = set()
        for item in names.items:
            options = [name for group in item.alternatives for name in group]
            if item.text in _PAIRS:
                both = [build(name, item.text) for name in options]
                nodes.append(_pair(both, item.text, at, _apart(options)))
                continue
            choices = [
                readings([build(name, item.text) for name in group], "star_name", item.text)
                for group in item.alternatives
            ]
            seen |= set(options)
            nodes.append(any_of(choices))
        if len(nodes) == 1:
            return nodes[0]
        if names.either:
            return {"any": nodes}
        for pair in _APART:
            if at == "here" and set(pair) <= seen:
                split = [
                    node
                    for node, item in zip(nodes, names.items, strict=True)
                    if item.alternatives[0][0] in pair
                ]
                nodes = [node for node in nodes if node not in split] + [{"any": split}]
        if together or len(nodes) == 1:
            return all_of(nodes)
        text = ", ".join(item.text for item in names.items)
        return {"agree": [{"any": nodes}, {"all": nodes}], "why": "partial", "text": text}

    def stars(
        self,
        names: Names,
        rels: list[str],
        levels: list[str] | None = None,
        light: str | None = None,
        together: bool = False,
    ) -> Node:
        def build(at: str) -> Build:
            def one(meaning: str, text: str) -> Node:
                node = _leaf(meaning, at, self.of)
                if node["is"] != "star":
                    if levels in (None, ["*"]) and light is None:
                        return node
                    return all_of([node, unread(f"độ sáng của {text}", "no_data")])
                of = {"of": self.of} if self.of else {}
                if light:
                    return {"is": "light", "stars": [meaning], "at": at, "light": light} | of
                if levels and levels != ["*"]:
                    return {"is": "level", "star": meaning, "at": at, "in": levels} | of
                return node

            return one

        return any_of([self.group(names, build(at), together, at) for at in rels])

    # -- Clauses

    def person(self) -> Node | None:
        """Đàn bà tuổi Giáp, Ất | sinh năm Ngọ, Mùi | Dương nam, âm nữ"""
        nodes: list[Node] = []
        if token := self.take("sex"):
            nodes.append({"is": "sex", "sex": token.value})
        if self.kind(1) == "polar":
            self.take("age")
        kinds: list[Node] = []
        while token := self.take("polar"):
            sex, polar = token.value
            kinds.append(all_of([{"is": "sex", "sex": sex}, {"is": "stem", "in": list(polar)}]))
            if self.kind(1) == "polar":
                self.take("and", "or")
        if kinds:
            nodes.append(any_of(kinds))
        ages: list[Node] = []
        while self.take("age"):
            stems: list[str] = []
            years: list[str] = []
            while True:
                back = self.i
                if stems or years:
                    self.take("and", "or")
                token = self.take("stem", "branches") or self.take_text("Quý")
                if token is None:
                    self.i = back
                    break
                (years if token.kind == "branches" else stems).append(token.text)
            if not stems and not years:
                return None
            ages += [{"is": "stem", "in": stems}] if stems else []
            ages += [{"is": "year", "in": years}] if years else []
            if self.kind(1) == "age":
                # "ứng hợp với tuổi Giáp và khắc tuổi Đinh" speaks to both groups.
                self.take("and")
        if ages:
            nodes.append(any_of(ages))
        return all_of(nodes) if nodes else None

    def marks(self) -> Node | None:
        """Tuần, Triệt án ngữ"""
        found = []
        while token := self.take("mark"):
            found.append(token.value)
            self.take("and", "or")
        if not found or not self.take("void"):
            return None
        of = {"of": self.of} if self.of else {}
        return any_of([{"is": "marker", "marker": name} | of for name in found])

    def vague(self) -> Node | None:
        """nhiều sao sáng sủa tốt đẹp hội hợp, nhất là Phủ, Vũ"""
        start = self.i
        if not self.take("vague"):
            return None
        self.take("light", "harsh")
        self.far_relations()
        back = self.i
        self.skip("and")
        if self.take("such"):
            listed = ("star", "pair", "group", "and", "or", "many", "mark", "level", "light", "rel")
            while self.take(*listed):
                pass
        else:
            self.i = back
        return unread(spell(self.tokens[start : self.i]).rstrip(","), "threshold")

    def one_of_each(self) -> Node | None:
        """hai Chính diệu, một là Nam Đẩu tinh và một là Bắc Đẩu tinh tọa thủ đồng cung"""
        groups: list[Node] = []
        self.take("two")
        while self.kind() in ("and", "each"):
            self.skip("and")
            group = self.take("group") if self.take("each") else None
            if group is None:
                return None
            groups.append(any_of([_leaf(name, "here", self.of) for name in group.value]))
        self.take("seat")
        return all_of(groups) if len(groups) == 2 and self.relations() == ["here"] else None

    def dipper(self, stars: tuple[str, ...]) -> Node | None:
        """Chính diệu Nam Đẩu tinh tọa thủ [như Thiên Phủ, Thiên Tướng]

        The book weighs one star of each kind together, and Tử Vi beside a star, in other lines.
        """
        if not self.take("seat"):
            return None
        if self.kind() == "word" and self.tokens[self.i].text == "như":
            while self.kind() != "end" and self.tokens[self.i].text not in ("thì", ":", "."):
                self.i += 1
        (others,) = (names for names in _DIPPERS.values() if names != stars)
        mine, theirs = (
            any_of([_leaf(name, "here", self.of) for name in names])
            for names in (stars, (*others, "Tử Vi"))
        )
        return all_of([mine, {"not": theirs}])

    def thing(self, opening: str = "") -> Node | None:
        """What a palace or star meets: a star list, a group, a marker or "many stars"."""
        if self.kind() == "two":
            return self.one_of_each()
        if self.kind() == "mark":
            return self.marks()
        if self.kind() == "vague":
            return self.vague()
        many = self.take("many")
        if group := self.take("group"):
            subject = self.seated | set(self.topic.stars)
            members = [name for name in group.value if name not in subject] or list(group.value)
            if group.value in _DIPPERS.values() and (node := self.dipper(group.value)):
                return node
            levels = self.levels()
            self.last = rels = self.far_relations() or self.last
            if levels and not many:
                return self.stars(
                    Names([Item([(name,)], name) for name in members], True), rels, levels
                )
            of = {"of": self.of} if self.of else {}
            if many:
                nodes: list[Node] = [
                    {"is": "many", "stars": members, "at": at, "text": f"nhiều {group.text}"} | of
                    for at in rels
                ]
            else:
                nodes = [
                    {"is": "star", "star": name, "at": at} | of for at in rels for name in members
                ]
            return any_of(nodes)
        if many:
            return None
        names = self.names()
        if names is None:
            return None
        # "không bị Kình, Đà xâm phạm" is about each star of the list.
        names.either = names.either or opening == "không bị"
        self.also()
        levels, light = self.levels(), self.take("light")
        seat = self.take("seat")
        if elsewhere := self.attempt(lambda: self.elsewhere(names)):
            return elsewhere
        far = self.far_relations() or []
        if seat and opening == "không có":
            far = ["here", *far]
        rels = far or self.last
        self.last = rels
        return self.stars(names, rels, levels, light.value if light else None)

    def elsewhere(self, names: Names) -> Node | None:
        """Nhật tọa thủ tại Mão, Nguyệt tọa thủ tại Hợi hợp chiếu: stars at named branches."""
        seats: list[Node] = []
        found: list[Item] = []
        while True:
            self.take("rel")
            at = self.branches() if self.take("at") else None
            if not at or len(at) != 1:
                return None
            if any(name.startswith(("@", "Hóa ")) for name in names.meanings):
                return None
            found += names.items
            seats += [{"is": "sits", "star": name, "in": at[0]} for name in names.meanings]
            self.take("and")
            if rels := self.relations():
                break
            more = self.names()
            if more is None or not self.take("seat"):
                return None
            names = more
        if "here" in rels:
            return None
        self.last = rels
        return all_of([self.stars(Names(found, False), rels, together=True), *seats])

    def crowd(self) -> Node | None:
        """Tuần, Triệt án ngữ | nhiều sao sáng sủa | nhiều Sát tinh hội hợp"""
        return self.thing() if self.kind() in ("mark", "vague", "many", "group", "two") else None

    def met(self) -> Node | None:
        """gặp Xương, Khúc hội hợp | không gặp Tuần, Triệt án ngữ"""
        no = self.take("no")
        opening = no or self.take("with")
        if not opening:
            return None
        self.take("or")
        self.last = [opening.value]
        node = self.thing(opening.text.casefold())
        if node is None:
            return None
        while True:
            back = self.i
            self.take("and")
            either = self.take("or")
            if not either or self.kind() not in ("star", "pair", "mark", "group", "vague", "many"):
                self.i = back
                break
            start = self.i
            more = self.thing()
            # "gặp Mã xung chiếu, hay Mã tọa thủ": a seated star is a case of its own.
            if more is None or any(token.kind == "seat" for token in self.tokens[start : self.i]):
                self.i = back
                break
            node = {"any": [node, more]}
        return {"not": node} if no else node

    def despite(self) -> Node | None:
        """dù đắc địa hay hãm địa: holds either way, so it puts no limit on the chart."""
        if self.levels() == ["*"]:
            return {"all": []}
        if not self.take("though") or self.attempt(self.met) is None:
            return None
        while True:
            back = self.i
            self.skip("and", "or")
            if self.i == back or self.attempt(self.met) is None:
                self.i = back
                break
        return {"all": []}

    def flanked(self) -> Node | None:
        """giáp Nhật, giáp Nguyệt | giáp Nhật tại Dần, giáp Nguyệt tại Tý"""
        found: list[str] = []
        seats: list[Node] = []
        while self.take("flank"):
            names = self.names()
            if names is None or any(len(item.alternatives[0]) > 1 for item in names.items):
                return None
            found += names.meanings
            back = self.i
            if self.take("at") and (at := self.branches()) and len(at) == 1:
                seats += [{"is": "sits", "star": name, "in": at[0]} for name in names.meanings]
            else:
                self.i = back
            back = self.i
            self.take("and")
            if self.kind() != "flank":
                self.i = back
                break
        plain = [name for name in found if not name.startswith(("@", "Hóa "))]
        of = {"of": self.of} if self.of else {}
        if not found or plain != found or len(found) > 2:
            return None
        if len(found) == 2:
            return all_of([{"is": "flank", "stars": found} | of, *seats])
        return all_of([{"is": "star", "star": found[0], "at": "flank"} | of, *seats])

    def seat(self) -> Node | None:
        """Tử, Phủ [miếu địa] [tại Dần] tọa thủ [tại Dần] [đồng cung] [xung chiếu]"""
        names = self.names()
        if names is None:
            return None
        pair = tuple(names.meanings)
        self.also()
        levels = self.levels()
        light = self.take("light")
        parts: list[Node] = []
        if place := self.place_before_seat(levels is not None):
            parts.append(place)
        if self.kind(1) in ("seat", "solo"):
            self.take("and")
        solo, seat = self.take("solo"), None
        if not solo:
            seat = self.take("seat")
        if seat and seat.value:
            self.guards(seat.value)
        if seat and (elsewhere := self.attempt(lambda: self.elsewhere(names))):
            return elsewhere
        if seat or solo:
            back = self.i
            if self.take("at") and (found := self.branches()):
                self.of_branch(parts, found)
            elif self.i > back and (token := self.take("palace")) and token.value in _PALACE_IDS:
                self.guards(token.value)
            else:
                self.i = back
        together = False
        rels = self.relations()
        if rels == ["here"]:
            together = True
            if self.kind() in ("branches", "typo") and (place := self.seated_at()):
                parts.append(place)
        elif rels is None:
            back = self.i
            self.take("and")
            more = self.relations() if self.kind() == "or" else None
            if more:
                rels = ["here", *more]
            else:
                self.i = back
                rels = ["here"]
        elif seat:
            rels = ["here", *rels] if self.tokens[self.i - 2].kind == "or" else rels
        if not together and rels == ["here"] and len(pair) == 2:
            # The section opens with "A hay B tọa thủ", so its later "A, B" means either.
            names.either = names.either or set(pair) == set(self.topic.stars)
        node = self.stars(names, rels, levels, light.value if light else None, together)
        if solo:
            major = set(pair) & set(MAJORS)
            alone: Node = {"is": "alone"} if major else {"is": "marker", "marker": "Vô chính diệu"}
            parts.append(alone)
        self.last = rels
        if "here" in rels:
            self.seated |= set(pair)
        return all_of([node, *parts])

    def guards(self, palace: str) -> None:
        """Tử thủ Mệnh: the seat names its palace."""
        if palace not in self.topic.here:
            self.of = palace if self.topic.here else None
        elif palace not in self.named:
            self.named.append(palace)

    def place_before_seat(self, after_level: bool) -> Node | None:
        """hãm địa, Tỵ, Hợi | đắc địa tại Tỵ, Hợi"""
        if not after_level:
            return None
        start = self.i
        self.take("and")
        node = self.seated_at()
        if node is None:
            self.i = start
        return node

    def of_branch(self, parts: list[Node], found: list[list[str]]) -> None:
        of = {"of": self.of} if self.of else {}
        nodes: list[Node] = [{"is": "branch", "in": names} | of for names in found]
        parts.append(readings(nodes, "typo", "vị trí in thiếu dấu"))

    def palace(self) -> Node | None:
        """[có] cung Mệnh [an tại Tý, Ngọ] [vô Chính diệu]"""
        if self.kind(1) == "palace":
            self.take("has")
        token = self.take("palace")
        moved = self.kind() == "at"
        if token is None and not moved:
            return None
        if token and token.value == "menh_than":
            # "Cung Mệnh hay cung Thân" is the palace under judgement only where both may be.
            if not {"menh", "than"} <= set(self.topic.here):
                return None
            self.of = None
        elif token:
            if token.value in self.topic.here and token.value not in self.named:
                self.named.append(token.value)
            # "Cung Mệnh có ..., cung Thân có ...": the second one is not the palace judged.
            self.of = None if token.value in self.named[:1] else token.value
        parts: list[Node] = []
        if token and (light := self.take("light")):
            # A bright palace, not a bright star: the book gives no way to measure it.
            parts.append(unread(f"{token.text} {light.text}", "threshold"))
        if token and (ground := self.take("ground")):
            of = {"of": self.of} if self.of else {}
            parts.append({"is": "branch", "in": list(ground.value)} | of)
        if place := self.seated_at():
            parts.append(place)
        back = self.i
        self.take("and")
        if self.take("empty"):
            of = {"of": self.of} if self.of else {}
            parts.append({"is": "marker", "marker": "Vô chính diệu"} | of)
        else:
            self.i = back
        if self.kind(1) == "has":
            self.take("and")
        if not parts and self.kind() not in ("has", "flank", "with", "no"):
            return None
        return all_of(parts) if parts else {"all": []}

    def beside(self) -> Node | None:
        """cung nhị hợp có Lộc tọa thủ"""
        side = self.take("side")
        if side is None or not self.take("has"):
            return None
        names = self.names()
        if names is None:
            return None
        self.take("seat")
        return self.stars(names, [side.value], together=True)

    def held(self) -> Node | None:
        """có Tử tọa thủ[, có Vũ tọa thủ][, hay có Tử, Vũ tọa thủ đồng cung]"""
        nodes: list[Node] = []
        either = False
        while True:
            back = self.i
            if nodes:
                self.take("and")
                either_here = bool(self.take("or"))
            else:
                either_here = False
            if not self.take("has"):
                self.i = back
                break
            node = self.attempt(self.crowd) or self.attempt(self.seat)
            if node is None:
                self.i = back
                break
            either = either or either_here
            nodes.append(node)
        if not nodes:
            return None
        return any_of(nodes) if either else all_of(nodes)

    def solo(self) -> Node | None:
        """Đơn thủ tại Tý, Ngọ | Tọa thủ từ Dần đến Ngọ, under a star heading"""
        token = self.take("solo", "seat")
        if token is None:
            return None
        place = self.seated_at()
        parts: list[Node] = []
        if token.kind == "solo":
            minor = self.topic.stars and set(MAJORS).isdisjoint(self.topic.stars)
            parts.append({"is": "marker", "marker": "Vô chính diệu"} if minor else {"is": "alone"})
        parts += [place] if place else []
        return all_of(parts) if parts else None

    def moved_body(self) -> Node | None:
        """Thân cư Thiên Di | Cung Mệnh và cung Thân đồng nhất"""
        if self.take("same"):
            return {"is": "body", "in": ["menh"]}
        if not self.take("body"):
            return None
        token = self.take("palace") or self.take("star")
        ident = {"Phúc Đức": "phuc_duc"}.get(token.text, token.value) if token else None
        return {"is": "body", "in": [ident]} if ident in _PALACE_IDS else None

    def light(self) -> Node | None:
        """Sáng sủa tốt đẹp, under a star heading"""
        token = self.take("light")
        stars = [name for name in self.topic.stars if not name.startswith(("@", "Hóa "))]
        if token is None:
            return None
        if not stars:
            return unread(token.text, "threshold")
        # Stars that make up a set shine together, wherever each of them meets the palace.
        alone = self.topic.either or len(stars) == 1 or stars == list(SAT_TINH) or _apart(stars)
        at = "here" if alone else "meet"
        return {"is": "light", "stars": stars, "at": at, "light": token.value}

    def relation_of_cuc(self) -> Node | None:
        """Mệnh sinh Cục | Mệnh Cục tương khắc"""
        token = self.take("menh_cuc")
        return {"is": "menh_cuc", "in": list(token.value)} if token else None

    def empty(self) -> Node | None:
        """Vô Chính diệu"""
        return {"is": "marker", "marker": "Vô chính diệu"} if self.take("empty") else None

    def understood(self, read: Callable[[], Node | None]) -> Node | None:
        """ "Tham chung vai với Cự": words nobody knows after a bare star may change its place."""
        opening = self.kind()
        node = read()
        if node and opening in ("star", "pair", "has") and self.i < len(self.tokens):
            after = self.tokens[self.i]
            known = after.kind != "word" or after.value in _MEANING or after.text in ".:;"
            topic = set(self.topic.stars).issuperset(names_of(node))
            if not known and not topic and self.tokens[self.i - 1].kind in ("star", "pair"):
                return None
        return node

    def daytime(self) -> Node | None:
        """Sinh ban ngày | Người sinh ban đêm"""
        token = self.take("daytime")
        return unread(token.text) if token else None

    def clause(self) -> Node | None:
        for read in (
            self.daytime,
            self.person,
            self.despite,
            self.relation_of_cuc,
            self.moved_body,
            self.crowd,
            self.met,
            self.flanked,
            self.palace,
            self.beside,
            self.held,
            self.seat,
            self.solo,
            self.light,
            self.empty,
        ):
            if node := self.attempt(lambda read=read: self.understood(read)):  # type: ignore[misc]
                return node
        return None

    def condition(self) -> Node | None:
        """Clauses up to the first word that is not part of one."""
        runs: list[list[tuple[str, Node]]] = [[]]
        series = False
        while self.kind() != "end":
            back = self.i
            self.skip("and")
            either = self.take("or")
            self.skip("and")
            opening = self.kind()
            beside = self.i and self.tokens[self.i - 1].text in ("cùng với", "cùng")
            if series and opening == "with" and self.kind(1) == "or":
                either = self.tokens[self.i + 1]
            node = self.attempt(self.thing) if beside and opening == "star" else self.clause()
            if node is None:
                self.i = back
                break
            if node == {"all": []}:
                continue
            run = runs[-1]
            if either and either.text == "hoặc" and not series and self.again():
                # "hoặc A, hoặc B" is a choice of its own, not a choice with what came before.
                series, either = True, None
            if self.topic.outline and opening in ("star", "solo", "seat") and self.apart(run, node):
                person = next((i for i, (kind, _) in enumerate(run) if kind not in _PERSON), 0)
                runs.append([*run[:person], (opening, node)])
                continue
            if opening == "star" and any(t.kind == "seat" for t in self.tokens[back : self.i]):
                opening = "has"
            opened = [kind for kind, _ in run]
            again = next((i for i, (_, item) in enumerate(run) if item == node), None)
            if either and run and opening in ("at", "palace"):
                same = next((i for i, kind in enumerate(opened) if kind not in _PERSON), len(run))
                runs.append([*run[:same], (opening, node)])
            elif either and opening == "star" and again is not None:
                # "Cự gặp A, hay nếu Cự gặp B" starts over from the star named again.
                runs.append(run[: again + 1])
            elif either and opening == "with" and opened[-1:] == ["star"] and "with" in opened:
                # "gặp A, B, hay gặp C, D": the second pair starts over from the first "gặp".
                runs.append([*run[: opened.index("with")], (opening, node)])
            elif opening in _PERSON and self.another(run, node):
                runs.append([(opening, node)])
            elif either and opening == "has" and "has" in opened[:-1]:
                # "có A, gặp B, hay có C, gặp D" starts over in the same palace.
                runs.append([*run[: opened.index("has")], (opening, node)])
            elif either and run:
                run[-1:] = [(opening, self.choice(run, node, opening))]
            else:
                run.append((opening, node))
        return self.join(self.placed([run for run in runs if run]))

    def apart(self, run: list[tuple[str, Node]], node: Node) -> bool:
        """ "A đồng cung, B đồng cung": two cases when no chart seats both beside the star of the
        section. The placement rules decide, first without the places, which may be misprinted.

        One of the two may never sit there at all: the book prints one line under each of its
        stars. The other one is a case all the same.
        """
        if not run:
            return False
        here = self.topic.judged_at
        topic = [_leaf(name, "here", None) for name in self.topic.stars if name in MAJORS]
        before, after = (
            [part for item in nodes for part in item.get("all", [item])]
            for nodes in ([*topic, *(item for _, item in run)], [*topic, node])
        )
        bare = [[part for part in side if part.get("is") != "branch"] for side in (before, after)]
        if exclusive(bare[0], bare[1], here) or exclusive(before, after, here):
            return True
        seated = all(leaf.get("at", "here") == "here" for leaf in leaves({"all": sum(bare, [])}))
        return seated and _fits(bare[0], here) != _fits(bare[1], here)

    @staticmethod
    def another(run: list[tuple[str, Node]], node: Node) -> bool:
        """A second birth year or sex after a palace was placed belongs to another person."""
        placed = any(kind not in _PERSON for kind, _ in run)
        before = [item for kind, item in run if kind in _PERSON]
        if not placed or not before:
            return False
        # Sex on one side, stem and branch of the birth year on the other.
        sexed, born = (
            {leaf["is"] == "sex" for leaf in leaves(item)} for item in (all_of(before), node)
        )
        return not sexed.isdisjoint(born)

    @staticmethod
    def placed(runs: list[list[tuple[str, Node]]]) -> list[list[tuple[str, Node]]]:
        """A person without a palace of their own is still the person before."""
        out: list[list[tuple[str, Node]]] = []
        for run in runs:
            if out and all(kind in _PERSON for kind, _ in run):
                out[-1] = out[-1] + run
            else:
                out.append(run)
        return out

    def choice(self, run: list[tuple[str, Node]], node: Node, opening: str) -> Node:
        """ "A, B hay C": the choice is B or C, or the whole run of like clauses."""
        kind, first = run[-1]
        last = {"any": [first, node]}
        if kind in ("at", "palace") and first.get("is") == "branch" and opening == "has":
            # "an tại Sửu hoặc có A xung chiếu": the place alone, or the place together with A.
            return readings([last, all_of([first, node])], "ambiguous", "hoặc")
        like = 1
        while like < len(run) and run[-like - 1][0] == run[-1][0] == opening:
            like += 1
        if like == 1:
            return last
        whole = {"any": [*(item for _, item in run[-like:]), node]}
        return readings([last, whole], "ambiguous", "hay")

    def join(self, runs: list[list[tuple[str, Node]]]) -> Node | None:
        if not runs:
            return None
        plain = any_of([all_of([node for _, node in run]) for run in runs])
        if len(runs) == 1:
            return plain
        # Clauses the last run has beyond the shape of the first may belong to every run.
        first, last = ([_shape(kind, node) for kind, node in run] for run in (runs[0], runs[-1]))
        rest = iter(first)
        if all(kind in rest for kind in last):
            # Nothing in the last run goes beyond the shape of the first.
            return plain
        same = 0
        while same < min(len(first), len(last)) and first[same] == last[same]:
            same += 1
        tail = runs[-1][same:]
        if not tail or not same:
            return plain
        shared = any_of(
            [all_of([node for _, node in run + tail]) for run in runs[:-1]]
            + [all_of([node for _, node in runs[-1]])]
        )
        return readings([plain, shared], "ambiguous", "phần chung của hai vế")

    def again(self) -> bool:
        i = self.i
        while i < len(self.tokens) and self.tokens[i].kind == "and":
            i += 1
        return i < len(self.tokens) and self.tokens[i].text == "hoặc"

    def needed(self) -> Node | None:
        """cần phải gặp A, B mới ...: the meaning waits for these, so they are a condition."""
        back = self.i
        self.skip("and")
        asks = self.take_text("cần") or self.take_text("phải")
        self.take_text("phải")
        marks = [token.text for token in self.tokens[self.i :]]
        end = next((i for i, mark in enumerate(marks) if mark in ".;:"), len(marks))
        node = self.condition() if asks and "mới" in marks[:end] else None
        if node is None:
            self.i = back
        return node

    def left(self) -> list[Token]:
        """Words between the condition and the meaning. Any of them may be part of the condition."""
        stop = self.i
        while stop < len(self.tokens):
            token = self.tokens[stop]
            if token.kind == "word" and (token.value in _MEANING or token.text in ":.;"):
                break
            stop += 1
        if self.carried_on(stop):
            while stop < len(self.tokens) and self.tokens[stop].text not in (",", ".", ":", ";"):
                stop += 1
        block = self.tokens[self.i : stop]
        firm = False
        while block and block[0].kind == "and":
            firm = firm or block[0].text in ("mà", "mà lại")
            block = block[1:]
        told = block and (block[0].kind in ("has", "or", "no") or block[0].text == "bị")
        if told and not firm:
            # "có uy quyền", "hay giúp người", "bị thua thiệt" already tell the meaning. A capital
            # letter may be a misspelled star name.
            if not any(speaks_of_chart(block, i) for i in range(1, len(block))):
                return []
        said = any(token.kind != "and" and token.text not in "()" for token in block)
        return block if said else []

    def carried_on(self, start: int) -> bool:
        """Whether the clause at the first word of the meaning still belongs to the condition."""
        if start >= len(self.tokens):
            return False
        if self.tokens[start].text not in _SOFT:
            before = [token.text for token in self.tokens[self.i : start]]
            return bool({"mà", "mà lại"} & set(before)) and before[-1] != ","
        for token in self.tokens[start:]:
            if token.text in (",", ".", ":", ";"):
                return False
            if token.kind in ("rel", "void"):
                return True
        return False


# Kinds that name something of the chart, as opposed to words any sentence may hold.
_CHART = _SIGNALS - {"with", "no", "seat", "rel", "void", "many"}


def _shape(kind: str, node: Node) -> str:
    """The role of a clause, to compare the two halves of a choice."""
    if kind in ("has", "star") and any(leaf.get("at") == "here" for leaf in leaves(node)):
        return "has"
    return {"no": "with", "has": "with", "star": "with", "palace": "at"}.get(kind, kind)


def speaks_of_chart(tokens: list[Token], i: int) -> bool:
    """Whether a word is about the chart. "gặp nhiều chuyện" is not, "gặp nhiều Sát tinh" is."""
    if tokens[i].kind in ("many", "with", "no"):
        return i + 1 < len(tokens) and speaks_of_chart(tokens, i + 1)
    return tokens[i].kind in _SIGNALS or tokens[i].text[0].isupper()


def _charted(tokens: list[Token], i: int) -> bool:
    if tokens[i].kind != "age":
        return tokens[i].kind in _CHART
    # "tuổi Giáp" is about the chart, "từ 30 tuổi trở đi" is not.
    after = tokens[i + 1] if i + 1 < len(tokens) else None
    return after is not None and (after.kind in ("stem", "branches") or after.text == "Quý")


def opens_with_chart(text: str) -> bool:
    """Whether the words up to the first comma or full stop speak about the chart."""
    tokens = tokenize(text)
    for i, token in enumerate(tokens):
        if token.text in (",", ".", ":", ";"):
            return False
        if _charted(tokens, i):
            return True
    return False


def names_chart(text: str) -> bool:
    tokens = tokenize(text)
    return any(_charted(tokens, i) for i in range(len(tokens)))


def for_both_sexes(text: str) -> bool:
    """ "Đàn ông ..., đàn bà ...": what happens to each, not a condition on the person."""
    said = [token for token in tokenize(text) if token.kind in _SIGNALS]
    sexes = {token.value for token in said if token.kind == "sex"}
    return len(sexes) == 2 and all(token.kind == "sex" for token in said)


def read_sentence(text: str, topic: Topic) -> Reading:
    """Prose: the condition comes first and the meaning follows without a fixed mark."""
    reader = Reader(tokenize(text), topic)
    node = reader.condition()
    if node and reader.kind() == "word" and reader.kind(1) == "palace" and reader.take_text(":"):
        # "Cung Mệnh có Tử tọa thủ: cung Thân có Phá tọa thủ là người ..."
        more = reader.condition()
        node = all_of([node, more]) if more else node
    needed = reader.needed() if node else None
    if node and needed:
        node = all_of([node, needed])
    left = reader.left()
    if node is None and not left and any(token.kind in _SIGNALS for token in reader.tokens):
        # Something about the chart is said, only not where a condition is expected.
        return Reading(unread(spell(reader.tokens)), "")
    if left:
        node = with_unread(node, left)
    rest = spell(reader.tokens[reader.i :]).lstrip(",:. ")
    return Reading(node, rest, tuple(reader.named), needed)


def read_whole(text: str, topic: Topic) -> Node:
    """A clause that must be a condition from its first word to its last."""
    reader = Reader(tokenize(text), topic)
    node = reader.condition()
    reader.skip("and")
    if reader.kind() == "end" and node:
        return node
    return with_unread(node, reader.tokens[reader.i :] or reader.tokens)


def read_case(text: str, topic: Topic) -> Node:
    """The words before the colon of a keyword line."""
    return _bare(text, topic) or read_whole(text, topic)


def _bare(text: str, topic: Topic) -> Node | None:
    """ "Kình, Đà" or "Sáng sủa, Riêu, Kỵ": stars, and not a word on where they stand.

    The book says neither whether one of them is enough nor whether they share the palace or only
    meet it. All of them seated satisfy every reading, none within reach satisfies no reading, and
    whatever lies between stays open.
    """
    reader = Reader(tokenize(text), topic)
    light = reader.attempt(reader.light)
    reader.skip("and")
    names = reader.names()
    if names is None or reader.kind() != "end":
        return None
    seated = reader.stars(names, ["here"])
    node = _at("near", seated)
    if seated.get("why") == "partial" and set(names.meanings) <= set(MAJORS):
        majors = [_leaf(name, "here", None) for name in topic.stars if name in MAJORS]
        _, whole = seated["agree"]
        if not _fits([*majors, whole], topic.judged_at):
            # The frame of the major stars keeps them apart, so together they can only meet.
            node["agree"][1] = _at("meet", whole)
    return all_of([light, node]) if light else node


def _at(distance: str, seated: Node) -> Node:
    """The same stars, looked for further than the palace itself."""
    moved: Node = json.loads(json.dumps(seated).replace('"at": "here"', f'"at": "{distance}"'))
    return moved


def read_places(text: str) -> tuple[Node, tuple[str, ...]] | None:
    """Nhật tọa thủ Dần, Mão. Nguyệt tọa thủ Tuất, Hợi | Nhật, Nguyệt tọa thủ đồng cung tại Sửu

    Where the stars of a heading stand on the chart, whichever palaces those are.
    """
    reader = Reader(tokenize(text), Topic(here=()))
    parts: list[Node] = []
    stars: list[str] = []
    while names := reader.names():
        reader.take("seat")
        joint = reader.relations()
        reader.skip("at")
        found = reader.branches()
        if not found or len(found) > 1 or any(name not in MAJORS for name in names.meanings):
            return None
        seats = [
            all_of([{"is": "sits", "star": name, "in": place} for name in names.meanings])
            for place in ([[name] for name in found[0]] if joint else found)
        ]
        parts.append(any_of(seats))
        stars += names.meanings
        reader.take_text(".")
    return (all_of(parts), tuple(stars)) if parts and reader.kind() == "end" else None


def read_heading(text: str, pairs: Collection[frozenset[str]] = ()) -> tuple[Node, tuple[str, ...]]:
    """The condition of a star heading and the stars it is about.

    One star is seated in the palace. Several stars are a set that meets there: complete with at
    least one of them seated is a match, and a part of it leaves the question open. Stars that the
    book describes under one entry, given in pairs, are no set: each of them is meant.
    """
    reader = Reader(tokenize(text), Topic(here=()))
    if group := reader.take("group"):
        if reader.kind() == "end":
            stars = tuple(group.value)
            return any_of([_leaf(name, "here", None) for name in stars]), stars
        reader.i = 0
    names = reader.names()
    if names is None:
        reader.i = 0
        return read_whole(text, Topic(here=())), ()
    stars = tuple(names.meanings)
    if reader.kind() in ("seat", "rel", "flank"):
        return read_whole(text, Topic(here=())), stars
    # A set, then perhaps a place or companions, as in "Cơ, Nguyệt tại Dần gặp Tả, Hữu".
    parts = [_set(reader, names, frozenset(stars) in pairs)]
    if place := reader.seated_at():
        parts.append(place)
    if more := reader.condition():
        parts.append(more)
    reader.skip("and")
    if reader.kind() != "end":
        return with_unread(all_of(parts), reader.tokens[reader.i :]), stars
    return all_of(parts), stars


def _set(reader: Reader, names: Names, each: bool) -> Node:
    if len(names.items) == 1 or names.either:
        return reader.stars(names, ["here"])
    seated = Names(names.items, True)
    some = reader.stars(seated, ["here"])
    text = ", ".join(item.text for item in names.items)
    whole = reader.stars(names, ["meet"], together=True)
    if each:
        # One of them seated is enough. All of them in sight, none seated, is not settled.
        return {"any": [some, {"agree": [whole, some], "why": "distance", "text": text}]}
    if _apart(names.meanings):
        return some
    return {"agree": [some, whole], "why": "partial", "text": text}
