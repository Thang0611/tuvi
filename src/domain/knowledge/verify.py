"""Checks an article against the facts and the quotations it was given. No model takes part.

A claim has three parts: what the book says, what the writer concludes from it and what the reader
can do. Code prints the facts and the passages next to it. This file checks the shape of an answer,
what its claims rest on and what they quote. What the words may not say is in wording.py. Whether
a claim is true to its passages takes a reader who understands them: see rereading.py.
"""

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any

from src.domain.knowledge.mentions import plain
from src.domain.knowledge.tone import polarity
from src.domain.knowledge.wording import refused

# Code, and what the writer is told to do about it. Only the code is ever stored.
CODES = {
    "shape": "Trả về đúng một đối tượng JSON theo khuôn đã cho.",
    "length": "Giữ độ dài trong khoảng cho phép. Câu hỏi cuối phải kết thúc bằng dấu hỏi.",
    "markup": "Chỉ viết chữ tiếng Việt trên một dòng, không định dạng, liên kết, ký hiệu lạ hay chỗ "
    "liên hệ.",
    "unknown_source": "Mã câu sách này không có trong gói.",
    "one_sided": "Hai câu sách này trái nhau, phải dẫn cả hai và nói rõ là chúng khác nhau.",
    "thin": "Phần summary phải dựa vào ít nhất hai câu sách.",
    "impersonal": "Phải dùng ít nhất một câu sách có tầng “rieng”.",
    "name": "Không nêu tên sao, cung khác, can chi hay ngũ hành. Phần mềm đã in phần đó.",
    "position": "Không kể dữ kiện của lá số: sao, vị trí, quan hệ, độ sáng, bản mệnh, giờ ngày "
    "tháng năm sinh. Phần mềm đã in phần đó.",
    "time": "Không nêu con số, tuổi, năm, tháng, giai đoạn hay mốc của đời người.",
    "misquote": "Trong ngoặc kép phải là nguyên văn câu sách được dẫn.",
    "absolute": "Không nói chắc chắn. Viết như một khả năng: thường, dễ, có thể, sách cho rằng.",
    "health": "Không nói về bệnh hay chữa bệnh, kể cả để khuyên phòng tránh.",
    "money": "Không nói về đầu tư, vay mượn, cờ bạc hay cúng lễ, bùa phép, kể cả để khuyên tránh.",
    "heavy": "Bỏ lời nặng nề, như chết chóc, tù tội, kiện tụng, ly hôn, trắng tay hay chê bai.",
    "opposite": "Nhận định đang nói ngược ý câu sách.",
    "reread_opposite": "Người soát thấy chỗ này nói ngược ý câu sách. Viết lại cho đúng ý.",
    "reread_added": "Người soát thấy chỗ này thêm điều câu sách không nói. Bỏ phần thêm.",
    # Of an essay, which is written from points and names the chart: see essay.py.
    "unknown_point": "Mã này không có trong gói.",
    "missing_point": "Ý chính này chưa có phần nào nhận. Đưa nó vào bài.",
    "ungrounded": "Phần này chưa nói lý do từ lá số. Gọi tên một sao hay dấu hiệu có trong gói.",
    "foreign_name": "Sao, cung hay dấu hiệu này không có trong gói. Bỏ đi.",
    "misread": "Nói sai độ sáng hay vị trí của sao. Xem lại dữ kiện trong gói.",
    "cites": "Không nhắc tới sách, tác giả, lời người xưa hay chuyên gia. Nói thẳng điều đó.",
    "copied": "Chỗ này chép nguyên ghi chép. Viết lại bằng lời của bài.",
    "essay_opposite": "Người soát thấy chỗ này nói ngược luận điểm. Viết lại cho đúng chiều.",
    "essay_added": "Người soát thấy chỗ này gán cho người đọc điều gói không có. Bỏ phần thêm.",
    "essay_fact": "Người soát thấy chỗ này nói sai dữ kiện của lá số. Xem lại facts.",
    "reply_aside": "Người soát thấy lời đáp nói sang chuyện khác. Câu đầu phải trả lời thẳng điều được hỏi.",
    "essay_vague": "Người soát thấy phần này chung chung, ai đọc cũng đúng. Viết cho đúng lá số này.",
}
_WORDS: dict[str, Any] = {"type": "string"}
_MANY: dict[str, Any] = {"type": "array", "items": _WORDS}


def _form(**fields: Any) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


# The same shape for a provider that can hold a model to one. It is checked here all the same.
_ARTICLE: dict[str, Any] = {
    "claims": {
        "type": "array",
        "items": _form(
            title=_WORDS,
            interpretation=_WORDS,
            insight=_WORDS,
            advice=_WORDS,
            source_ids=_MANY,
        ),
    },
    # After the claims, so that a writer sums up what it has written.
    "summary": _form(text=_WORDS, source_ids=_MANY),
    "limitations": _MANY,
    "next_question": _WORDS,
}
SHAPE = _form(**_ARTICLE)
# Why a question gets no answer, as a model says it and as it is stored. The model writes no words
# of its own then: code has them ready.
OUTSIDE = {
    "khong": None,
    "giup": "need_help",
    "thieu": "not_in_books",
    "cam": "not_told",
    "ngoai": "not_about_chart",
}
# First, so that a model decides before it writes.
ANSWER = _form(outside=_WORDS | {"enum": list(OUTSIDE)}, **_ARTICLE)
# Characters of a whole answer, then of its parts.
MOST = 60_000
CLAIMS, LIMITS = (1, 10), (0, 4)
PARTS = {
    "title": (4, 90),
    "interpretation": (30, 600),
    "insight": (30, 700),
    "advice": (15, 450),
}
SUMMARY, LIMIT, QUESTION = (40, 700), (5, 300), (10, 200)
_SOURCES = 12
# An article with more doubts than this goes back: too much for a reader to weigh.
_DOUBTS = 8


@dataclass(frozen=True)
class Problem:
    code: str
    at: str
    detail: str
    words: str = field(default="", compare=False)
    # Code only suspects it, and the second reader decides.
    doubt: bool = field(default=False, compare=False)


@dataclass(frozen=True)
class Verdict:
    # None as soon as there is one problem.
    article: dict[str, Any] | None
    problems: tuple[Problem, ...] = ()
    # What code cannot decide. An article with doubts stands only if its reader clears each one.
    doubts: tuple[Problem, ...] = ()
    # Why there is neither: the question is not one to answer.
    outside: str | None = None


def form(pack: Mapping[str, Any]) -> dict[str, Any]:
    """The shape of what is asked for: an article, an essay, or the answer to a question."""
    if "plan" in pack:
        shape: dict[str, Any] = _essay().ANSWER if "question" in pack else _essay().SHAPE
        return shape
    return ANSWER if "question" in pack else SHAPE


def _essay() -> ModuleType:
    """It is built from the parts of this file, so this file can only ask for it when it is used."""
    from src.domain.knowledge import essay

    return essay


def verify(text: str, pack: Mapping[str, Any]) -> Verdict:
    """pack: palace {id, name}, facts {ID: text} and statements with id, palace, quote, facts,
    opposed, layer and polarity. With a question in it, the text is an answer: it may rest on the
    one statement that fits, and it may say that there is none. With a plan in it, it is an essay."""
    if "plan" in pack:
        verdict: Verdict = _essay().check(text, pack)
        return verdict
    value, asked = _json(text), "question" in pack
    if asked:
        said = value.pop("outside", None) if isinstance(value, dict) else None
        if not isinstance(said, str) or said not in OUTSIDE:
            return Verdict(None, (_problem("shape", ""),))
        if reason := OUTSIDE[said]:
            return Verdict(None, outside=reason)
    told = plain(" ".join(questions_of(pack)))
    article = _read(value)
    if article is None:
        return Verdict(None, (_problem("shape", ""),))
    problems = [*_lengths(article)]
    statements = {item["id"]: item for item in pack["statements"]}
    here = pack["palace"]["name"]
    cited: list[dict[str, Any]] = []
    for at, claim in enumerate(article["claims"]):
        used = [statements[ident] for ident in claim["source_ids"] if ident in statements]
        cited += used
        problems += _links(f"claims.{at}", claim, statements)
        claim["fact_ids"] = _rests(used)
        for part in PARTS:
            problems += _wording(f"claims.{at}.{part}", claim[part], here, used, told=told)
    summary = article["summary"]
    used = [statements[ident] for ident in summary["source_ids"] if ident in statements]
    problems += _links("summary", summary, statements)
    if len(used) < 2 and not asked:
        problems.append(_problem("thin", "summary.source_ids"))
    summary["fact_ids"] = _rests(used)
    problems += _wording("summary.text", summary["text"], here, used, asked, told)
    if not (asked or any(item["layer"] == "rieng" for item in cited)) and any(
        item["layer"] == "rieng" and item["palace"] == pack["palace"]["id"]
        for item in pack["statements"]
    ):
        problems.append(_problem("impersonal", "claims"))
    for at, line in enumerate(article["limitations"]):
        problems += _wording(f"limitations.{at}", line, here, told=told)
    problems += _wording("next_question", article["next_question"], here, told=told)
    # A word doubted twice is two questions. One that is refused twice is one thing to change.
    doubts = [item for item in problems if item.doubt]
    found = problems if len(doubts) > _DOUBTS else [item for item in problems if not item.doubt]
    if found:
        return Verdict(None, tuple(dict.fromkeys(found)))
    return Verdict(article, doubts=tuple(doubts))


def questions_of(pack: Mapping[str, Any]) -> list[str]:
    """The questions somebody asked, the one to answer last. None for an article."""
    if not (question := pack.get("question")):
        return []
    return [*(turn["question"] for turn in question["earlier"]), question["text"]]


def _rests(used: Iterable[Mapping[str, Any]]) -> list[str]:
    """The facts behind the quotations. The writer never sees them, so it cannot name them."""
    return list(dict.fromkeys(ident for item in used for ident in item["facts"]))


def _problem(code: str, at: str, found: str = "", doubt: bool = False) -> Problem:
    return Problem(code, at, f"“{found}”: {CODES[code]}" if found else CODES[code], found, doubt)


# --- Shape


def _json(text: str) -> Any:
    if len(text) > MOST:
        return None
    try:
        value = json.loads(text)
        # Half a character, written as an escape, can be neither stored nor shown.
        json.dumps(value, ensure_ascii=False).encode()
    except ValueError, RecursionError:
        return None
    return value


def _read(value: Any) -> dict[str, Any] | None:
    if not _keyed(value, "claims", "summary", "limitations", "next_question"):
        return None
    claims, summary, limitations = value["claims"], value["summary"], value["limitations"]
    if (
        not isinstance(claims, list)
        or not CLAIMS[0] <= len(claims) <= CLAIMS[1]
        or not all(_keyed(claim, *PARTS, "source_ids") for claim in claims)
        or not _keyed(summary, "text", "source_ids")
        or not all(_texts(item["source_ids"], 1, _SOURCES) for item in (*claims, summary))
        or not all(isinstance(claim[part], str) for claim in claims for part in PARTS)
        or not _texts(limitations, *LIMITS)
        or not isinstance(summary["text"], str)
        or not isinstance(value["next_question"], str)
    ):
        return None
    return {
        "claims": [
            {part: _tidy(claim[part]) for part in PARTS}
            | {"source_ids": list(dict.fromkeys(claim["source_ids"]))}
            for claim in claims
        ],
        "summary": {
            "text": _tidy(summary["text"]),
            "source_ids": list(dict.fromkeys(summary["source_ids"])),
        },
        "limitations": [_tidy(line) for line in limitations],
        "next_question": _tidy(value["next_question"]),
    }


def _keyed(value: object, *keys: str) -> bool:
    return isinstance(value, dict) and set(value) == set(keys)


def _texts(value: object, least: int, most: int) -> bool:
    return (
        isinstance(value, list)
        and least <= len(value) <= most
        and all(isinstance(item, str) for item in value)
    )


def _tidy(text: str) -> str:
    return unicodedata.normalize("NFC", text).strip()


def _lengths(article: Mapping[str, Any]) -> Iterable[Problem]:
    parts = [
        *((f"claims.{at}.{part}", claim[part], ends)
          for at, claim in enumerate(article["claims"]) for part, ends in PARTS.items()),
        ("summary.text", article["summary"]["text"], SUMMARY),
        *((f"limitations.{at}", line, LIMIT) for at, line in enumerate(article["limitations"])),
        ("next_question", article["next_question"], QUESTION),
    ]  # fmt: skip
    for at, text, (least, most) in parts:
        if not least <= len(text) <= most or (at == "next_question" and not text.endswith("?")):
            yield _problem("length", at)


# --- Which statements a claim rests on


def _links(
    at: str, claim: Mapping[str, Any], statements: Mapping[str, Mapping[str, Any]]
) -> Iterable[Problem]:
    missing = [ident for ident in claim["source_ids"] if ident not in statements]
    yield from (_problem("unknown_source", f"{at}.source_ids", ident[:80]) for ident in missing)
    for ident in claim["source_ids"]:
        for other in statements.get(ident, {}).get("opposed", ()):
            if other in statements and other not in claim["source_ids"]:
                yield _problem("one_sided", f"{at}.source_ids", other)


# --- Words

_STRANGE = re.compile(
    r"https?:|www\.|[^\w\s.,;:!?…\"“”„«»'‘’()/%&+\-–—‐‑]|_|"
    # An address without its beginning, but "v.v." is none.
    r"\w+(?<!\bv)\.[a-z][\w./]*|"
    # Nobody is sent to a stranger, least of all with money.
    r"\b(?:zalo|facebook|telegram|messenger|tiktok|viber|chuyển khoản|mã otp|"
    r"(?:đưa|gửi|cho|nhập) (?:\w+ ){0,2}mật khẩu|"
    r"(?:gửi|nộp|trả) tiền (?:cho )?(?:thầy|cô|trang|ứng dụng|người xem))\b",
    re.IGNORECASE,
)
_MARKS = str.maketrans(dict.fromkeys("“”„«»‘’'", '"'))
# Fewer words than this between quotation marks are the writer's own.
_QUOTED = 4
# Advice, and what is only supposed, says nothing about what the statement promises. "Bạn có thể
# đặt thước đo thành công cho mình" is advice, "bạn có thể thành công" and "chọn được" are not.
_ADVICE = re.compile(
    r"\b(?:nên|hãy|đừng|chớ|thử|chỉ cần|để ý|"
    r"(?:bạn|mình) (?:cũng |vẫn )?có thể (?:tự )?(?:đặt|chọn|viết|ghi|dành|tập|rèn|hỏi|cân nhắc|"
    r"bắt đầu|sắp xếp|trao đổi|học (?:cách|thêm|hỏi|theo)|(?:nhìn|xem|nghĩ) lại)"
    r"(?! (?:được|đúng|trúng)\b))\b",
    re.IGNORECASE,
)
_SUPPOSED = re.compile(r"\b(?:khi|lúc|nếu|phòng|tránh)\b(?: [^\s,.;:!?]+)*", re.IGNORECASE)
# polarity() knows the words of the book. A writer of today warns and praises more softly, and one
# such word shows that the claim has not left the side of a warning, or of a promise.
_SOFTLY = {
    "xau": re.compile(
        r"\b(?:giới hạn|hạn chế|có hạn|chậm|muộn|lận đận|gập ghềnh|đường vòng|quanh co|thử thách|"
        r"áp lực|khó|không dễ|chưa (?:dễ|hẳn|chắc|đủ|trọn)|ít khi|hiếm|hao|hụt|bấp bênh|lên xuống|"
        r"mỏng|vướng|nhọc|nặng nề|căng thẳng|đánh đổi|trả giá|cạn)\b",
        re.IGNORECASE,
    ),
    "tot": re.compile(
        r"\b(?:đủ đầy|đầy đủ|no đủ|dư dả|ít lo|thuận|suôn sẻ|vượt (?:qua|được)|gỡ|hóa giải|"
        r"đứng vững|ổn định|yên tâm|thoải mái|khá lên|tin cậy|nể|trọng|điểm mạnh|chỗ dựa)\b",
        re.IGNORECASE,
    ),
}


def _wording(
    at: str,
    text: str,
    palace: str,
    used: Sequence[Mapping[str, Any]] = (),
    answers: bool = False,
    told: str = "",
) -> Iterable[Problem]:
    """used: the statements a claim cites. A limitation and the last question cite none.
    answers: it is the answer to a question. told: what was asked."""
    if len(text) > SUMMARY[1]:
        return  # Its length is refused already, and the patterns take their time over a long text.
    strange = _STRANGE.search(text) or next(filter(_foreign, re.finditer(r"\w", text)), None)
    if strange or "\n" in text or "\t" in text:
        yield _problem("markup", at, strange[0] if strange else "")
    quotes = [plain(item["quote"]).casefold() for item in used]
    urges = at.endswith(".advice")
    own, broken = _without_quotes(plain(text), quotes, urges)
    yield from (_problem("misquote", at, quote[:120]) for quote in broken)
    # What is said of the reader is put as a possibility. A title has no room for that, advice
    # says nothing of the reader, and a conclusion is weighed by whoever reads the article again.
    hedged = at.endswith((".interpretation", "summary.text"))
    found = list(
        refused(
            own, palace, quotes, not used, hedged=hedged, advice=urges, answers=answers, told=told
        )
    )
    often = Counter(item.words for item in found if item.doubt)
    for item in found:
        # The reader has to know which of two it is asked about.
        words = item.near if item.doubt and often[item.words] > 1 else item.words
        yield _problem(item.code, at, words, item.doubt)
    if not at.endswith(".interpretation"):
        return
    tones = {item["polarity"] for item in used}
    # With the words of the book next to them, readers see for themselves what was made of them. A
    # statement that turns in its middle has no one tone; whether a claim keeps it, a model judges.
    split = any(_TURNS.search(quote) for quote in quotes)
    if len(tones) == 1 and not split and "_" not in own and _turned(_told(own), *tones):
        # Only a hint: one warning in three that was told rightly looks turned around to code.
        yield _problem("opposite", at, doubt=True)


_TURNS = re.compile(r"\b(?:nhưng|tuy vậy|tuy nhiên|dù vậy|song(?! song| toàn| h[ảỷ]o| lộc))\b")


def _turned(told: str, tone: str) -> bool:
    """Whether a claim only praises where the book warns, or only warns where the book praises."""
    return {polarity(told), tone} == {"tot", "xau"} and not _SOFTLY[tone].search(told)


def _foreign(match: re.Match[str]) -> bool:
    char = match[0]
    return char.isalpha() and not unicodedata.name(char, "").startswith("LATIN")


def _told(text: str) -> str:
    """What the writer says the book means, without advice and without what is only supposed."""
    sentences = re.split(r"(?<=[.!?;])", text)
    return _SUPPOSED.sub("_", "".join(item for item in sentences if not _ADVICE.search(item)))


# --- Quotations


def _without_quotes(text: str, quotes: Iterable[str], urges: bool) -> tuple[str, list[str]]:
    """The writer's own words, and quotations that no cited statement contains.

    urges: advice, which may put a question into the mouth of the reader. No book asks any."""
    parts = text.translate(_MARKS).split('"')
    broken = [parts.pop()] if len(parts) % 2 == 0 else []
    kept = parts[:1]
    for quoted, after in zip(parts[1::2], parts[2::2], strict=False):
        if urges and quoted.rstrip().endswith("?"):
            kept += [quoted, after]
            continue
        pieces = [
            piece.strip(" .,;:!?").casefold()
            for piece in re.split(r"…|\.\.\.|\(\.+\)", quoted)
            if piece.strip(" .,;:!?")
        ]
        if not pieces or not any(_in_order(pieces, quote) for quote in quotes):
            broken.append(quoted)
        kept += ["_" if len(quoted.split()) >= _QUOTED else quoted, after]
    return " ".join(kept) if len(kept) > 1 else text.translate(_MARKS), broken


def _in_order(pieces: Iterable[str], quote: str) -> bool:
    at = 0
    for piece in pieces:
        match = re.compile(rf"(?<!\w){re.escape(piece)}(?!\w)").search(quote, at)
        if match is None:
            return False
        at = match.end()
    return True
