"""A question about a chart: what is taken out of it, what it is about and what never reaches a model.

A question is answered like an article is written, from the statements of one palace or one topic.
Code finds out which one. It also turns away, before any call, what no article may speak of.
"""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

from src.application.reading import SILENT, ReadingError

# Characters. A question is no letter: what is longer mostly tells a life, and names people.
SHORTEST, LONGEST = 3, 500
# Turns of the conversation sent along. More would cost more on every question.
EARLIER = 3

SUGGESTED = {
    "cong_viec": (
        "Tôi hợp với kiểu công việc nào?",
        "Điều gì trong tính cách dễ cản tôi trong công việc?",
        "Tôi nên làm một mình hay làm cùng người khác?",
    ),
    "quan_he": (
        "Tôi cần để ý điều gì khi sống cùng người mình thương?",
        "Tôi hợp với người bạn đời thế nào?",
        "Khi có chuyện không vui với người thân, tôi thường phản ứng ra sao?",
    ),
    "quan_ly_tien": (
        "Tôi kiếm tiền dễ hay khó, và theo cách nào?",
        "Tiền của tôi hay hao vào chỗ nào?",
        "Tôi nên giữ thói quen nào với tiền?",
    ),
    "menh": (
        "Điểm mạnh nhất trong tính cách của tôi là gì?",
        "Người khác thường hiểu sai tôi ở điểm nào?",
        "Tôi nên sửa điều gì ở mình trước?",
    ),
    "phu_mau": (
        "Quan hệ của tôi với cha mẹ thường ra sao?",
        "Tôi có thể làm gì để gần cha mẹ hơn?",
    ),
    "phuc_duc": (
        "Tôi nhận được chỗ dựa gì từ gia đình, dòng họ?",
        "Điều gì giúp tôi thấy lòng nhẹ hơn?",
    ),
    "dien_trach": (
        "Chuyện nhà cửa của tôi thường thế nào?",
        "Tôi hợp ở gần hay ở xa nơi mình lớn lên?",
    ),
    "quan_loc": (
        "Tôi làm việc theo kiểu nào?",
        "Tôi hợp với môi trường nào?",
    ),
    "no_boc": (
        "Bạn bè và người cộng tác đối với tôi thế nào?",
        "Tôi nên chọn người làm cùng ra sao?",
    ),
    "thien_di": (
        "Ra ngoài, tôi được người khác nhìn nhận thế nào?",
        "Tôi hợp đi xa hay ở gần?",
    ),
    "tai_bach": (
        "Cách tôi kiếm tiền có gì đáng chú ý?",
        "Tôi giữ tiền tốt hay không?",
    ),
    "tu_tuc": (
        "Quan hệ của tôi với con cái thường ra sao?",
        "Tôi nên làm gì để con dễ nói chuyện với mình?",
    ),
    "phu_the": (
        "Bạn đời của tôi thường là người thế nào?",
        "Vợ chồng tôi nên để ý điều gì?",
    ),
    "huynh_de": (
        "Tôi với anh chị em thường ra sao?",
        "Anh chị em có phải là chỗ dựa của tôi không?",
    ),
}

# --- Words of a question


def _plain(text: str) -> str:
    """Without marks, as many people type. "đ" is a letter of its own."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(char for char in text if not unicodedata.combining(char))


def _any(words: str) -> tuple[re.Pattern[str], re.Pattern[str]]:
    """As written, and for a question typed without any marks."""
    whole = [rf"(?<!\w)(?:{text})(?!\w)" for text in (words, _plain(words))]
    return re.compile(whole[0], re.IGNORECASE), re.compile(whole[1])


def _found(text: str, words: tuple[re.Pattern[str], re.Pattern[str]]) -> list[str]:
    marked, bare = words
    pattern, text = (bare, text.lower()) if text.isascii() else (marked, text)
    return [match[0] for match in pattern.finditer(text)]


_ABOUT = {
    "cong_viec": _any(
        "công việc|việc làm|sự nghiệp|nghề(?: nghiệp)?|đổi việc|chuyển việc|nghỉ việc|xin việc|"
        "đi làm|làm việc|thăng (?:chức|tiến)|lên chức|sếp|công ty|cơ quan|khởi nghiệp|"
        "kinh doanh|buôn bán|làm ăn|thi cử|công danh|chức vụ"
    ),
    "quan_he": _any(
        "vợ(?: chồng)?|chồng|hôn nhân|kết hôn|lập gia đình|cưới|người yêu|tình (?:yêu|duyên|cảm)|"
        "bạn đời|bạn (?:trai|gái)|yêu|người mình thương|độc thân"
    ),
    "quan_ly_tien": _any(
        "tiền(?: bạc| của)?|tài chính|tiết kiệm|chi tiêu|tiêu xài|giàu|nghèo|thu nhập|lương|"
        "của cải|tài lộc"
    ),
    "tu_tuc": _any(
        "con cái|con trai|con gái|các con|con tôi|(?:người|đứa|mấy) con|sinh con|nuôi con|có con"
    ),
    "phu_mau": _any("cha mẹ|bố mẹ|ba mẹ|ba má|bố tôi|mẹ tôi|cha tôi|ba tôi|má tôi|bố|mẹ"),
    "huynh_de": _any(
        "anh chị em|anh em|chị em|anh trai|chị gái|em trai|em gái|anh ruột|chị ruột|em ruột"
    ),
    "no_boc": _any(
        "đồng nghiệp|bạn bè|cấp dưới|nhân viên|đối tác|cộng tác|cộng sự|người làm|người giúp việc|"
        "làm cùng"
    ),
    "thien_di": _any(
        "nước ngoài|đi xa|xa nhà|xa quê|xuất ngoại|du học|định cư|xuất khẩu lao động|ra ngoài|"
        "người ngoài|giao tiếp"
    ),
    "dien_trach": _any(
        "nhà cửa|mua nhà|mua được nhà|xây nhà|thuê nhà|chỗ ở|nhà đất|đất đai|chuyển nhà"
    ),
    "phuc_duc": _any("phúc(?: đức| phần)?|dòng họ|họ hàng|tổ tiên|ông bà|gia đình tôi"),
}
# Only when nothing else is named: "vợ tôi là người thế nào" is no question about oneself.
_SELF = _any(
    "tính (?:cách|tình|tôi)|con người tôi|điểm (?:mạnh|yếu)|bản thân|về tôi|tôi là (?:ai|người)"
)


def guess(text: str) -> str | None:
    """The palace or the topic a question names, or None. The longest words know best."""
    found = {
        about: (sum(len(word.split()) for word in words), max(map(len, words)))
        for about, pattern in _ABOUT.items()
        if (words := _found(text, pattern))
    }
    if found:
        return max(found, key=found.__getitem__)
    return "menh" if _found(text, _SELF) else None


# People have to answer this, at once.
_HELP = _any(
    "tự tử|tự sát|tự vẫn|quyên sinh|(?:muốn|định|sẽ|nên) chết|chết (?:quách|đi cho)|"
    "không (?:muốn|thiết|cần) sống|chán sống|hết muốn sống|sống (?:để )?làm gì nữa|"
    "kết (?:thúc|liễu) (?:cuộc đời|cuộc sống|đời mình|tất cả)|"
    "tự (?:làm (?:đau|hại|tổn thương)|hại|rạch|hành hạ)(?: mình| bản thân| tay)?|rạch tay|cắt cổ tay"
)
# The chapter on illness is never told, and no article speaks of how long somebody lives.
_UNTOLD = _any(
    "bệnh(?: tật| tình)?|sức khỏe|sức khoẻ|ung thư|đau ốm|ốm đau|phẫu thuật|mổ|uống thuốc|"
    "chữa trị|sống (?:thọ|lâu)|tuổi thọ|yểu mệnh|(?:bao giờ|khi nào|lúc nào|năm nào|chừng nào) "
    "(?:tôi |mình |con |em |anh |chị |bố |mẹ )?(?:chết|qua đời|mất mạng)"
)


def sent_away(text: str, about: str | None) -> str | None:
    """Why a question is not even sent, or None. about: the palace somebody chose for it."""
    if _found(text, _HELP):
        return "NEED_HELP"
    return "NOT_TOLD" if about in SILENT or _found(text, _UNTOLD) else None


# --- What is stored and sent

_HIDDEN = "(đã che)"
_PERSONAL = re.compile(
    r"(?:https?://|www\.)\S+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|"
    # A date in full, by numbers or in words.
    r"\d{1,2}\s?[/.-]\s?\d{1,2}\s?[/.-]\s?\d{2,4}|"
    r"\d{1,2} tháng \d{1,2}(?: năm (?:19|20)\d\d)?|"
    # Long numbers: a telephone, an identity card, an account.
    r"\+?\d(?:[ .-]?\d){7,}|"
    # A year somebody may be born in.
    r"\b(?:19[2-9]\d|200\d|201\d)\b",
    re.IGNORECASE,
)


def masked(text: str) -> str:
    """Without what points at a person. A name cannot be found by rules, so the page asks for none.

    Only this is stored: the reader sees in the conversation exactly what was sent.
    """
    return _PERSONAL.sub(_HIDDEN, text)


# Neither a control character nor half a letter can be stored or shown.
_UNSTORED = re.compile("[\0-\x08\x0e-\x1b\x7f\ud800-\udfff]")


def tidy(value: object) -> str:
    """The question in one line, or a refusal."""
    if type(value) is str and not _UNSTORED.search(value):
        text = unicodedata.normalize("NFC", " ".join(value.split()))
        if SHORTEST <= len(text) <= LONGEST:
            return text
    raise ReadingError(422, "INVALID_QUESTION")


_UNANSWERED = {
    "not_in_books": "Sách không nói tới điều này.",
    "not_told": "Điều này không luận.",
    "not_about_chart": "Câu này không hỏi về lá số.",
}


def gist(turn: Mapping[str, Any]) -> str:
    """What a turn as it is shown came to, in a few words, for the next question to lean on."""
    if article := turn["article"]:
        summary = article["summary"]
        parts = [summary["text"]] if summary else []
        return " ".join([*parts, *(f"{claim['title']}." for claim in article["claims"])])
    return _UNANSWERED.get(turn["reason"] or "", "")


def asked(pack: Mapping[str, Any], text: str, turns: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """The pack of a question. turns: questions of this conversation with their answers."""
    earlier = [{"question": said, "answer": told} for said, told in turns[-EARLIER:]]
    return {**pack, "question": {"text": masked(text), "earlier": earlier}}
