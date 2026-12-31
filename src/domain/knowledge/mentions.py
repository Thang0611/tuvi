"""Finds the names of a chart in ordinary Vietnamese text.

Star and palace names are made of everyday syllables: "cơ hội" begins with a star, "thân thiện"
with a palace. Capital letters and the words next to them decide. In doubt a word counts as a
name: one more attempt at writing costs less than a wrong name in front of a reader.
"""

import re
import unicodedata
from dataclasses import dataclass

from src.domain import tuvi_rules as rules
from src.domain.knowledge.names import SHORT, STARS
from src.domain.lunar import BRANCHES, STEMS

_PALACES = tuple(name for _, name in rules.PALACES)
_HOA = tuple(f"Hóa {kind}" for kind in rules.HOA_TYPES)

# --- One spelling

# Where the tone mark sits in an open syllable is a matter of taste: hoá and hóa are one word.
_TONES = dict(
    pair.split(":")
    for pair in (
        "oà:òa oá:óa oả:ỏa oã:õa oạ:ọa oè:òe oé:óe oẻ:ỏe oẽ:õe oẹ:ọe uỳ:ùy uý:úy uỷ:ủy uỹ:ũy uỵ:ụy"
    ).split()
)
_AFTER_Q = {old: new for new, old in _TONES.items() if new[0] == "u"}
_SAME = {"kị": "kỵ", "hỉ": "hỷ", "tị": "tỵ", "kỉ": "kỷ", "sỹ": "sĩ", "quí": "quý", "mẹo": "mão"}


def plain(text: str) -> str:
    """One spelling for everything that is compared: tone marks, i or y, spaces, capitals."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"(?<=\w)[-\u2010\u2011](?=\w)", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"[^\W\d_]{2,}", lambda m: _capitals(m[0]), text)
    text = re.sub(rf"(?<![qQ])({'|'.join(_TONES)})(?!\w)", lambda m: _TONES[m[1]], text)
    text = re.sub(rf"(?<=[qQ])({'|'.join(_AFTER_Q)})(?!\w)", lambda m: _AFTER_Q[m[1]], text)
    return re.sub(
        rf"\b({'|'.join(_SAME)})\b", lambda m: _like(_SAME[m[1].lower()], m[1]), text, flags=re.I
    )


def _capitals(word: str) -> str:
    return word.capitalize() if word.isupper() else word


def _like(word: str, model: str) -> str:
    return word.capitalize() if model[0].isupper() else word


# --- Names


def _full_names() -> dict[tuple[str, ...], frozenset[str]]:
    pairs = (
        *((name, name) for name in STARS),
        *((name, name) for name in _HOA),
        # "Phúc Đức" is a palace and a star as well.
        *((name, f"cung {name}") for name in _PALACES if " " in name),
        *((name, f"@{name}") for name in rules.TRANG_SINH_RING if " " in name),
        *((name, name) for name in rules.CUC_NAMES.values()),
    )
    found: dict[tuple[str, ...], set[str]] = {}
    for words, name in pairs:
        found.setdefault(tuple(words.lower().split()), set()).add(name)
    return {key: frozenset(names) for key, names in found.items()}


# The subject itself is not a star, and neither are people the books compare somebody to. A person
# who is not listed here counts as a star.
_NOBODY = (
    "Tử Vi Đẩu Số|Khổng Tử|Mạnh Tử|Lão Tử|Trang Tử|Tôn Tử|Hàn Phi Tử|Tử Lộ|Tử Lê|Tử Phòng|"
    "Trương Tử Phòng|Trương Lương|Khương Tử Nha|Hạng Vũ|Hán Vũ Đế|Hán Quang Vũ|Lưu Bang|Lưu Bị|"
    "Lưu Hầu|Lưu Huyền Đức|Lịch Sinh|Thạch Sùng|Nhan Hồi|Dương Quý Phi"
)
_FULL = {
    **_full_names(),
    **{tuple(name.lower().split()): frozenset[str]() for name in _NOBODY.split("|")},
}
_LONGEST = max(map(len, _FULL))
_FIRST = frozenset(words[0] for words in _FULL)
# Names that are ordinary words when written without capitals.
_EVERYDAY = frozenset(
    "tử vi|linh tinh|đào hoa|bác sĩ|lực sĩ|thiên tài|tướng quân|phúc đức|thai phụ|thiên sứ|"
    "vũ khúc|thái dương|thanh long|hỏa tinh|phụ mẫu|phu thê|huynh đệ|tử tức|hóa quyền|"
    "hóa khoa".split("|")
)
# The words around "Tử Vi" when it is the subject and not the star.
_SUBJECT = frozenset(
    "sách xem số môn khoa học thầy theo về hiểu tin nghề bộ kiến trong quan niệm thống thuật "
    "nhìn luận lối".split()
)


def _singles() -> dict[str, frozenset[str]]:
    found = {short: set(names) for short, names in SHORT.items() if " " not in short}
    for name in BRANCHES:
        found.setdefault(name, set()).add(f"chi {name}")
    for name in STEMS:
        found.setdefault(name, set()).add(f"can {name}")
    for name in rules.ELEMENTS:
        found.setdefault(name, set()).add(f"hành {name}")
    for name in ("Mệnh", "Thân"):
        found.setdefault(name, set()).add(f"cung {name}")
    for name in ("Tuần", "Triệt"):
        found.setdefault(name, set()).add(name)
    return {short: frozenset(names) for short, names in found.items()}


_SINGLE = _singles()
_LOWER = {name.lower(): name for name in _SINGLE}
# The word before settles which name a syllable is.
_BEFORE = {
    **dict.fromkeys(("tuổi", "năm", "giờ", "ngày", "tháng", "can", "chi"), ("chi ", "can ")),
    **dict.fromkeys(("mệnh", "mạng", "hành", "thuộc"), ("hành ",)),
    **dict.fromkeys(("ở", "tại"), ("chi ", "cung ")),
    "cung": ("cung ", "chi "),
}
# "tuổi thân" names a year of birth, "người lớn tuổi thân thiện" and "bây giờ thân hơn" do not.
_NO_BIRTH = {
    "tuổi": frozenset("lớn nhiều cao ít trẻ hơn kém".split()),
    "giờ": frozenset({"bây"}),
}
# Capital letters that open an ordinary sentence although the syllable is a name.
_ORDINARY = frozenset(
    "Không Khách Cô Cái Phụ Y Sinh Dưỡng Mộ Suy Tuyệt Thai Quan Hình Bệnh Dần Mùi Quý Tân".split()
)
_ACTS = frozenset(
    "cho gợi khiến làm nhắc mang đem thủ tọa chiếu giúp ở tại đóng hóa chủ cùng".split()
)
_NOT_A_NAME = {
    "Mệnh": frozenset("lệnh đề giá danh chung".split()),
    "Tuần": frozenset("tới sau này trước đầu tự hoàn lễ trăng nào làm".split()),
    "Triệt": frozenset("để tiêu hạ phá".split()),
}


@dataclass(frozen=True)
class Mention:
    start: int
    end: int
    # A short name can have more than one meaning.
    names: frozenset[str]


@dataclass(frozen=True)
class _Token:
    text: str
    low: str
    start: int
    end: int

    @property
    def capital(self) -> bool:
        return self.text[0].isupper()


def find(text: str) -> list[Mention]:
    """Names in text that went through plain()."""
    tokens = [
        _Token(match[0], match[0].lower(), match.start(), match.end())
        for match in re.finditer(r"[^\W\d_]+|\d+|[^\w\s]|_", text)
    ]
    found, at = [], 0
    while at < len(tokens):
        size, names = _full(tokens, at)
        if size == 1:
            names = _single(tokens, at)
        if names:
            found.append(Mention(tokens[at].start, tokens[at + size - 1].end, names))
        at += size
    return found


def _word(tokens: list[_Token], at: int) -> str:
    return tokens[at].low if 0 <= at < len(tokens) else ""


def _full(tokens: list[_Token], at: int) -> tuple[int, frozenset[str]]:
    """How many words were read, and the name. Words that only look like a name are read as well."""
    if tokens[at].low not in _FIRST:
        return 1, frozenset()
    for size in range(min(_LONGEST, len(tokens) - at), 1, -1):
        words = tokens[at : at + size]
        key = tuple(word.low for word in words)
        if key not in _FULL:
            continue
        names, before = _FULL[key], _word(tokens, at - 1)
        # "hóa Quyền" is a name although its first word is not capitalised.
        titled = words[-1].capital if names & {*_HOA} else all(word.capital for word in words)
        subject = before in _SUBJECT or _word(tokens, at + size) == "học"
        if "Tử Vi" in names and subject:
            return size, frozenset()
        if titled or " ".join(key) not in _EVERYDAY or before in ("sao", "cung"):
            return size, _meant(names, before)
        return size, frozenset()
    return 1, frozenset()


def _meant(names: frozenset[str], before: str) -> frozenset[str]:
    palaces = frozenset(name for name in names if name.startswith("cung "))
    if before in ("cung", "ở"):
        return palaces or names
    return (names - palaces or names) if before == "sao" else names


def _single(tokens: list[_Token], at: int) -> frozenset[str]:
    word, before, after = tokens[at], _word(tokens, at - 1), _word(tokens, at + 1)
    name = _LOWER.get(word.low)
    if name is None:
        # "cung Nô" is nobody's palace here, and so is any other word with a capital.
        unknown = before == "cung" and word.capital
        return frozenset({f"cung {word.text}"}) if unknown else frozenset()
    names = _SINGLE[name]
    groups = [
        group
        for kind in _BEFORE.get(before, ())
        if (group := frozenset(item for item in names if item.startswith(kind)))
    ]
    # "cung Thân" is the palace, or the one at the branch Thân.
    narrowed = frozenset().union(*groups)
    tells = before in ("tuổi", "giờ", "mệnh", "mạng", "hành", "cung") and (
        _word(tokens, at - 2) not in _NO_BIRTH.get(before, ())
    )
    if narrowed and (word.capital or tells):
        return narrowed
    if not word.capital:
        return frozenset()
    if not _opens(tokens, at):
        plain_word = (word.text, after) in (("Việt", "nam"), ("Quý", "vị"), ("Quý", "bạn"))
        return frozenset() if plain_word else names
    if name in _NOT_A_NAME:
        return frozenset() if after in _NOT_A_NAME[name] else names
    # At the start of a sentence every word has a capital. A second name or a verb a star takes
    # gives the name away.
    follows = tokens[at + 1] if at + 1 < len(tokens) else None
    listed = follows is not None and follows.capital and follows.text in _SINGLE
    # "chủ về" is what a star does, "chủ động" is not.
    acts = after in _ACTS and (after, _word(tokens, at + 2)) != ("chủ", "động")
    return names if listed or (acts and name not in _ORDINARY) else frozenset()


def _opens(tokens: list[_Token], at: int) -> bool:
    return at == 0 or tokens[at - 1].text in tuple('.!?:;…"“”(–—•')
