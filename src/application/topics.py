"""Subjects that no single palace answers, such as work: one main palace, and those the book says to
weigh together with it.

Which palaces those are is written in the pack, with the page. This file only says what a subject is
called and which statements of the other palaces speak of it.
"""

import re
from typing import NamedTuple


class Topic(NamedTuple):
    name: str
    # What a reader gets, in one line.
    about: str
    main: str
    words: re.Pattern[str]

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
    ),
}
