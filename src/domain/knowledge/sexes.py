"""A sentence such as "trai lấy vợ khéo, gái lấy chồng hiền" tells two people two things.

The chart knows which of them reads it. Printed whole, it lets a woman read what was said of men,
and lets a model tell it to her.
"""

import re

from src.domain.knowledge.tone import CUT

# The palaces whose statements are about the person of the chart. In the others "trai" and "gái"
# are brothers, children or relatives.
ABOUT_THEM = frozenset(
    ("menh", "than", "phu_the", "tai_bach", "quan_loc", "no_boc", "thien_di", "tat_ach")
)
_WORDS = {"trai": "male", "trại": "male", "đàn ông": "male", "gái": "female", "đàn bà": "female"}
# "con gái", "người đàn bà" and "có gái theo" are somebody else, "can đảm như đàn ông" is a
# comparison, "trai hay gái" is everybody.
_ONE = re.compile(
    r"(?<!con )(?<!anh )(?<!chị )(?<!em )(?<!người )(?<!ma )(?<!có )(?<!trai )(?<!hay )(?<!với )"
    r"(?<!của )(?<!như )(?<!ghét )(?<!thấy )(?<!hạng )(?<!\w)"
    r"(trại(?= lấy)|trai(?! gái| hay gái)|đàn ông(?! con)|gái(?! đẹp)|đàn bà(?! con))(?!\w)",
    re.IGNORECASE,
)
# Said of both again.
_BOTH = re.compile(r", (?=(?:cả hai|vợ chồng|hai người|nhưng (?:nên|cả hai)|nên muộn)(?!\w))", re.I)
_JOINS = re.compile(r"(?:,|;)? ?(?:còn |nhưng )?$", re.IGNORECASE)
_AGAIN = re.compile(rf"{re.escape(CUT)}(?:[,.;]? {re.escape(CUT)})+")


def theirs(text: str, sex: str) -> str | None:
    """The statement without what it says of the other sex alone, each gap marked. None when
    nothing is left that is about this one."""
    head, colon, said = text.partition(":")
    if not colon or _ONE.search(head):
        head, colon, said = "", "", text
    kept = [_sentence(item, sex) for item in re.split(r"(?<=[.;])\s+", said.strip())]
    # "Đàn bà ... Sau này sinh nở rất nguy nan": where only the other sex is spoken of, what
    # follows is about them too. Where both are, it is about both.
    if CUT in kept and all(_WORDS[one[0].lower()] != sex for one in _ONE.finditer(said)):
        kept = kept[: kept.index(CUT) + 1]
    whole = _AGAIN.sub(CUT, " ".join(kept))
    if whole == said.strip():
        return text
    if not re.search(r"\w", whole.replace(CUT, "")):
        return None
    return f"{head}{colon} {whole}" if colon else whole


def _sentence(text: str, sex: str) -> str:
    found = list(_ONE.finditer(text))
    if all(_WORDS[one[0].lower()] == sex for one in found):
        return text
    ends = [one.start() for one in found[1:]] + [len(text)]
    parts, at = [], 0
    for one, end in zip(found, ends, strict=True):
        if both := _BOTH.search(text, one.end(), end):
            end = both.start()
        else:
            # What joins this half to the next, or ends the sentence, is no part of it.
            joint = _JOINS.search(text, one.end(), end) if end < len(text) else None
            end = joint.start() if joint else len(text.rstrip(".;"))
        parts.append(text[at : one.start()])
        parts.append(text[one.start() : end] if _WORDS[one[0].lower()] == sex else CUT)
        at = end
    whole = "".join(parts) + text[at:]
    # A sentence that is a gap from end to end needs no full stop.
    return CUT if whole.rstrip(".;") == CUT else whole
