"""Subjects that no single palace answers, such as work: one main palace, and those weighed with it.

An essay takes its points from `main` and `also`, and looks over to `around`: the project's own
choice. An article in the way before takes the palaces a book joins, written in its pack with the
page, and of their statements those that speak of the subject (`words`).
"""

import re
from typing import NamedTuple


class Topic(NamedTuple):
    name: str
    # What a reader gets, in one line.
    about: str
    main: str
    words: re.Pattern[str]
    # What an essay has to answer.
    question: str
    # Palaces that answer together with the main one, and palaces to look over to, each with what it
    # has to do with the subject.
    part: str
    also: tuple[tuple[str, str], ...]
    around: tuple[tuple[str, str], ...]

    def speaks(self, quote: str) -> bool:
        """Whether a statement is about this subject. The part before the colon names its stars,
        and "Hao" or "Quyền" there is no word about money or rank."""
        return self.words.search(quote.partition(":")[2] or quote) is not None


def _words(text: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{text})(?!\w)", re.IGNORECASE)


TOPICS = {
    "cong_viec": Topic(
        "Công việc",
        "Cách bạn làm việc, chỗ mạnh, chỗ dễ vướng và hoàn cảnh hợp với bạn.",
        "quan_loc",
        _words(
            "công danh|sự nghiệp|công việc|làm việc|quan trường|quan chức|làm quan|chức (?:vị|vụ)|"
            "quan văn|quan võ|văn chức|võ chức|nghề(?: nghiệp)?|buôn bán|đi buôn|kinh doanh|"
            "doanh thương|thương mại|kỹ nghệ|đỗ đạt|thi đỗ|khoa (?:bảng|giáp)|học (?:hành|vấn|rộng)|"
            "văn chương|văn võ|võ nghiệp|quân sự|chính trị|quyền (?:hành|thế|bính|cao)|uy quyền|"
            "danh tiếng|tiếng tăm|chỉ huy|mưu (?:trí|cơ|lược|kế)|đa mưu|quyền biến|tháo vát|"
            "khéo (?:léo|tay)|tài (?:giỏi|năng|tổ chức)|đảm đang|siêng năng|cần cù|cẩn thận|"
            "quyết đoán|quả quyết"
        ),
        "Bạn làm việc theo lối nào, mạnh ở đâu, dễ vướng ở đâu, và hợp với hoàn cảnh nào?",
        "việc làm và cách làm việc",
        (
            ("menh", "con người mang vào công việc"),
            ("thien_di", "khi ra ngoài, gặp người và gặp cơ hội"),
        ),
        (
            ("tai_bach", "đồng tiền việc ấy mang về"),
            ("no_boc", "đồng nghiệp và người giúp"),
            ("phu_the", "người đi cùng, đứng đối diện công việc"),
        ),
    ),
    "quan_he": Topic(
        "Quan hệ",
        "Tình cảm lứa đôi, người đồng hành và người cộng tác.",
        "phu_the",
        _words(
            "vợ|chồng|vợ chồng|hôn nhân|lập gia đình|bạn(?: bè| hữu)?|người (?:giúp|dưới|trên|"
            "ngoài|khác|thân)|giúp (?:đỡ|việc)|tôi tớ|mọi người|quý nhân|hòa (?:thuận|hợp|nhã)|"
            "bất hòa|xung khắc|xa cách|tình (?:cảm|duyên|nghĩa)|đa tình|giao (?:thiệp|du)|anh chị em|"
            "họ hàng|yêu|kính (?:trọng|nể|mến)|nể|ghen(?: tuông)?|nhân (?:hậu|từ|đức)|trung (?:hậu|"
            "thành|tín)|khoan hòa|nóng nảy|hiền (?:lành|hòa|hậu)|ôn hòa|vui vẻ|thẳng thắn|cương trực"
        ),
        "Bạn gần người khác theo lối nào, hợp với ai, và chỗ nào dễ hiểu lầm nhau?",
        "chuyện đôi lứa",
        (
            ("no_boc", "bạn bè, người cộng tác và người giúp"),
            ("huynh_de", "người cùng lứa trong nhà, nơi tập chia sẻ và nhường nhau"),
        ),
        (
            ("menh", "con người của bạn"),
            ("phuc_duc", "chỗ dựa bên trong"),
            ("thien_di", "con người bạn khi ra ngoài"),
        ),
    ),
    "quan_ly_tien": Topic(
        "Quản lý tiền",
        "Cách bạn kiếm, giữ và tiêu tiền, chỗ dễ hao và chỗ nên giữ.",
        "tai_bach",
        _words(
            "tiền(?: bạc| của)?|tài lộc|của cải|tài sản|giàu(?: có| sang)?|nghèo|túng(?: thiếu)?|"
            "sung túc|dư dả|dư dật|phong lưu|no (?:ấm|cơm)|cơ nghiệp|sản nghiệp|kiếm (?:tiền|ăn)|"
            "buôn bán|kinh doanh|doanh thương|nhà đất|điền sản|tiêu (?:pha|dùng|xài|tiền)|"
            "hao (?:tán|hụt|tốn)|phá tán|tán tài|tụ (?:tài|tán)|tiết kiệm|cần kiệm|hoang phí|"
            "phú quý|giữ của|keo kiệt|rộng rãi"
        ),
        "Tiền đến với bạn bằng lối nào, ở lại được không, và hay đi mất ở chỗ nào?",
        "cách kiếm và tiêu",
        (
            ("quan_loc", "công việc, nơi đồng tiền đi vào"),
            ("dien_trach", "chỗ ở và nếp nhà, nơi của cải đọng lại"),
        ),
        (
            ("menh", "con người của bạn"),
            ("phuc_duc", "chỗ dựa bên trong, đứng đối diện chuyện tiền"),
            ("phu_the", "người cùng tiêu, cùng giữ"),
        ),
    ),
}
