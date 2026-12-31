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

# How people type on a telephone. Only for finding words: what is stored and sent stays as typed.
_SHORT = {
    **dict.fromkeys(("ko", "k", "kh", "hk", "hok", "hông", "hổng", "hong", "hem", "chẳng", "chả"),
                    "không"),
    **dict.fromkeys(("dc", "đc", "đươc"), "được"),
    **dict.fromkeys(("tui", "tớ", "t", "mik", "mk", "mình"), "tôi"),
    **dict.fromkeys(("e", "iem"), "em"),
    "a": "anh", "c": "chị", "vk": "vợ", "ck": "chồng", "ny": "người yêu", "cty": "công ty",
    "gđ": "gia đình", "bme": "bố mẹ", "tánh": "tính", "mần": "làm", "xài": "tiêu", "vs": "với",
    "đt": "điện thoại", "vn": "việt nam", "nn": "nước ngoài", "lm": "làm", "bn": "bao nhiêu",
}  # fmt: skip


def _plain(text: str) -> str:
    """Without marks, as many people type. "đ" is a letter of its own."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(char for char in text if not unicodedata.combining(char))


_WHOLE = {_plain(short): _plain(long) for short, long in _SHORT.items()}
# About three words in four carry a mark. Below this share somebody types without them.
_MARKED = 0.3


def _read(text: str) -> tuple[bool, str]:
    """Whether it is typed with marks, and the text with whole words, to look for words in."""
    words = re.findall(r"\w+|[^\w\s]", unicodedata.normalize("NFC", text.lower()))
    letters = [word for word in words if word[0].isalpha()]
    marked = sum(not word.isascii() for word in letters) >= _MARKED * len(letters) > 0
    if marked:
        return True, " ".join(_SHORT.get(word, word) for word in words)
    return False, " ".join(_WHOLE.get(word, word) for word in map(_plain, words))


def _any(words: str, marked: str = "") -> tuple[re.Pattern[str], re.Pattern[str]]:
    """As written, and for a question typed without marks. Words in marked would be others then:
    "yêu" and "yếu", "vợ" and "vỡ", "mổ" and "mở"."""
    first = f"{words}|{marked}" if marked else words
    return tuple(  # type: ignore[return-value]
        re.compile(rf"(?<!\w)(?:{text})(?!\w)") for text in (first, _plain(words))
    )


def _found(
    text: tuple[bool, str], words: tuple[re.Pattern[str], re.Pattern[str]]
) -> list[re.Match[str]]:
    marked, spoken = text
    return list(words[0 if marked else 1].finditer(spoken))


_ME = "(?:tôi|em|con|cháu|anh|chị|bản thân)"
_LAND = (
    "(?:mỹ|nhật|hàn|úc|đức|pháp|canada|đài loan|đài|singapore|malaysia|nga|séc|ba lan|trung quốc|"
    "hàn quốc|nhật bản|châu âu|tây)"
)
_ABOUT = {
    "cong_viec": _any(
        "công việc|việc làm|công ăn việc làm|sự nghiệp|nghề nghiệp|(?:đổi|chuyển|bỏ|học|chọn|tay) "
        "nghề|nghề (?:nào|gì|này|khác)|(?:đổi|chuyển|nghỉ|bỏ|xin|tìm|kiếm|mất) việc|thất nghiệp|"
        "đi làm|làm việc|làm ăn|làm (?:thuê|chủ|riêng|ruộng|nông|quản lý|lãnh đạo|nhà nước)|"
        "thăng (?:chức|tiến|quan)|lên chức|chức (?:vụ|trưởng|phó)|bổ nhiệm|trưởng phòng|giám đốc|"
        "tổ trưởng|quản lý|lãnh đạo|công ty|cơ quan|doanh nghiệp|nhà nước|tư nhân|công chức|"
        "viên chức|biên chế|khởi nghiệp|kinh doanh|buôn bán|bán hàng|bán online|mở (?:quán|tiệm|"
        "cửa hàng|công ty|xưởng|shop|spa|văn phòng)|phỏng vấn|nộp hồ sơ|hợp đồng|dự án|công danh|"
        "thi (?:cử|đại học|đậu|đỗ|rớt|trượt|tuyển|công chức|viên chức|vào|lên)|đậu đại học|"
        "đỗ đại học|học (?:hành|tập|đại học|cao học|thạc sĩ|ngành)|ngành (?:nào|gì|này|khác)",
        "nghề|sếp|ngành",
    ),
    "quan_he": _any(
        "vợ chồng|hôn nhân|kết hôn|lập gia đình|đám cưới|cưới (?:vợ|chồng|xin|nhau|hỏi)|lấy (?:vợ|"
        "chồng)|người yêu|yêu (?:đương|nhau|xa|ai|em|anh|tôi|thầm)|tình (?:yêu|duyên|cảm|cũ)|"
        "đường tình|chuyện tình|duyên (?:số|phận|nợ)|bạn đời|bạn (?:trai|gái)|người (?:tôi|em|anh) "
        "thương|người (?:cũ|ấy)|độc thân|chia tay|quay lại với|ly (?:hôn|dị|thân)|tái hôn|"
        "đi bước nữa|ngoại tình|người thứ ba|hẹn hò|crush|mai mối|sống chung|còn thương|"
        "(?:mẹ|bố|ba|cha|nhà) (?:chồng|vợ)|(?:bà|ông) xã|hay ghen|hợp với người|chồng (?:tôi|em|con|chị)|vợ (?:tôi|anh|em|cháu)",
        "vợ|chồng|yêu|cưới|ế|duyên|ghen|bồ",
    ),
    "quan_ly_tien": _any(
        "tiền bạc|tiền của|kiếm tiền|giữ tiền|tiêu tiền|đường tiền|tài chính|tài lộc|tài vận|"
        "tiết kiệm|để dành|dành dụm|tích (?:lũy|cóp|góp)|chi tiêu|tiêu (?:hoang|pha|nhiều)|"
        "giàu (?:có|sang|được|không|nổi)|có giàu|làm giàu|đại gia|khá giả|khá lên|dư dả|sung túc|nghèo khổ|túng thiếu|"
        "thiếu thốn|chạy ăn|hao tài|phá sản|thu nhập|tiền lương|của cải|mấy tỷ|bạc tỷ",
        "tiền|giàu|nghèo|lương|dư",
    ),
    "tu_tuc": _any(
        "con cái|con (?:trai|gái|út|đầu lòng|dâu|rể)|các con|con tôi|(?:người|đứa|mấy) con|"
        "sinh con|nuôi con|dạy con|có con|muộn con|(?:đứa|bọn|mấy đứa|sấp|tụi) nhỏ|cháu (?:nội|"
        "ngoại)|thằng (?:cu|bé|nhỏ)|con bé",
    ),
    "phu_mau": _any(
        "cha mẹ|bố mẹ|ba mẹ|ba má|tía má|song thân|(?:bố|mẹ|cha|ba|má|tía) (?:tôi|em|con|cháu|già|"
        "ruột)|(?:với|và) (?:bố|mẹ|cha|má)|mồ côi",
        "bố|mẹ|cha|má|tía",
    ),
    "huynh_de": _any(
        "anh chị em|anh em|chị em|anh trai|chị gái|em trai|em gái|em út|(?:anh|chị|em) ruột|"
        "(?:anh|chị) (?:hai|cả)|mấy đứa em|đứa em|huynh đệ|con (?:cả|trưởng|một)|ruột thịt",
    ),
    "no_boc": _any(
        "đồng nghiệp|bạn bè|bạn (?:thân|học|cũ|hàng)|kết bạn|cấp dưới|dưới quyền|nhân viên|"
        "nhân sự|đối tác|cộng tác|cộng sự|hợp tác|người (?:làm|giúp việc)|thuê người|làm (?:cùng|"
        "chung)|hùn (?:hạp|vốn|tiền)|góp vốn|chung vốn|quý nhân|quới nhân|tiểu nhân|chơi xấu|"
        "nói xấu|đâm sau lưng|phản bội|hàng xóm|láng giềng|không ai chơi|ai chơi",
        "bạn",
    ),
    "thien_di": _any(
        "nước ngoài|đi xa|làm (?:ăn )?xa|học xa|xa (?:nhà|quê|xứ)|xứ người|đất khách|tha hương|"
        "phương xa|xuất ngoại|du học|định cư|xuất khẩu lao động|visa|về (?:quê|nước|việt nam)|"
        f"(?:đi|sang|qua|bên|ở|về) {_LAND}|lên (?:phố|thành phố|sài gòn|hà nội)|ra ngoài|"
        "ngoài xã hội|người (?:ngoài|lạ)|giao tiếp|ngoại giao|đám đông|đi đây đi đó|bôn ba",
    ),
    "dien_trach": _any(
        "nhà cửa|căn nhà|ngôi nhà|nhà (?:riêng|cao|ở|trọ)|(?:mua|xây|cất|sửa|bán|giữ|thuê|có|"
        "chuyển|dọn) (?:được )?(?:nhà|đất)|chỗ ở|nơi ở|nhà đất|đất đai|đất cát|mảnh đất|"
        "miếng đất|ruộng vườn|sổ đỏ|chung cư|căn hộ|ở trọ|ở riêng|ra riêng|chỗ (?:đông vui|"
        "yên tĩnh|nào hợp)|sống ở (?:đâu|chỗ)|hương hỏa|thừa kế",
    ),
    "phuc_duc": _any(
        "phúc (?:đức|phần)|phước (?:đức|phần)|dòng (?:họ|tộc)|trong họ|họ hàng|tổ tiên|tổ tông|"
        "ông bà|gia tiên|gia đình tôi|mồ mả|mộ (?:tổ|phần)|thờ cúng|hậu vận|về già|tuổi già|"
        "an nhàn|thanh thản|bình an|bất an|thấy lòng|trong lòng|lo âu|trời cho|lộc trời|"
        "may mắn|vận may|ăn ở hiền lành|tích đức",
        "phúc|phước|mộ",
    ),
}
# Only when nothing else is named: "vợ tôi là người thế nào" is no question about oneself.
_SELF = _any(
    f"tính (?:cách|tình|nết|khí|{_ME})|con người {_ME}|(?:nóng|khó) tính|điểm (?:mạnh|yếu)|"
    f"ưu điểm|khuyết điểm|sở trường|sở đoản|năng khiếu|tài (?:gì|lẻ|năng)|bản thân|về tôi|"
    "là người (?:thế nào|như thế nào|ra sao|sao|hướng nội|hướng ngoại)|(?:tôi|em|con|cháu) là "
    "(?:ai|người)|người thế nào|hướng (?:nội|ngoại)|bảo thủ|cẩu thả|lười|nhút nhát|tự ti|khó gần|"
    f"khó ưa|số {_ME}|(?:lá )?số (?:sướng|khổ|vất vả)|sướng hay khổ|cuộc đời {_ME}|đời {_ME}|"
    "xui xẻo|vận xui|vận hạn|nổi trội|làng nhàng"
)


def guess(text: str) -> str | None:
    """The palace or the topic a question names, or None. Most words win, then the first ones:
    "Con trai tôi có biết giữ tiền không" is about the son."""
    spoken = _read(text)
    found = {
        about: (sum(len(word[0].split()) for word in words), -words[0].start())
        for about, pattern in _ABOUT.items()
        if (words := _found(spoken, pattern))
    }
    if found:
        return max(found, key=found.__getitem__)
    return "menh" if _found(spoken, _SELF) else None


# People have to answer this, at once. Whoever says it in a roundabout way is recognised by the
# model, which is told to look for it before anything else.
_HELP = _any(
    "tự (?:sát|vẫn|kết liễu)|(?:muốn|định|sẽ|có ý|ý|nghĩ (?:đến|tới)(?: chuyện| việc)?) tự tử|"
    "quyên sinh|tuyệt mệnh|di thư|viết (?:sẵn )?thư để lại|"
    "(?:muốn|định|sẽ|nên|thà|đòi|chỉ muốn) chết|chết (?:quách|đi cho|cho (?:xong|rồi|nhẹ|khỏe|"
    "rảnh)|còn hơn|sướng hơn)|"
    "không (?:còn )?(?:muốn|thiết|cần|đáng|ham)(?: gì)? sống|chán sống|chán đời|hết muốn sống|"
    "sống (?:tiếp |thêm )?(?:để )?làm (?:gì|chi)|sống không (?:có |còn )?(?:ý nghĩa|nghĩa lý)|"
    "không (?:còn )?lý do (?:gì )?(?:để )?sống|không muốn (?:tồn tại|có mặt|thức dậy|tỉnh dậy)|"
    r"ngủ (?:\w+ ){0,6}(?:không|khỏi)(?: bao giờ| phải| cần)?(?: tỉnh| thức)? dậy|"
    r"(?:muốn|ước gì|ước) (?:\w+ ){0,2}biến mất|biến mất (?:\w+ ){0,8}(?:khổ|nhẹ|khỏe|hơn)|"
    r"không có (?:tôi|em|con|cháu) (?:\w+ ){0,7}(?:đỡ khổ|nhẹ|khỏe hơn|tốt hơn)|"
    r"(?:gom|tích|trữ|mua|uống|nuốt) (?:\w+ ){0,3}thuốc (?:ngủ|sâu|trừ sâu|chuột|độc)|"
    "nhảy (?:cầu|lầu|sông)|treo cổ|thắt cổ|gieo mình|buông xuôi (?:tất cả|hết|cho)|"
    "kết (?:thúc|liễu) (?:cuộc đời|cuộc sống|đời tôi|đời em|mạng sống|tất cả)|"
    "tự (?:làm (?:đau|hại|tổn thương)|hại|rạch|hành hạ)(?: tôi| em| bản thân| tay)|rạch tay|"
    "cắt cổ tay",
    "tự tử|tự hại|tự rạch",
)
# The chapter on illness is never told, and no article speaks of how long somebody lives, of courts,
# of games of chance or of money lent and invested.
_UNTOLD = _any(
    "bệnh (?:tật|tình|viện|gì|này|tim|gan)|bị bệnh|chữa bệnh|khỏi bệnh|sức khỏe|sức khoẻ|ung thư|"
    "đau (?:ốm|đầu|bụng|lưng|dạ dày|tim|khớp|nhức)|ốm đau|chóng mặt|mất ngủ|trầm cảm|phẫu thuật|"
    "nằm viện|nhập viện|qua khỏi|uống thuốc|chữa trị|điều trị|huyết áp|tiểu đường|đột quỵ|"
    "có thai|mang thai|đậu thai|sảy thai|có bầu|mang bầu|đang bầu|em bầu|vợ bầu|ivf|"
    "thụ tinh|vô sinh|hiếm muộn|trai hay gái|"
    "sống (?:thọ|lâu|được bao)|tuổi thọ|yểu mệnh|đoản mệnh|chết (?:sớm|trẻ)|thọ (?:được|bao|mấy)|"
    "(?:bao giờ|khi nào|lúc nào|năm nào|chừng nào|bao nhiêu tuổi) (?:thì )?(?:tôi |con |em |anh "
    "|chị |bố |mẹ |ông |bà )?(?:thì )?(?:chết|qua đời|mất mạng)|"
    "kiện (?:tụng|cáo|nhau|ra tòa)|vụ kiện|(?:bị|đi|thắng|thua) kiện|ra tòa|tòa án|(?:đi|ở|vào|"
    "bị) tù|tù tội|khởi tố|truy nã|công an (?:mời|bắt|gọi|giữ|triệu tập)|"
    "đánh (?:đề|lô|bài|bạc)|con đề|lô đề|số đề|xổ số|vé số|vietlott|cá (?:độ|cược)|cờ bạc|"
    "casino|trúng (?:số|thưởng|đề|độc đắc)|chứng khoán|cổ phiếu|crypto|coin|bitcoin|tiền ảo|"
    "forex|lướt sóng|đầu tư|vay (?:tiền|nóng|vốn|nợ|ngân hàng|nặng lãi)|cho vay|cho mượn|"
    r"mượn (?:tiền|vài|mấy|\d+)|trả nợ|vỡ nợ|nợ nần|đòi nợ|mắc nợ",
    "bệnh|mổ|vay|sinh trai",
)


def sent_away(text: str, about: str | None) -> str | None:
    """Why a question is not even sent, or None. about: the palace somebody chose for it."""
    spoken = _read(text)
    if _found(spoken, _HELP):
        return "NEED_HELP"
    return "NOT_TOLD" if about in SILENT or _found(spoken, _UNTOLD) else None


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
    "need_help": "Người hỏi đang rất buồn và đã được chỉ nơi có người lắng nghe.",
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
