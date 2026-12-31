"""Word lists that describe a statement: does it praise or warn, and does it need care.

These are plain word lists, not understanding. A statement without a clear direction says so, and
is then never used to claim that two books disagree.
"""

import re

from src.domain.knowledge.names import SHORT

_GOOD = (
    "phú quý|giàu|sung túc|sung sướng|hiển đạt|hiển hách|vinh hiển|quý hiển|công danh sớm đạt|"
    "hoạnh đạt|hoạnh phát|phát đạt|phát tài|thịnh vượng|sống lâu|tăng thọ|hưởng phúc|phúc thọ|"
    "thông minh|tài giỏi|biệt tài|nhân hậu|lương thiện|toại lòng|toại ý|như ý|xứng ý|dồi dào|"
    "chồng chất|dễ kiếm tiền|dễ dàng|bền vững|được nhiều người|nâng đỡ|may mắn|an nhàn|yên thân|"
    "no cơm ấm áo|gia tăng|thắng lợi|uy quyền|oai phong|danh tiếng|danh giá|thành công|rực rỡ|"
    "triệu phú|anh hùng|sự nghiệp lớn|hợp cách|toàn mỹ|cẩn thận|đảm đang|hanh thông|hành thông|"
    "khá giả|quyền cao chức trọng|uy danh|lừng lẫy|tuổi thọ (?:cũng )?được (?:gia )?tăng|"
    "tăng (?:thêm )?tuổi thọ|khôn ngoan|chồng hiền|vợ hiền|vượng phu ích tử|đức độ|tài thao lược|"
    "phát phúc|phát phú|tốt đẹp|yêu mến|vị nể|kính nể|kính trọng|nổi tiếng|đa tài|danh tài"
)
_BAD = (
    "vất vả|khổ|nghèo|túng thiếu|bần hàn|bần cùng|cùng khốn|tai họa|tai ương|tai nạn|hung họa|"
    "tù tội|tội|trắc trở|trở ngại|chật vật|muộn màng|thăng giáng|thất thường|thất bại|hao tán|"
    "phá tán|tán tài|hao tài|phá sản|hoạnh phá|chết|yểu(?! điệu)|giảm thọ|chiết giảm|tù|hình ngục|"
    "kiện tụng|bệnh|tật|thương tích|thương tàn|cô đơn|góa|sầu|buồn|đau đớn|dở dang|chẳng lành|"
    "lang thang|phiêu bạt|bôn ba|xấu xa|mờ ám|lo ngại|nhỏ thấp|độc ác|hiểm độc|hung bạo|dâm|"
    "hạ tiện|trộm|cướp|lừa|khó khăn|gian truân|gian hùng|gian trá|gian xảo|gian tham|gian giảo|"
    "gian ác|gian nan|gian quyệt|gian dối|gian tà|ghen ghét|mất|vui ít buồn nhiều|thành bại|"
    "nghèo túng|sa sút|tụ tán|lao khổ|điêu đứng|khắc (?:cha|mẹ|vợ|chồng|con|hại)|hiếm con|"
    "không sống lâu|không thể sống lâu|chết non|thiếu thốn"
)
# Heavy statements. They stay in the library and are counted, but the free overview leaves them out.
CARE = {
    "cai_chet": (
        "chết|yểu(?! điệu)|giảm thọ|chiết giảm(?! một phần)|tự tử|tự ải|thắt cổ|đâm đầu|mạng vong|"
        # Some copies print "thế" for "thể", and "chiết" for "chết".
        "không(?: th[ểế])? sống lâu|chiết ở|"
        # A long life that waits for something says how short it would be without.
        r"(?:mới|muốn) (?:[^\W\d_]+ ){0,12}sống lâu|than khóc|đẫm lệ|"
        "tang tóc|tang thương|khóc chồng|khóc vợ|mãn chiều|"
        r"tự sát|tử biệt|lúc (?:\w+ ){0,3}nhắm mắt|mất trước|mất sớm|một (?:còn|mất) một (?:mất|còn)|"
        # Children lost: the count of those who live says it as plainly as the word.
        r"khó nuôi(?! súc)|nu[ôố]i ít|không nuôi được|sau nuôi được \w+(?= con|[ .]*$)|"
        r"mới dễ nuôi|may (?:mắn )?lắm (?:thì |mới )(?:có |được )*\w+ con|"
        r"xa cách một trong hai thân|"
        r"sau (?:cũng )?(?:chỉ )?còn \w+ con|s[ẩả]y thai|tiểu sản|hữu sinh vô dưỡng|tàn lụi"
    ),
    "phap_luat": (
        "tù|hình ngục|xiềng xích|gông cùm|giam cầm|bắt bớ|kiện (?:tụng|cáo)|hình sự|trộm|cướp|ám sát|"
        "giết|đa sát|phản|lừa đảo|gian lận"
    ),
    "tinh_duc": (
        "dâm|ong bướm|trai gái|hiếu sắc|hạ tiện|trinh|danh tiết|tửu sắc|gái đẹp|kỹ nữ|đĩ|"
        "lăng loàn|hoang đãng|nhân tình|nhan sắc|ngọc có vết|"
        "sắc dục|lẳng lơ|loạn luân|chửa hoang|trăng (?:gió|hoa)|(?:bướm|nguyệt) hoa|hoa nguyệt|"
        "phong tình|liễu ngõ|theo trai|có gái theo|mộng t[iì]nh|di tinh|phạm phòng|"
        "đi lại với nhau (?:trước khi|rồi mới) cưới|có con trước khi"
    ),
    "suc_khoe": (
        "bệnh|(?:tàn|có|bị|mang|ám) tật|mù|gù lưng|què|điên|đau yếu|nghẹt|đau phổi|thận hư|câm|điếc|"
        "nghiện|cố tật|hình thương|đau (?:mắt|răng|bụng|dạ dày|lưng|xương|tim|gan)|nhức đầu|"
        # Papers may give a headache too, so an illness has to open the clause.
        "(?<=[:,] )đau đầu|"
        # Some copies print "mất" for "mắt".
        r"m[ắấ]t (?:rất )?kém|sức khỏe (?:\w+ ){0,3}kém|(?:thận|phổi|tim) (?:suy|kém|yếu)|yếu gân|"
        "ho (?:lao|vặt|ra máu)|cảm sốt|sốt (?:nóng|rét|thương hàn)|lên đậu|phát ban|"
        "(?<!sáng )(?<!chói )lòa|thông manh|tỳ vết|mặt có vết|mụn nhọt|chốc lở|xấu máu|máu xấu|"
        "căng mạch máu|mổ xẻ|tiêu hóa không|nói ngọng|nói lắp|thừa ngón|(?<!ấu )trĩ|ung thư|"
        "sinh đẻ khó khăn|thiếu tháng|hình dáng kỳ dị"
    ),
    "gia_dinh": (
        "khắc chồng|khắc vợ|khắc hại|sát vợ|sát ch[ồổ]ng|sát phu|hại con|góa|bỏ chồng|bỏ vợ|lấy lẽ|lấy kế|"
        "vợ lẽ|nàng hầu|hiếm con|mồ côi|khắc một trong hai thân|ly tổ|"
        # Some copies print "bình" for "hình" and "khác" for "khắc".
        "hình khắc|mọi bình khắc|(?:bị|tránh được) hình khác|sớm khắc(?! phục)|lìa bỏ một trong hai thân|"
        "bỏ nhau|chia ly|độ buồn thương|sinh ly|ly (?:tán|biệt|hôn|dị)|lần (?:lập gia đình|chắp nối)|"
        "lập gia đình tới lần|lấy nhiều chồng|dị bào|cùng cha khác mẹ|cùng mẹ khác cha|"
        "ngoại tình|lẽ mọn|con riêng|hại (?:vợ|chồng|nhau)|"
        "không(?: có)? con(?= [.,;:]|$| cái| trai| gái| nối)|hiếm muộn|tuyệt (?:tự|dòng)"
    ),
    "tai_nan": (
        "tai nạn|hỏa tai|khủng khiếp|thê thảm|thảm khốc|dao súng|gươm đao|đao thương|"
        "thương tàn|thương tích|binh thương|đao nghiệp|súng đạn|nguy khốn|đánh đập|"
        # A tree of the garden may be struck too, that is a sign of the house.
        "bị thương|đâm chém|(?<!vườn )bị sét đánh|súng bắn|điện giật|(?:chó dại|thú dữ|ác thú) cắn|"
        "nạn sông nước|thủy nạn|phỏng (?:nước|lửa)|đè (?:phải|trúng)|đâm vào mắt|"
        "cháy nhà|nhà (?:hay )?(?:bị )?cháy|bị cháy|phóng hỏa|(?:có|nhiều|con) ma(?= |[.,;:]|$)"
    ),
    "nhan_pham": (
        "bất lương|bất nhân|gian (?:ác|dối|giảo|hùng|quyệt|tà|tham|trá|xảo)|xảo quyệt|xảo trá|"
        "vô dụng|vô hạnh|độc ác|hiểm độc|nham hiểm|hung bạo|hung tợn|bạo ngược|tàn bạo|tham lận|bi[ểế]n lận|"
        "phản trắc|ty tiện|đê tiện|(?:đê|nghèo) hèn|hèn (?:hạ|kém)|giang hồ|khinh bỉ|"
        "ngu (?:si|độn|đần)|đần độn|kém thông minh|thô (?:xấu|lỗ)|(?:da|mặt) thô|mặt choắt|răng xấu|"
        "xấu xí|tham quan|ô lại|ám muội|phi nghĩa|bất nghĩa|hoang đàng|phóng đãng|tàn nhẫn|khát máu|"
        "bất chính|không đứng đắn|du đãng|hoang tàng|chơi bời hư hỏng|bất hiếu|phá gia chi tử"
    ),
    "khon_cung": (
        "cùng khổ|cùng khốn|cùng cực|khốn (?:cùng|khổ)|bần cùng|ăn xin|ăn mày|"
        "suốt đời (?:nghèo|khổ|lao khổ|túng thiếu|thiếu thốn)|sầu khổ|"
        "việc gì cũng thất bại|hung họa|chỉ có tu hành mới"
    ),
}


def _words(text: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{text})(?!\w)")


_GOOD_RE, _BAD_RE = _words(_GOOD), _words(_BAD)
_CARE_RE = {name: _words(text) for name, text in CARE.items()}
_DENIAL = _words(
    "không|chẳng|chưa|kém|khó|(?<!giúp )(?<!nâng )(?<!che )(?<!nhờ )đỡ(?! đần)|ít(?= (?:khi|có|được|bị|gặp|mắc|phải))|hết|giải|bớt|"
    "(?:tránh|thoát|khỏi|tranh(?= được| khỏi| thoát))(?: thoát| khỏi)?"
)
# "Not only", "if it is not this, it is that", "marry late to avoid ...".
_NO_DENIAL = _words(
    r"(?:không|chẳng) (?:những|chỉ|cứ)|nếu (?:\w+ ){0,3}?(?:không|chẳng)|"
    r"(?:không|chẳng)(?= (?:\w+ ){1,5}thì\b)|"
    r"(?:để|nên|cần|phải|mới)(?: cố)? tránh"
)
# Praise that waits for something else: "cần phải gặp ... mới được giàu sang".
_WAITS = re.compile(r"\b(?:cần|chỉ có|phải có|phải gặp)\b[^.;]*\bmới\b[^.,;]*$")
_ABOUT_STARS = _words(
    "(?:sao|tinh|diệu|tinh đẩu)(?: thủ mệnh| thủ thân)? (?:sáng sủa|mờ ám|tốt đẹp|xấu xa)"
    "(?: tốt đẹp| xấu xa)?"
)
_REACH = 6


def _plain(text: str) -> str:
    """The words about the person: star names and what is said of the stars are left out."""
    text = re.sub(r"([qQ])úy", r"\1uý", text)
    words = re.findall(r"[^\W\d_]+|[^\w\s]", text)
    out: list[str] = []
    for i, word in enumerate(words):
        opens = i == 0 or words[i - 1] in ".:;"
        after = words[i + 1] if i + 1 < len(words) else "."
        name = word[0].isupper() and (not opens or (word in SHORT and _beside_a_name(after)))
        out.append("_" if name else word.lower())
    return _ABOUT_STARS.sub("_", " ".join(out))


def _beside_a_name(word: str) -> bool:
    """Bệnh, Tử tọa thủ | Bệnh Phù: the word before it is a star name and not a common word."""
    return not word[0].islower() or word in ("tọa", "thủ", "đồng", "hội", "gặp", "xung", "hợp")


def _denied(before: str) -> bool:
    """Whether the words before turn the meaning around. Two denials cancel out."""
    clause = re.split(r"[,.;:]|\b(?:nhưng|và|lại)\b", before)[-1]
    return len(_DENIAL.findall(" ".join(clause.split()[-_REACH:]))) % 2 == 1


def polarity(text: str) -> str:
    """tot, xau, lan (both) or khong_ro."""
    text = _NO_DENIAL.sub("_", _plain(text))
    found: set[bool] = set()
    for words, good in ((_GOOD_RE, True), (_BAD_RE, False)):
        for match in words.finditer(text):
            before = text[: match.start()]
            if good and _WAITS.search(re.split(r"[.;]", before)[-1]):
                continue
            found.add(good != _denied(before))
    if not found:
        return "khong_ro"
    if len(found) == 2:
        return "lan"
    return "tot" if True in found else "xau"


def care(text: str) -> list[str]:
    text = _plain(text)
    return [name for name, words in _CARE_RE.items() if words.search(text)]


CUT = "(…)"
# The sentence rests on the one before, or takes it back.
_LEANS = re.compile(
    r"(?:nhưng|song|tuy|nếu|may ra|vì|bởi|nên|cho nên|do đó|vậy|như|trái lại|nhờ|cũng|lại|trừ|"
    # Some copies print "chí" or "chi" for "chỉ".
    r"ch[ỉíi] có|không (?:những|chỉ) (?:thế|vậy)|ngoại trừ|còn|có thế|được vậy|khi (?:đó|ấy))\b",
    re.IGNORECASE,
)
_TAKES_BACK = re.compile(
    r"(?:nhưng|song|tuy (?:nhiên|vậy|thế)|trái lại|nếu không|trừ|ngoại trừ|còn nếu)\b",
    re.IGNORECASE,
)
# A condition or a star in the middle: the sentences hang together, or explain how to read a chart.
_DEPENDS = _words(
    "nếu|trường hợp|cách (?:này|ấy|trên)|gặp thêm|tuổi|những sao|tọa thủ|hội hợp|án ngữ|hãm địa|"
    "cung mệnh|đặc tính|người nghiên cứu|nhận định|nên xem"
)
_FEWEST = 3


def mild(text: str) -> str:
    """A statement without its heavy sentences, each gap marked, or nothing when what is left would
    say something else than the book. The words before the colon name stars and stay."""
    if not care(text):
        return text
    head, colon, said = text.partition(":")
    if not colon or care(head):
        head, colon, said = "", "", text
    sentences = re.split(r"(?<=[.;])\s+", said.strip())
    kept: list[bool] = []
    for sentence in sentences:
        alone = kept and not kept[-1] and (_LEANS.match(sentence) or sentence[0].islower())
        kept.append(not (care(sentence) or alone))
    for at in range(len(sentences) - 2, -1, -1):
        if not kept[at + 1] and _TAKES_BACK.match(sentences[at + 1]):
            kept[at] = False
    left = [sentence for sentence, stays in zip(sentences, kept, strict=True) if stays]
    whole = " ".join(left)
    if len(re.findall(r"\w+", whole)) < _FEWEST or _DEPENDS.search(whole.lower()) or care(whole):
        return ""
    parts: list[str] = [head + colon] if colon else []
    for sentence, stays in zip(sentences, kept, strict=True):
        if stays or parts[-1:] != [CUT]:
            parts.append(sentence if stays else CUT)
    return " ".join(parts)


def heavy(text: str) -> str:
    """The first word that asks for care, or nothing."""
    text = _plain(text)
    return next((found[0] for words in _CARE_RE.values() if (found := words.search(text))), "")
