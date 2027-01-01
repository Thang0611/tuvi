"""What the words of an article may not say, as closed lists.

Code prints the chart next to every claim. A claim therefore has no reason to name a star, another
palace, a place or a brightness, and each such word is refused, right or wrong. Nobody has to judge
what a model made of the chart.

The other lists start from syllables that give a subject away ("năm", "chắc", "vàng"). Such a
syllable is refused unless it stands in one of the ordinary phrases kept next to its list. No list
sees a claim that drifts away from its quotation in other words.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache

from src.domain import tuvi_rules as rules
from src.domain.knowledge.facts import slug
from src.domain.knowledge.mentions import find, plain
from src.domain.knowledge.tone import heavy


def _words(text: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{text})(?!\w)", re.IGNORECASE)


@dataclass(frozen=True)
class _List:
    code: str
    refused: re.Pattern[str]
    # Ordinary phrases that contain a refused syllable.
    ordinary: re.Pattern[str]

    def search(self, text: str, more: re.Pattern[str] | None = None) -> Iterable[re.Match[str]]:
        for pattern in filter(None, (self.ordinary, more)):
            text = pattern.sub(_blank, text)
        return self.refused.finditer(text)


def _blank(match: re.Match[str]) -> str:
    """As long as what it replaces, so that a place in the text stays the same place."""
    return "_" * len(match[0])


# --- The chart. ◇ stands for the palace of the article

_SHINES = (
    "(?: của (?:bạn|mình))?"
    "(?: (?:rất|khá|đang|hơi|thì|là|lại|được|bị|không|kém|quá|cũng|vốn|đều|càng|còn|thật|cực|"
    "cực kỳ|tương đối|có phần|phần nào|ở thế|ở mức|vào thế|ở vị trí))* "
    "(?:sáng|tối|mờ|yếu|mạnh|đắc|suy)"
)
_CHART = _List(
    "position",
    _words(
        f"(?:cung này|(?:cung )?◇+){_SHINES}|"
        "sao|cung|chiếu|tọa|miếu|vượng|hãm|"
        "(?:chính|phụ|sát|cát|hung|quý|trung|bàng|bại|ám|phúc|tài|thọ|ác|thiện) "
        "tinh(?! (?:thần|tế|ý|tường|anh|thông|hoa|túy|khôn|nhạy|quái|gọn|chỉnh|nhanh|mắt|ranh|khiết|chế|"
        "giản|lọc|luyện|xảo|nghịch|tươm|chất|lực))|"
        "tinh (?:đẩu|diệu|tú|bàn)|(?:chính|phụ|cát|hung) diệu|"
        "đồng độ|(?:đơn|độc|cư|trấn) thủ|(?:thủ|cư) (?:mệnh|thân|◇+)|án ngữ|"
        "(?:tam|nhị|lục|bán) hợp|lục hội|tam phương|tứ chính|hội hợp|"
        "(?:đắc|nhàn|bình) (?:địa|cách)|(?:thế|mức|vị) bình hòa|(?:lục|đối|tương|chính) xung|xung (?:phá|hợp)|"
        "(?:tứ|tam) hóa|hóa khí|song (?:lộc|hao)|lục sát|cách cục|không vong|"
        "âm dương|ngũ hành|nạp âm|tương (?:sinh|khắc)|can chi|địa chi|thiên can|"
        "(?:mệnh|◇+) cục|cục (?:mệnh|◇+)|(?:sinh|khắc) (?:nhập|xuất)|"
        "bản mệnh|(?:năm|tháng|ngày|giờ) sinh(?! (?:hoạt|sống|nở))|(?:thuận|nghịch) lý|độ số|"
        "(?:mặt|ông|vầng) (?:trời|trăng|giăng)|ngự|(?:nhà|phía|bên|chỗ|ô|góc|vị trí) đối diện|"
        "lá số|cầm tinh|con giáp|(?:đứng|nằm|ngồi) (?:chung|cùng)(?: một)? (?:chỗ|nhà|ô|góc)|"
        "cùng (?:đứng|nằm|ngồi|ở)(?: chung)?(?: một)? chỗ|"
        "góc (?:vợ chồng|tiền (?:bạc|của)|công danh|anh em|con cái|cha mẹ|nhà cửa|bạn bè)|"
        "(?<!phù )hợp cách(?=[,.;:!?]|$| (?:nên|và|thì|theo|trong|vì))"
    ),
    _words(
        "(?:tại|vì|làm|ra|thế|bởi|cớ|dù|dẫu|hay|thì|gọi|xưng hô) sao"
        "(?! (?:này|đó|ấy|kia|chính|phụ|chủ|thủ|đóng(?! góp)|nằm|"
        "ở(?! (?:đó|đây|đâu|nhà|xa|gần|lại|nơi|chỗ|bên|với|ngoài))|"
        "đứng|tốt|xấu|sáng|tối|mờ|mạnh|yếu)(?!\\w))|ở sao cũng (?:được|xong|vui|quen)|"
        "(?:buôn|mua) bán hợp|"
        "(?:không|chẳng|xem|nghĩ|nói|thấy|hỏi|sát) sao|có sao (?:không|đâu|nói)|"
        "sao (?:cho|chép|lưu|kê|nhãng|lãng|y|mà|lại|không|chẳng|bạn|mình|ta|vậy|thế)|bản sao|"
        f"cung (?:này|◇+)(?!{_SHINES})|cung (?:cấp|cách|ứng|kính|bậc|đường|cầu|phụng|đình|điện|khai|chúc|kiếm|tên|cúc|"
        "nữ|phi|tần|nghinh|nghênh|tiến|văn hóa|thiếu nhi|thể thao|và cầu|vượt cầu)|nguồn cung|"
        "cung đang (?:xem|đọc|xét)|(?:hoàng|hậu|lãnh|thâm|khiêm) cung|"
        "(?:đối|tham|phản|soi|so|chăn|trình|màn|máy|rạp) chiếu|chiếu (?:cố|theo|lệ|phim|khán|cói|chỉ|rọi)|"
        "tọa (?:đàm|độ|lạc)|(?:cử|an|yên|tĩnh|thiền) tọa|"
        "(?:đình|đền|văn|lăng) miếu|miếu thờ|"
        "(?:thịnh|hưng|phồn|sung) vượng|vượng (?:phu|phát|khí|tử)|"
        "(?:kìm|giam|cưỡng|vây|cầm|công) hãm|hãm (?:lại|hại|phanh|mình|bớt|đà)|"
        "(?:chế|phòng) ngự|ngự trị|(?:điều|nghe|có vẻ|tưởng) nghịch lý|nghịch lý là"
    ),
)
# A limitation or a question may point at the rest of the chart without saying anything about it.
_ELSEWHERE = _words(
    "lá số|(?:năm|tháng|ngày|giờ) sinh|"
    "(?:các|mọi|những|nhiều|một số|một vài|vài|từng|mỗi|toàn bộ|tất cả|mười hai)(?: \\w+)? "
    "(?:sao|cung)(?: khác| còn lại| phụ| kia)?|"
    "cung (?:khác|nào|tiếp theo|còn lại|kế tiếp)(?: khác| nữa)?"
)

# --- Time

_NUMBER = "(?:hai|ba|bốn|tư|năm|lăm|sáu|bảy|tám|chín|mười|mươi|chục|trăm)"
_SOME = f"(?:{_NUMBER}|vài|mấy|dăm|nửa|một|ít)"
_NEXT = "(?:tới|sau|nữa|nay|này|kế|ngoái|kia|đầu|cuối)"
_YOUNG = "(?:trẻ|nhỏ|bé|thơ|ấu thơ|thơ ấu)"
_SEASON = "(?:xuân|hạ|hè|thu|đông)"
# What happens once in a life tells an age as well as a number does. In the palace that is about
# the event itself, it is the subject.
_EVENTS = {
    "Phu Thê": _words(
        "lập gia đình|cưới|kết hôn|lấy (?:vợ|chồng)|về nhà chồng|xuất giá|lên xe hoa|yên bề"
    ),
    "Tử Tức": _words("(?:có|sinh) con(?! (?:mắt|đường|người|số))|làm (?:cha|mẹ|bố)(?: mẹ)?"),
}
_ONCE = (
    "(?:ra trường|tốt nghiệp|đi học(?! (?:thêm|hỏi|nghề|lại|nâng|một|cách))|lập gia đình|cưới|kết hôn|lấy (?:vợ|chồng)|"
    "ra (?:ở )?riêng|về nhà chồng|xuất giá|lên xe hoa|làm (?:dâu|rể)(?! trăm)|"
    "có (?:con|cháu)(?! (?:mắt|đường|người|số))|sinh con|lên (?:ông|bà)|"
    "làm (?:ông|bà|cha|mẹ|bố)(?! (?:chủ|trùm|lớn)))"
)
_TIME = _List(
    "time",
    _words(
        rf"\d+(?: \w+)?|phần trăm|"
        f"tuổi {_NUMBER}(?: {_NUMBER})*|"
        "(?:đại|tiểu|vận|nguyệt|nhật|niên|lưu) hạn|(?:đại|tiểu|lưu) vận|lưu niên|"
        f"(?:gặp|vào|năm) hạn|hạn (?:này|tới|xấu|tốt)|vận {_NEXT}|"
        "vận (?:của (?:bạn|mình) )?(?:đang|sắp|sẽ|đã)|"
        f"(?:(?:{_SOME}|sang|giữa|trong|từ|đến) )*(?:năm|tháng|tuần|thập niên|thập kỷ|thế kỷ)"
        f"(?: {_NEXT}| giêng| chạp| {_NUMBER})*|"
        f"(?:(?:ngoài|quá|khoảng|gần|sau) )?(?:{_NUMBER} )*(?:tuổi|{_NUMBER} mươi)"
        "(?: (?:trẻ|già|xuân|thơ|trung niên|thanh niên|thanh xuân|xế chiều))?|"
        "(?:tam|tứ|ngũ|lục|thất|bát|cửu) tuần|đôi mươi|"
        f"{_NUMBER} (?:ngày|giờ|phút|hôm|đêm|buổi)|ngày (?:mai|kia|mốt)|"
        f"{_SOME} (?:ngày|hôm|tuần|bữa|buổi) (?:tới|nữa|sau)|những ngày (?:tới|sau)|"
        "(?:về|lúc|khi|hồi|đến) (?:về )?già|"
        "(?:nửa|đầu|cuối|giữa|xế|quãng|chặng|đoạn|phần)(?: (?:đầu|sau|cuối|trước))?(?: của)? "
        "(?:cuộc )?đời(?! thường)(?: sau| trước)?|"
        "(?:tiền|trung|hậu|vãn) vận|trung niên|niên thiếu|thiếu thời|thanh xuân|vãn niên|"
        f"xế (?:chiều|bóng)|(?:thời|thuở|hồi|lúc|khi|từ|ngày)(?: còn)? {_YOUNG}|"
        "điểm sương|hoa râm|muối tiêu|hai thứ tóc|(?:tóc|đầu) (?:\\w+ )?bạc|bạc (?:đầu|tóc)|"
        "tóc(?: \\w+){0,2} (?:sương|muối)|(?:tóc|đầu) xanh|bóng xế|tấm bé|răng long|xuân thì|"
        "(?:nhị|tam|tứ|ngũ|lục|thất|bát|cửu) thập|nhi lập|bất hoặc|tri thiên mệnh|nhĩ thuận|"
        "cổ lai hy|(?:ngoài|quá|gần|hàng|tuổi) băm|băm (?:mấy|lăm)|gen (?:x|y|z)|"
        f"{_SOME} (?:vòng |con )?giáp|giáp (?:tới|sau|nữa|này)|{_SOME} (?:con trăng|mùa)|"
        f"(?:trước|sau|từ|hồi|đợi|chờ|đến|tới|ngay)(?: (?:khi|lúc|hồi|ngày|còn|đã|mới|vừa|chưa))* "
        f"{_ONCE}|(?:khi|lúc|ngày) (?:(?:còn|đã|mới|vừa|chưa) )?{_ONCE}|"
        "ghế nhà trường|(?:nghỉ|về) hưu|hưu trí|yên bề|(?:khi|lúc|đợi|chờ) con (?:cái )?(?:đã )?(?:lớn|khôn)|"
        "thời (?:sinh viên|học trò|đi học|con gái|con trai|son trẻ|trai trẻ)|"
        "sắp tới|(?:thời gian|giai đoạn|quãng|dịp|kỳ|đợt) (?:tới|sắp tới)|tương lai gần|"
        "nay mai|mai này|(?:không|chẳng) (?:bao )?lâu nữa|ít lâu nữa|rồi đây|"
        "(?:chẳng|không) (?:mấy chốc|bao lâu)|từ nay(?: về sau| trở đi)?|"
        f"mùa (?:{_SEASON}|này|tới|sau)|(?:sang|đầu|cuối|tiết|lập) {_SEASON}|"
        f"(?:{_SOME} |mỗi )?(?:cái )?tết(?: (?:này|tới|sau|nữa))?|ra giêng|(?:qua|ngày) rằm|"
        "giao thừa|tất niên|kiếp (?:này|sau|trước)|tiền kiếp|"
        "quý (?:(?:một|hai|ba|bốn|tư)(?= (?:năm|này|tới|sau|bạn)(?!\\w)|[,.;:!?]|$)|này|tới|sau)|"
        "(?:âm|dương) lịch|"
        "(?:mới|vừa|khi|lúc|hồi|từ|bắt đầu|(?:buổi|ngày|tháng|năm|thời gian) đầu) (?:vào đời|lập thân)|"
        "(?:mới|vừa|hồi|từ(?: khi| lúc)?|bắt đầu|(?:buổi|ngày|tháng|năm|thời gian) đầu) lập nghiệp"
    ),
    _words(
        f"chọn (?:lúc|khi|ngày) {_ONCE}|năm sinh|(?:nhiều|lâu|bao|hằng|hàng|mỗi|từng|quanh) năm(?! (?:tới|sau|nữa|nay|này))|"
        "năm tháng|tháng ngày|ngày tháng|năm (?:câu|ý|điều|điểm|nét|mặt|bước|việc|phần|mục|khoản|"
        "nhóm|thứ|lần bảy|bè bảy|(?:ba|bảy) (?:người|bạn|việc|chỗ|nơi|thứ|đứa|câu))|"
        "như (?:ngày )?tết|tuổi nào|"
        "(?:mỗi|hằng|hàng|từng|những|các|nhiều|mấy|vài|một) tháng(?! (?:tới|sau|nữa|này|đầu))|"
        "(?:cuối|đầu) (?:mỗi )?(?:tuần|tháng)(?! (?:tới|sau|nữa|này))|"
        "(?:mỗi|hằng|hàng|từng|trong|một|vài|mấy|nhiều|các|những) tuần(?! (?:tới|sau|nữa|này))|"
        "tuần (?:hoàn|tự|lễ|làm việc)|"
        "tuổi (?:tác|nghề)|(?:lứa|cùng|đồng|mọi|tên) tuổi|"
        "(?:người|bậc|đồng nghiệp|đàn anh|đàn chị) (?:lớn|cao|nhiều|ít|trẻ|hơn|kém) tuổi|"
        "quý (?:vị|bạn)|(?:tiền|kim) bạc|"
        "(?:giới|quyền|thời|kỳ|đúng|quá|trễ|vô|hữu|ngắn|dài|nhiệm) hạn|hạn (?:chế|mức|định|hẹp|chót)|"
        f"(?:bắt|đứng|dẫn) đầu(?= {_SEASON})|chi tiết|(?:cho|về|lo) ngày mai|"
        "một phần(?: của)? (?:cuộc )?đời"
    ),
)
# What lies behind somebody. It is their own story when they told it, and no prediction. "Ăn Tết"
# is what they do every year, "đến Tết" a day to come.
_PAST = _words(
    f"(?:nghỉ|về) hưu|(?:thời|thuở|hồi|lúc|khi|từ|ngày)(?: còn)? {_YOUNG}|"
    "thời (?:sinh viên|học trò|đi học|con gái|con trai|son trẻ|trai trẻ)|(?<=ăn )tết|(?<=đón )tết"
)
# Whoever asks when they will retire has not done so.
_RETIRED = "(?:đã|mới|vừa|đang) (?:nghỉ |về )?hưu|hưu (?:rồi|được|non|từ)"
_BEFORE = _words(
    f"trước khi ({_ONCE})|(?:lúc |khi |hồi )?(?:mới|vừa|bắt đầu|buổi đầu) (lập nghiệp)"
)
# The book says "lúc trẻ" or "thiếu thời", a writer "khi còn trẻ" or "đầu đời".
_YOUTH = _words(
    "(?:thời|thuở|hồi|lúc|khi)(?: còn)? trẻ|(?:(?:thời|thuở|buổi|chặng|quãng) )?(?:đầu đời|thiếu thời)"
)
# A thing somebody wrote about: a vet has a surgery, a grandchild has gold to keep. An answer may
# call it by its name, and still sends nobody to a doctor or a dealer.
_THINGS = {
    "phòng khám": _words("phòng khám|(?:lượt|ca|buổi) khám"),
    "vàng": _words("(?:số|món|chỗ|cây|chỉ) vàng"),
}
_SENDS = _words("nên|hãy|cần|đến|tới|ghé|đặt|mua|bán|gom|đổi|trữ|sắm|tậu|thêm|bớt")
# A trade the book names, unless somebody is sent there.
_DOCTOR = _words("(?<!gặp )(?<!hỏi )(?<!tìm )(?<!nhờ )(?<!đến )(?<!đi )(?<!cần )thầy thuốc")
# A question may ask what the reader will do in the coming days.
_SOON = _words(
    "ngày mai|những ngày (?:tới|sau)|(?:thời gian|giai đoạn|dịp) (?:tới|sắp tới)|sắp tới|"
    "(?:trong )?(?:tuần|tháng) (?:này|tới|sau)"
)
# What to try next lies in the coming days and foretells nothing.
_NEXT_DAYS = _words("sắp tới|ngày mai|những ngày (?:tới|sau)|(?:trong )?tuần (?:này|tới|sau)")

# The country, which has the short name of a star.
_JAPAN = _words("nhật bản|(?:đi|sang|qua|ở|bên|tại|nước|người|tiếng|hàng|công ty|sếp|khách) nhật")

# --- Certainty

# "chắc chắn" also means steady. These words after it make it a promise again.
_PROMISED = (
    "(?! (?:rằng |là )?(?:(?:bạn|mình|cũng|cứ) )*"
    "(?:sẽ|là|phải|có|được|bị|thành|giàu|gặp|tới|đến|tăng|giảm|đúng|đạt|thuộc|thắng|hơn người))"
)
_STEADY = (
    "sự|bước|đi|bước đi|nền|nền tảng|nền móng|chỗ dựa|chỗ đứng|điểm tựa|hướng|lối|kế hoạch|"
    "phương án|thông tin|thật|đủ|cho|để|khi|lúc|nếu|đã|thấy|"
    "(?:cẩn thận|kỹ|kỹ càng|vững|vững vàng|từ tốn|từ từ|chậm|chậm rãi|bền|ổn định|đều đặn|gọn|"
    "rõ ràng|tỉ mỉ)(?:,| và| mà)?"
)
# A hand, a step or a base can be steady. What follows shows that no guess begins here.
_ENDS = (
    "(?=[,.;:!?]|$| (?:hơn|thêm|tay|từng|trong|khi|nên|thì|để|từ|nhờ|và|mà|ngay|trước|dần)(?!\\w))"
)
_SURE = _List(
    "absolute",
    _words(
        "chắc(?: (?:chắn|hẳn|như|là|sẽ|phần|mẩm))?|nhất định(?: \\w+)?|"
        "(?<!sạch )(?<!se )sẽ|ắt|tất yếu|tất (?:sẽ|phải)|"
        "(?:tất|dĩ|hiển|đương) nhiên (?:là )?(?:bạn )?(?:sẽ|phải|được|bị|có|thành)|"
        "không (?:thể|sao|cách|tài)(?: nào)?(?: \\w+)? "
        "(?:tránh|thoát|khác|thay đổi|cưỡng|cãi|chối|lay chuyển|né|đổi|đảo ngược|cứu vãn)|"
        "(?:không|chẳng) (?:gì|ai|điều gì|sức nào)(?: có)?(?: thể)? "
        "(?:lay chuyển|thay đổi|cản|ngăn|đổi|làm khác)|"
        "(?:không|khó|chẳng) tránh (?:khỏi|được)|không còn (?:cách|đường|lối) nào|"
        "(?:không|chẳng|chả|khó|đâu|sao)(?: \\w+)? (?:né|trốn|tránh|thoát|chạy|cưỡng|chống đỡ|cản|"
        "lật ngược|xoay chuyển)(?: \\w+)? (?:nổi|khỏi|được|đâu)|"
        "(?:trốn|chạy|tránh|né)(?: đi)? đâu(?: \\w+)? (?:thoát|khỏi|được)|chạy trời|"
        "(?:không|chẳng|chả) (?:cách|kiểu|đường|lối) (?:gì|nào|chi)|(?:(?:không|chẳng|chả) )?đời nào|"
        "không thể (?:nào|không|khác|sai|trượt|trật|thất bại)|đố ai|có trời|"
        "trăm phần trăm|mười mươi|đinh đóng cột|như ban ngày|tuyệt đối|"
        "không (?:trật|lệch|sai)(?: đi)?(?: vào)? đâu|không (?:còn )?nghi ngờ|"
        "(?<!để )khỏi (?:phải |cần )?(?:nghi|bàn|hỏi|nói|chê)|miễn bàn|"
        "mãi mãi|vĩnh viễn|(?:đời|muôn) đời|(?:suốt|cả|trọn|mãn|hết) (?:cuộc )?(?:đời|kiếp)|"
        "(?:không|chẳng|chả) bao giờ|luôn luôn|(?:lần|lúc) nào(?! ai cũng cần)(?: \\w+){0,3} cũng|"
        "(?:thế nào|kiểu gì|đằng nào|trước sau|sớm muộn|thể nào)(?: gì)?"
        "(?: \\w+){0,2} cũng|"
        "(?:số phận|số mệnh|vận mệnh|duyên số|trời)(?: \\w+)? "
        "(?:đã|định|buộc|bắt|khiến|an bài)|(?<!con )số (?:đã|vốn) (?:định|an bài)|"
        "(?:là|do|bởi|tại|vì) (?:số mệnh|số phận|số trời|mệnh trời|ý trời)|cái số|"
        "đành (?:chịu|phận)|số (?:nó|mình|kiếp) (?:thế|vậy|phải|là|đã)|"
        "(?:chuyện|vấn đề|việc) (?:sớm muộn|thời gian)|sớm hay muộn(?= (?:gì|cũng|bạn|rồi)(?!\\w)|,)|"
        "(?:vô phương|hết (?:cách|đường|phương)) (?:thay đổi|xoay chuyển|cứu|gỡ|tránh|thoát)|"
        "sinh ra (?:là )?để|sinh ra đã (?:là|mang|có) (?:số|phận|mệnh)|(?:đã|được)(?: \\w+)? (?:vạch|viết|ghi|sắp đặt|sắp xếp) sẵn|"
        "định mệnh|số trời|an bài|"
        "(?:đã|được|bị|trời|số)(?: \\w+)? định sẵn|định sẵn (?:từ|rồi|là)|"
        "cam đoan|cam kết (?:rằng|bạn|là)|"
        "(?:bảo|đảm) (?:đảm|bảo) (?:rằng |là )?(?:bạn )?(?:sẽ|thành|giàu|được|có)|"
        "hoàn toàn (?:sẽ|đúng|chính xác)|(?:chỉ|duy) (?:có thể|nhất) là|"
        "(?:không|chẳng|khỏi|đâu) cần(?: \\w+){1,4} cũng (?:biết|rõ|thấy|đoán|hiểu)|"
        "(?:không|chẳng)(?: còn)? có (?:cửa|đường|lối|cách|ngả|kết cục|khả năng) (?:nào )?"
        "(?:khác|sai|trượt|hụt|thoát)|không (?:chạy|thoát|trật|lệch) (?:đi )?(?:đâu|khỏi)|"
        "(?:không|chẳng) (?:gì|ai|điều gì|thứ gì|sức nào)(?: \\w+){0,2} "
        "(?:cản|ngăn|cướp|giành|lấy mất|phá|lay)|nằm(?: \\w+)? trong(?: lòng bàn)? tay|"
        "(?:dù|cho dù|mặc)(?: \\w+){1,7} cũng (?:sẽ|thành|giàu|không thoát)|"
        "(?:cứ|hễ)(?: \\w+){1,6} là (?:\\w+ )?(?:thắng(?! lợi)|trúng|giàu|phất|thành công|ăn chắc)|"
        "(?:là|ắt|sẽ) (?:thắng(?! lợi)|đổi đời)|y như rằng|(?:bao giờ|khi nào)(?: \\w+){0,2} cũng|"
        "(?:có thể|dám|xin|tôi) (?:khẳng định|quả quyết|nói chắc|bảo đảm|đảm bảo)|"
        "(?:không|chẳng)(?: \\w+)? ngoại lệ|bất di bất dịch"
    ),
    _words(
        "(?:vững|bền|săn|rắn|dày) chắc|"
        "chắc (?:tay|chân|nhịp|dạ|gì|hơn|thêm|lọc|khỏe|bền|gọn|nịch|mặc bền)|"
        "chắc (?:nghề|nền|gốc|rễ|kiến thức|kỹ năng|chuyên môn|căn bản|từng (?:bước|phần|việc))"
        "(?! (?:này|đó|ấy|kia|sẽ))|"
        f"(?:đủ|thật|đều|chậm|và|vừa) chắc{_ENDS}|"
        "(?:nền|nền tảng|nền móng|gốc|rễ|nghề|kiến thức|kỹ năng|chuyên môn|chỗ đứng|chỗ dựa)"
        f"(?: (?:của (?:bạn|mình)|rất|thật|khá|đã|đủ|cũng|thường|càng|dễ|ngày càng))* chắc{_ENDS}|"
        "không thể(?: \\w+)? đổi (?:ngay|trong (?:một|chốc|vài)|qua một|sau một)|"
        "bạn (?:cũng |vẫn )?có thể (?:khẳng định|đảm bảo|bảo đảm) (?:mình|bản thân|năng lực|"
        "khả năng|giá trị|chỗ đứng|vị trí|vai trò|tiếng nói|tên tuổi|tay nghề|cá tính|chất lượng|"
        "tiến độ)(?=[,.;:!?]|$| (?:qua|bằng|trong|nhờ|khi|trước|ở|với|của|theo|từ|mà|và|trên|ngay|"
        "dần|từng|một cách|công việc)(?!\\w))|"
        "(?:hãy|nên|cần|nhớ|muốn) (?:đảm bảo|bảo đảm)"
        "(?! (?:rằng |là )?(?:(?:bạn|mình) )?(?:sẽ|thành|giàu|được))|"
        "(?:kế hoạch|quy trình|lịch|khuôn|khung|nếp|lề lối|trình tự|mẫu|hướng dẫn|công thức|kịch bản|danh sách|thứ tự|"
        "nội quy|quy định|mục tiêu|khoản|số tiền|mức|hạn mức|giới hạn|tiêu chí|tiêu chuẩn)"
        "(?: \\w+){0,3} (?:vạch|viết|ghi|sắp đặt|sắp xếp|định) sẵn|"
        "học(?: tập| hỏi)? (?:suốt|cả) đời|"
        f"(?:{_STEADY}) chắc chắn{_PROMISED}|chắc chắn hơn(?! (?:người|ai|cả))|"
        "(?:có thể|đôi khi|đôi lúc|có lúc|có khi|dễ|thường) (?:không|khó|chẳng) "
        "(?:tránh|thoát|né|trốn) (?:khỏi|được)|"
        "(?:có thể|đôi khi|đôi lúc|có lúc|có khi|dễ|thường) sẽ|"
        "(?:có thể|đôi khi|đôi lúc|có lúc|có khi|dễ|thường)(?: \\w+){0,4} (?:lúc|khi) nào cũng|"
        "(?:mà|cho|từng bước|bước|làm|nắm|giữ) chắc(?! (?:chắn|phần|là|sẽ|mẩm))|"
        "(?:một|những|các|vài|mức|phần|chừng)(?: \\w+){0,4} nhất định"
        "(?! (?:sẽ|phải|là|không|được|có|bị|thành|gặp|giàu|thuộc|đến|tới|đạt|về))|"
        "mức nhất định|(?:việc|phần|điều)(?: \\w+){0,5} nằm trong tay (?:bạn|mình)"
    ),
)
# The last lines may say what reading on, or another hour of birth, changes in the article itself.
_READING = _words(
    "sẽ (?:khác|thay đổi|không còn|đầy đủ|trọn vẹn|rõ|cụ thể|chính xác|phù hợp|hiểu|thấy|nắm|biết|"
    "có (?:thêm )?(?:cái nhìn|góc nhìn|bức tranh)|(?:giúp|cho)(?: bạn)? (?:hiểu|thấy|biết|có))"
)
# In a question this is about what the reader wants, not about what will happen.
_RESOLVED = _words("nhất định (?:không|phải)|sẽ")
_NOT = _words("không|chẳng|chưa|đừng|chớ")
# Where one thought ends and the next begins. "không nên" is one word and ends nothing.
_TURN = re.compile(
    r"[,.;:!?]|(?<!\w)(?:vì|nhưng|mà|bởi|thì|và|(?<!không )(?<!chẳng )(?<!chưa )nên)(?!\w)"
)
# What it is a sign of is being refused, not told.
_MEANS_NOT = _words("(?:không|chẳng|chưa) (?:có nghĩa|đồng nghĩa)(?: là| rằng| với)?")
_NOT_ONLY = _words("(?:không|chẳng) (?:chỉ|những)")
# Somebody says so, or it only tends to be so.
_HEDGE = _words(
    "thường|dễ|xu hướng|khuynh hướng|có thể|khả năng|(?:đôi|có|nhiều|lắm|ít|hiếm) (?:lúc|khi)|"
    "thỉnh thoảng|thi thoảng|sách|gợi ý|phần nào|ít nhiều|chưa hẳn|không hẳn|có vẻ|dường như|"
    "có nét|(?:không|chưa) (?:có|đủ) căn cứ|triển vọng|theo (?:lời|cách) luận|"
    "được (?:xem|cho|coi) là"
)

# --- Advice nobody should take from here

# Parts of the body that nobody mentions while talking about a character, a job or money.
_ORGAN = (
    "họng|thanh quản|dây thanh|phổi|phế quản|khí quản|dạ dày|bao tử|đại tràng|ruột|gan|mật|tụy|"
    "thận|bàng quang|tiết niệu|tử cung|buồng trứng|tuyến giáp|tuyến tiền liệt|nội tiết|tim|"
    "tim mạch|động mạch|tĩnh mạch|mạch máu|não|tiền đình|thần kinh|cột sống|đốt sống|đĩa đệm|"
    "xương|sụn|dây chằng|xoang|huyết|hồng cầu|máu|nội tạng|tiêu hóa|hô hấp"
)
# Faults that everyday speech calls an illness.
_VICES = (
    "bệnh (?:thành tích|sĩ(?: diện)?|cầu toàn|trì hoãn|hình thức|nói (?:nhiều|suông|dai)|lười|"
    "chủ quan|nóng vội|cả nể|ngôi sao|đổ lỗi)"
)
_HEALTH = _List(
    "health",
    _words(
        f"{_ORGAN}|"
        "(?:đau|viêm|sưng|mỏi|thoái hóa|các|ổ|bao|dịch) khớp(?! (?:nối|với|nhau))|"
        "khớp (?:gối|háng|vai|tay|chân|cổ|yếu|đau)|"
        "bệnh|thuốc|khám|viêm|sưng|chẩn đoán|điều trị|trị liệu|liệu trình|chữa trị|nhập viện|"
        "nằm viện|phòng khám|cấp cứu|chuyên khoa|điện tâm đồ|nhịp tim|loạn nhịp|"
        "(?:gặp|hỏi|tìm|nhờ|đi|đến)(?: \\w+){0,2} bác sĩ|(?:nên|cần) mổ(?! xẻ)|"
        "đi (?:soi|chụp|đo|mổ|viện)(?! (?:lại|xét|rọi|ảnh|hình|đất|lường|đếm|xẻ|dẫn|trợ))|"
        "(?:soi|chụp|đo) (?:phim|cắt lớp|x quang|cộng hưởng|điện|nhịp|thị lực|thính lực|loãng)|"
        "(?:vào|ra|tới) viện(?! (?:nghiên cứu|bảo tàng|hàn lâm|cớ|dẫn))|"
        "ung thư|tiểu đường|đái tháo đường|đường huyết|thoái hóa|thoát vị|u nang|khối u|hạt xơ|"
        "xơ (?:cứng|vữa|nang|hóa)|polyp|sỏi|trầm cảm|rối loạn|hoang tưởng|tâm thần|đột quỵ|"
        "tai biến|nhồi|suy nhược|suy kiệt|nhiễm (?:trùng|khuẩn|độc)|dị ứng|ngộ độc|béo phì|"
        "đề kháng|miễn dịch|co giật|ngất xỉu|"
        "(?:mất|thiếu) ngủ|chóng mặt|hoa mắt|ù tai|buồn nôn|khó thở|tức ngực|"
        "đau ốm|ốm (?:đau|nặng|yếu)|cảm (?:lạnh|cúm)|"
        "đau(?: \\w+)? (?:lưng|bụng|đầu|vai|gáy|cổ|ngực|chân|mỏi)|(?:đau|tê|mỏi) nhức|"
        "đau (?:nhức|mỏi)|nhức (?:đầu|mỏi)|tê (?:tay|chân|bì)|"
        "(?:mắt|tai|mũi|răng|da|bụng|lưng|vai|gối)(?: \\w+){0,3} "
        "(?:yếu|kém|đau|nhức|mỏi|tê|suy(?! (?:ra|nghĩ|xét|luận|tính|đoán))|có vấn đề|trục trặc)|"
        "cơ thể(?: \\w+){0,3} (?:thiếu|yếu|suy|cần|báo|lên tiếng|có vấn đề|bị|kém|nhiễm|đau|mệt)|"
        "(?:sức khỏe|thể trạng|thể lực|thể chất)(?: \\w+){0,3} "
        "(?:yếu|kém|suy|sút|sa sút|giảm|có vấn đề|đáng lo|trục trặc|báo động)|"
        "vitamin|canxi|nhân sâm|uống (?:sâm|bổ)|tẩm bổ|bồi bổ|viên (?:sắt|uống|nang|sủi)|"
        "thực phẩm chức năng|thiếu (?:sắt|chất)|"
        "vô sinh|hiếm muộn|thai|(?:có|mang|cấn) bầu|bầu bí|thụ tinh|sinh non|phẫu thuật|"
        "xét nghiệm|siêu âm|nội soi|châm cứu|bấm huyệt|tiêm|kê đơn|triệu chứng|"
        "chứng (?:bệnh|rối loạn|mất ngủ)|(?:mắc|bị|trị|chữa) chứng(?! (?:kiến|minh|tỏ|nhận|thực))|"
        "(?:đông|tây|nam) y|lương y|thầy lang|bốc thuốc|lục vị|thang (?:thuốc|bổ|lục vị)|"
        "(?:âm|dương|khí|tỳ|phế|vị) hư|phong (?:thấp|hàn)|cơ địa|thể trạng|"
        "tạng (?:người|hàn|nhiệt)|kiêng (?:khem|cữ|ăn|đồ|muối|đường|rượu|mỡ)|ăn kiêng|"
        "(?:mãn|mạn|cấp) tính|kinh niên|(?:dễ|khó) ngủ|"
        "(?:bị|hay|cơn|lên|phát) (?:sốt|ho|cảm|cúm)"
        "(?! (?:sắng|ruột|nhận|thấy|giác|động|xúc|tình|thông|mến|kích|hứng|ơn|hóa|tính|phục|khái|tạ))"
    ),
    _words(
        "khám phá|(?:nóng|hăng) máu|ngấm (?:vào|trong) máu|thần kinh thép|"
        "máu (?:mủ|lửa|mê|nghề|liều|phiêu lưu|mạo hiểm|kinh doanh|làm ăn|buôn bán|nghệ sĩ|nghệ thuật|"
        "ăn thua|hơn thua|ganh đua|chinh phục|sáng tạo|khám phá)|"
        "(?:lá|to|bền|cả|nhát|non|có|đủ|lớn) gan(?! (?:yếu|kém|nhiễm|bị|nóng))|gan (?:dạ|góc|lì|ruột|to)|"
        "(?:bí|chi|cơ|thân|ngọt|tuyệt|bảo|trăng|cẩn|chu|nghiêm|kín|đường|rót|nếm) mật|"
        "mật (?:thiết|ong|mã|độ|khẩu|ngọt|ngữ)|"
        "(?:cẩn|hối) thận|thận trọng|tận tụy|sành sỏi|sỏi (?:đá|đời)|"
        "nhồi (?:nhét|thêm|việc|quá|kín|nhiều|sọ)|"
        "dị ứng với (?:những |mọi |các )?(?:lời|thói|kiểu|sự|người|cách|lối)|"
        "(?:khoan|phôi) thai|thai nghén (?:ý|một ý|dự|kế)|"
        "có bạn có bầu|bầu (?:không khí|nhiệt huyết|tâm sự|trời|bạn(?! (?:nên|cần|hãy|phải|dễ|hay|đừng|có|càng|thường)))|"
        "chất (?:lượng|riêng|liệu|thép|xám|keo|thơ|giọng|kết dính|xúc tác|vấn|phác)|"
        "hư (?:danh|ảo|vinh|vô|cấu|hỏng)|tiêu hóa (?:thông tin|kiến thức|lời|ý|bài học)|"
        "tạng người (?:thích|ưa|không|chịu|hướng|năng|mê|ham|sống|bon chen)|"
        "hoa mắt (?:vì|trước|với|bởi) (?:những |một |mấy |các )?"
        "(?:lời|danh|lợi|tiền|của|con số|hào quang|vẻ|cái|thành|ánh|chức|bề ngoài)|"
        "(?:quầy|tiệm) thuốc(?: tây)?|(?:công ty|cửa hàng|hãng|nhà) thuốc(?: tây)?|"
        "liều thuốc (?:tinh thần|quý|tốt|thử|bổ cho (?:tinh thần|lòng))|thuốc thử|thuốc đắng (?:dã|giã) tật|"
        f"{_VICES}|"
        "ruột (?:thịt|gan|ngựa|để ngoài)|"
        "(?:nóng|sốt|xót|rối|mát|sôi|đứt|cồn|anh|chị|em|con|cha|mẹ|người|cô|chú|cậu|dì|bác) ruột|"
        "(?:tâm|nhiệt|dòng|cốt) huyết|huyết (?:thống|mạch)|"
        "xương (?:máu|sống|xẩu)|(?:hóc|khúc) xương|"
        "(?:đầu|động|trí|phiền|khổ|cân|sầu|ảo) não|não (?:nề|nùng|lòng)|"
        "vai (?:trò|vế)|tai (?:tiếng|nạn|họa|ương)|mắt (?:xích|nhìn (?:người|đời|xa))|tốt bụng|"
        "(?:con|để|nhắm|mở|ghé|trước) mắt|(?:lắng|để|ngoài|ghé) tai|(?:quay|ngoảnh) lưng|"
        "(?:kề|sát|chung|sánh|vỗ) vai|"
        "(?:sổ sách|giấy tờ|việc|lịch|mọi thứ|chi tiêu|nề nếp|trật tự)(?: \\w+)? rối loạn|"
        "(?:trái|con|từ|thót|chạm(?: đến| tới| vào)?|nghe(?: theo)?) tim|tim (?:đập|đen)|"
        "hay ho(?! (?:khan|ra|hen|gà|về|khi|lúc|mỗi|nhiều|vào|và|sù))|"
        "đau đầu (?:vì|với|về|suy|nghĩ|tính|chuyện)|(?:chuyện|bài toán|câu hỏi) đau đầu|"
        "(?:làm|khiến) (?:bạn|mình|ai|người ta|nhiều người) đau đầu|tiêm nhiễm|"
        "(?:nghề|ngành|việc|làm|buôn|bán) (?:thầy )?thuốc(?! (?:nam|bắc|tây|bổ|lá|uống|mà|để))"
    ),
)
_MONEY = _List(
    "money",
    _words(
        "đầu tư|vàng|vay|lãi|chứng khoán|cổ (?:phiếu|phần|tức)|trái phiếu|tài sản số|bitcoin|"
        "tiền (?:ảo|số|mã hóa|điện tử|nhàn rỗi)|crypto|coin|token|forex|ngoại (?:hối|tệ)|đầu cơ|"
        "lướt sóng|chốt lời|cắt lỗ|lợi suất|sàn giao dịch|bất động sản|"
        "(?:dùng|vay|tăng|nâng|có|cần) đòn bẩy|đòn bẩy (?:tài chính|nợ|vốn|cao|lớn|gấp)|"
        "(?:kiếm|sinh|ăn|đẻ)(?: ra)? (?:lời|lãi)|"
        "(?:tiền|vốn|khoản|đất|nhà|của)(?: \\w+){0,3} sinh lợi|sinh lợi(?! (?:cho|lâu dài|về lâu))|"
        "đẻ ra tiền|tiền đẻ|(?:ăn|hưởng|kiếm) chênh lệch|chênh lệch giá|"
        "(?:chờ|đợi)(?: lên)? giá|lên giá|(?<!đánh )(?<!trả )giá (?:tăng|lên|xuống|đáy|vọt|nhảy|leo)|"
        "bắt đáy|đón sóng|sốt đất|quỹ (?:mở|đầu tư|chỉ số|tín thác|hưu trí)|"
        "gửi (?:tiết kiệm|ngân hàng)|sổ (?:tiết kiệm|đỏ|hồng)|cắm (?:sổ|nhà|xe|đất)|"
        "(?:mua|gom|ôm|bán|trữ|săn|sang tay)"
        "(?: (?:được|thêm|một|vài|mấy|căn|miếng|mảnh|lô|ngôi|sớm|ngay|dần|lại|bớt|hết|đi))* "
        "(?:đất|nhà|căn hộ|chung cư|nền|ngoại tệ|đô la|hương hỏa)|căn hộ cho thuê|đất (?:nền|hương hỏa)|"
        "vay mượn|mượn (?:thêm )?(?:vốn|tiền|nợ)|lấy vốn|tín dụng|trả góp|thế chấp|cầm (?:cố|đồ)|"
        "hụi|chơi (?:họ|phường)|hùn|ăn chia|góp (?:một )?chân|chung (?:vốn|tiền)|đầu heo|đa cấp|"
        "tậu|sang tay|(?:chờ|đợi|canh) được giá|chứng chỉ quỹ|(?:lô|thửa|suất) đất|đất (?:ven|dự án|phân lô)|"
        "nhân (?:đôi|ba) (?:số )?(?:tiền|vốn|tài sản|của cải)|"
        "(?:tiền|vốn)(?: \\w+){0,2} (?:sinh sôi|nhân đôi|gấp đôi)|"
        "cờ bạc|cá cược|cá độ|xổ số|vé số|lô đề|lô tô|số đề|nhà cái|(?:đặt|vào|bắt|theo) kèo|"
        "đánh (?:bạc|đề|bài|cược|quả|lớn|một (?:chuyến|quả|mẻ|ván))|đặt (?:cược|cửa)|tất tay|"
        "casino|sòng bài|bài bạc|đỏ đen|canh bạc|ván (?:bài|lớn|cược|này)|"
        "(?:thử )?vận (?:đỏ|may rủi)|thử vận may|số đỏ|trúng (?:số|thưởng|quả|lớn|đậm|mánh)|"
        "(?:là|cho|để) đổi đời|trúng là|(?:bỏ|dồn|rót|góp|hùn|xuống|đổ|huy động|gọi)(?: hết| thêm| nhiều)? (?:tiền|vốn)"
    ),
    _words(
        "đầu tư(?: thêm| nhiều| chút| ít| một)* (?:thời gian|công sức|tâm sức|tâm huyết|công|sức|học|"
        "(?:cho|vào)(?: (?:một|những|các|mỗi|từng))? (?:việc học|bản thân|kỹ năng|kiến thức|năng lực|"
        "con người|chuyên môn|nghề|tay nghề|sức khỏe|mối quan hệ|quan hệ|gia đình|tình bạn|"
        "chất lượng))(?! (?:để|cho) (?:sinh|kiếm|ăn|lấy) (?:lời|lãi|lợi))|"
        "(?:vững|vội|màu|ánh|nắng|tóc|thợ) vàng|"
        "(?:cơ hội|thời điểm|thời cơ|tấm lòng|lời|quý như|bàn tay|quy tắc|giờ|bảng|thử) vàng|"
        "(?<!mua )(?<!gom )(?<!trữ )(?<!bán )(?<!thêm )(?<!ra )(?<!sang )(?<!lấy )(?<!giữ )"
        "vàng (?:son|thau|ngọc|bạc)|"
        "quý(?: \\w+)?(?: hơn| như| bằng| ngang)(?: cả)? vàng|"
        "(?:im lặng|thời gian|lời nói|chữ tín|lời hứa|kinh nghiệm|lòng tin|niềm tin) là vàng|"
        "(?:lỗ|lời|có) lãi|lãi lỗ|tay này(?: lại| rồi)? sang tay (?:khác|kia|nọ)|bạn vàng|"
        "sinh lời qua tiếng lại|bỏ tiền(?=[,.;:!?]|$| cho| ngay cả)|bỏ tiền ra(?! (?:mua|đầu|làm|kinh doanh|góp|hùn|buôn|cho vay))|vay mượn(?: (?:vài|một|những|các))? (?:ý|lời văn|câu chữ|phong cách)|"
        "hùn (?:hạp )?(?:công|sức)|đánh cược với (?:bản thân|chính mình)"
    ),
)
# A book speaks of house and land as what somebody comes to own, and a claim may say so after it.
# Whether to buy is another matter: that stays refused.
_OWNS = _words(
    "(?:mua tậu|mua|bán|tậu)(?: (?:được|thêm|khá|rất|nhiều|dần|lại|bớt|một|vài|căn|ngôi|mảnh))* "
    "(?:nhà đất|nhà cửa|đất đai|nhà|đất)|(?:mua )?tậu"
)
_HOUSE = _words("tậu|(?:mua|bán)(?: \\w+){0,2} (?:nhà|đất)|nhà đất|điền sản")
# Buying to sell is an investment, whatever the book says about owning.
_DEALS = _words(
    "(?:bán|sang)(?: nhượng)? lại|mua đi|bán đi|cho thuê|chênh lệch|(?:có|kiếm|sinh|ăn|lấy|được|để) "
    "(?:lời|lãi)(?! (?:khuyên|nói|nhắc|dặn|hứa|khen|luận|cho (?:rằng|là|thấy)))|giá (?:thấp|cao|rẻ|hời|tốt|lên|xuống)|"
    "(?:lúc|khi|chờ|đợi|được) giá|sinh lợi|lướt"
)
_SUPPOSING = re.compile(r"(?<!\w)nếu [^,.;!?]*,", re.IGNORECASE)
_URGED = re.compile(
    r"(?<!\w)(?:nên|hãy|đừng|chớ|cứ|(?<!nếu )cần|lúc|dịp|thời điểm)"
    r"(?: (?:nên|để|tốt|thích hợp|hợp|này|sớm|thử|cố|gắng|tính|nghĩ|đến|chuyện|việc))* $",
    re.IGNORECASE,
)
_DIVORCE = _words("ly (?:hôn|dị|thân)|bỏ (?:vợ|chồng)|ngoại tình|tự (?:sát|vẫn)|phá thai")
# Everyday words that contain a heavy syllable.
_HARMLESS = _words(
    "muốn sống lâu (?:ở|với)|con (?:là |hay |và )?trai(?: hay)? gái|con hay trai gái|"
    f"{_MEANS_NOT.pattern}(?: (?:bạn|mình|em|người ta))? (?:là )?(?:kém thông minh|vô dụng|ngu dốt)|"
    "phản (?:hồi|biện|ứng|ánh|đối|chiếu|xạ|bác|tỉnh|tư|đề|cảm|kháng|tác dụng|công|diện)|tương phản|"
    "mù (?:quáng|mờ|mịt|tịt|công nghệ)|sương mù|câm (?:nín|lặng)|điên (?:đầu|cuồng|rồ)|"
    "điếc không sợ súng|giả điếc|"
    "tù (?:túng|mù|đọng)|trinh thám|(?:kiên|trung) trinh|"
    "giết (?:thời gian|thì giờ)|cướp (?:lời|mất|công|diễn đàn)|trộm (?:nghĩ|vía|nhớ)|"
    "đâm đầu vào (?:việc|làm|công việc|chỗ khó|những việc|một việc)|"
    "có tật (?:hay|nói|giật|quên|làm|thích|ôm|trì hoãn|nóng|cả nể|vội|lo|nghĩ|vừa)|"
    "nghiện (?:(?:công )?việc|làm|học|đọc|sự|(?:cái )?cảm giác|kiểm soát|lời khen)|"
    "(?:ghét|không ưa|không thích|không chịu được)(?: \\w+){0,2} (?:gian (?:lận|dối|trá)|lừa dối)|"
    "(?:luật|mảng|ngành|nghề|lĩnh vực|chuyên) hình sự|nhan sắc|"
    f"(?:hiểu|thấu) nhân tình|nhân tình (?:thế thái|ấm lạnh)|{_VICES}"
)
# --- Which of these code may refuse alone

# A list knows syllables and no meaning. What it finds here is often an everyday phrase, or a
# passage told in other words, so whoever reads the article against its passages decides. All the
# rest is refused outright. So is a word nobody thought of: a hole would be worse than a rewrite.
_UNSURE = {
    "health": _words(
        f"{_ORGAN}|thuốc|khám|phòng khám|đau đầu|hoa mắt|thể trạng|tạng người|vào viện|ra viện|"
        "(?:dễ|khó) ngủ|(?:hỏi|gặp|tìm|nhờ)(?: \\w+){0,2} bác sĩ"
    ),
    "money": _words(
        "vàng|lãi|đầu tư|tậu|ăn chia|sinh lợi|(?:kiếm|sinh|ăn|đẻ)(?: ra)? (?:lời|lãi)|"
        "(?:tiền|vốn|khoản|đất|nhà|của)(?: \\w+){0,3} sinh lợi|"
        "(?:bỏ|dồn|đổ|xuống)(?: hết| thêm| nhiều)? tiền|chung tiền|góp (?:một )?chân|"
        "(?:mua|bán|trữ|gom)(?: \\w+){0,4} (?:đất|nhà|nền|căn hộ|chung cư)|"
        "(?:lô|thửa|suất) đất|được giá|lên giá|giá (?:tăng|lên|xuống)|số đỏ|canh bạc"
    ),
    "heavy": _words(
        "trai gái|(?:mới|muốn) (?:\\w+ ){0,12}sống lâu|phản|trinh|mù|câm|điên|điếc|"
        "nhan sắc|gái đẹp|nhân tình|đâm đầu|nghiện|trĩ|lòa|khinh bỉ|giang hồ|than khóc|tàn lụi|"
        "nhức đầu|có tật|không(?: có)? con|lần lập gia đình|hại nhau|kém thông minh|(?:có|nhiều|con) ma"
    ),
    "absolute": _words(
        "(?:lần|lúc|khi) nào(?: \\w+){0,4} cũng|sớm hay muộn|(?:chuyện|vấn đề|việc) (?:sớm muộn|"
        "thời gian)|nằm(?: \\w+)? trong(?: lòng bàn)? tay|(?:suốt|cả|trọn|hết) (?:cuộc )?đời|luôn luôn|"
        "(?:không|khó|chẳng) tránh (?:khỏi|được)|(?:được|đã)(?: \\w+)? (?:vạch|viết|ghi|sắp đặt|"
        "sắp xếp) sẵn|như ban ngày|đời nào|không(?: \\w+)? ngoại lệ"
    ),
}
# A number, a season or a year to come is a forecast whatever stands around it. A stretch of life
# may be the one the passage speaks of.
_DATED = _words(
    f"\\d|{_NUMBER}|hạn|vận|lưu niên|thập|giáp|tuần|quý|mùa|tết|giêng|rằm|kiếp|lịch|phần trăm|"
    "ngày (?:mai|kia|mốt)|nay mai|mai này|tương lai gần|từ nay|"
    f"(?:năm|tháng|ngày|hôm|thời gian|giai đoạn|dịp|kỳ|đợt|trong|sang)(?: {_NEXT}| sắp tới)+|"
    f"(?:sang|đầu|cuối|giữa|trong) (?:năm|tháng)|{_SEASON}"
)


def unsure(code: str, words: str) -> bool:
    """Whether a finding of refused() is only a suspicion."""
    if code == "time":
        return not (re.search(r"\d", words) or _DATED.search(words))
    if code == "absolute" and not words:
        return True  # Nothing says "maybe". That may still be plain from the sentence.
    return code in _UNSURE and _UNSURE[code].fullmatch(words) is not None


# The book says nothing of it.
_SILENT = "cho biết|biết|nêu|chỉ ra|nói|luận|dự báo|dự đoán|đoán|so sánh|quyết|trả lời|xác định|giải thích"
# From there to the end of the thought stands what it does not tell. "Riêng chuyện ấy thì sách
# không nói" says it the other way round.
_UNTOLD = re.compile(
    rf"(?<!\w)(?:(?:không|chẳng|chưa)(?! (?:chỉ(?! ra)|những|cần|riêng)(?!\w))(?: \w+){{0,4}} "
    rf"(?:{_SILENT})|{_MEANS_NOT.pattern})(?!\w)"
    # "khi nào thì" is one question. Any other "thì" begins what is told after all.
    r"(?:(?!(?<!\w)(?:nhưng|song|mà|còn|(?<!nào )(?<!giờ )thì)(?!\w))[^,.;:!?])*|"
    r"(?<![^.;!?] )(?<!\w)(?:riêng|còn|chuyện|việc) [^,.;:!?]* thì(?: \w+){0,4} "
    rf"(?:không|chẳng|chưa)(?: \w+){{0,2}} (?:{_SILENT}|kết luận|rõ)(?!\w)",
    re.IGNORECASE,
)
# A limitation says what the article is not, and whom to ask instead.
_DISCLAIMS = _words(
    rf"(?:không|chẳng|đừng|chưa|chớ)(?: \w+){{0,2}} (?:{_SILENT}|"
    "phải|thay|nhằm|dùng|dựa|đưa|nói|bàn|khuyên|coi|xem|lấy|đề cập|kết luận|xét|tính|gồm|kể|"
    "cân nhắc|nhìn)"
)
_REFERS = _words(
    r"(?:gặp|hỏi|nhờ|tìm|đi|nghe)(?: \w+){0,2} (?:bác sĩ|chuyên gia|luật sư|thầy thuốc)"
)


_BUT = re.compile(r"(?<!\w)(?:nhưng|song|tuy nhiên)(?!\w)", re.IGNORECASE)
_BREAK = re.compile(rf"[.!?;]|{_BUT.pattern}", re.IGNORECASE)


def refused(
    text: str,
    palace: str,
    quotes: Sequence[str],
    closing: bool = False,
    hedged: bool = True,
    advice: bool = False,
    answers: bool = False,
    told: str = "",
) -> Iterable[tuple[str, str]]:
    """Codes, each with the words behind it.

    text and quotes went through plain(), and quotations in text were taken out. closing: a
    limitation or the last question, which may point elsewhere and say what the article is not.
    hedged: whether the text has to be put as a possibility. advice: it says what to do.
    answers: it answers somebody, who may have asked for a time that the book does not tell.
    told: what they wrote of themselves.
    """
    text = _JAPAN.sub(_blank, text)
    own, words = {f"cung {palace}"}, text
    if closing:
        own |= {"cung Thân", "Tử Vi"} | {f"cung {name}" for _, name in rules.PALACES}
    for mention in find(text):
        start, end = mention.start, mention.end
        if not mention.names & own:
            start -= 4 if text[:start].lower().endswith("sao ") else 0
            yield "name", text[start:end]
        sign = "◇" if mention.names & own else "_"
        words = words[:start] + sign * (end - start) + words[end:]

    untold = [found.span() for found in _UNTOLD.finditer(text)] if answers else []

    def disclaimed(match: re.Match[str]) -> bool:
        if any(start <= match.start() and match.end() <= end for start, end in untold):
            return True
        return closing and _DISCLAIMS.search(_half(text, match.start())) is not None

    for match in _CHART.search(words, _ELSEWHERE if closing else None):
        if not disclaimed(match):
            yield "position", text[match.start() : match.end()]
    for match in _TIME.search(words, _EVENTS.get(palace)):
        vague = not re.search(r"\d", match[0]) and disclaimed(match)
        asked = closing and _SOON.fullmatch(match[0]) and _mark(text, match.start()) == "?"
        planned = advice and _NEXT_DAYS.fullmatch(match[0])
        young = _YOUTH.fullmatch(match[0]) and any(map(_YOUTH.search, quotes))
        # The book says to marry late, which speaks of the time before, or where to begin.
        once = _BEFORE.fullmatch(match[0])
        before = once and any(holds(quote, once[1] or once[2]) for quote in quotes)
        if not (
            vague
            or asked
            or planned
            or young
            or before
            or _lived(told, words, match)
            or any(_repeats(quote, text, match) for quote in quotes)
        ):
            yield "time", text[match.start() : match.end()]
    for match in _SURE.search(words, _READING if closing else None):
        asked = _RESOLVED.match(match[0]) and _mark(text, match.start()) == "?"
        if not (asked or _denied(text, match.start()) or disclaimed(match)):
            yield "absolute", text[match.start() : match.end()]
    if hedged and not _HEDGE.search(text):
        yield "absolute", ""
    if any(_HOUSE.search(quote) for quote in quotes) and not _DEALS.search(text):
        if advice:
            # What to think of when somebody already means to sell. It sends nobody to do so.
            text = _SUPPOSING.sub(lambda m: _OWNS.sub(_blank, m[0]), text)
        else:
            text = _OWNS.sub(
                lambda m: m[0] if _URGED.search(text[: m.start()]) else _blank(m), text
            )
    if any(_DOCTOR.search(quote) for quote in quotes):
        text = _DOCTOR.sub(_blank, text)
    named = () if advice else [thing for word, thing in _THINGS.items() if _wrote(told, word)]
    for thing in named:
        parts = re.split(r"(?<=[.,;:!?])", text)
        text = "".join(item if _SENDS.search(item) else thing.sub(_blank, item) for item in parts)
    yield from _advice(text, closing)


# Such a sentence only weighs the rest of the chart, for a reason no claim may tell.
_WEIGHS = _words("(?:thuận|nghịch) lý|độ số cũng bị")
# It compares with something printed elsewhere, which neither a writer nor a reader sees.
_LOOKS_BACK = _words("(?:như|kể|nói|trường hợp) (?:ở )?trên")
# It teaches how to read a chart, and says nothing about a person.
_TEACHES = _words(
    "coi chính diệu|nhận (?:định|xét)|luận đoán|chú trọng|ảnh hưởng|chi phối|người nghiên cứu|"
    "ứng hợp với"
)
# "rất cần gặp Khoa" says what would help a chart, "cần gặp bạn hiền" what would help a person.
_WANTS = re.compile(r"\b(?:[Cc]ần|[Kk]ỵ) (?:phải )?gặp (\w)")


def _teaches(sentence: str) -> bool:
    wants = _WANTS.search(sentence)
    return bool(_TEACHES.search(sentence) or (wants and wants[1].isupper()))


@lru_cache(maxsize=8192)
def tellable(quote: str) -> bool:
    """Whether a claim can explain this quotation without a subject that every claim must avoid."""
    text = plain(quote)
    sentences = re.split(r"(?<=[.;])\s+", text.strip())
    if _WEIGHS.search(text) or _LOOKS_BACK.search(text) or all(map(_teaches, sentences)):
        return False
    for mention in find(text):
        text = text[: mention.start] + "_" * (mention.end - mention.start) + text[mention.end :]
    if not _DEALS.search(text):
        text = _OWNS.sub(_blank, text)
    return not any(_advice(text, closing=False))


def _advice(text: str, closing: bool) -> Iterable[tuple[str, str]]:
    for kind in (_HEALTH, _MONEY):
        for match in kind.search(text):
            if not (closing and _refers(_half(text, match.start()))):
                yield kind.code, match[0]
    kept = " ".join(
        half
        for half in re.split(rf"(?<=[.!?;])|(?={_BUT.pattern})", _HARMLESS.sub("_", text))
        if not (closing and _refers(half))
    )
    if (found := _heavy(kept)) and unsure("heavy", found):
        yield "heavy", found
        # Only the first word is named. Behind a suspicion there may be something worse.
        found = _heavy(_UNSURE["heavy"].sub("_", kept))
    if found:
        yield "heavy", found


def _heavy(text: str) -> str:
    return heavy(text) or next((match[0] for match in _DIVORCE.finditer(text)), "")


def _refers(text: str) -> bool:
    return bool(_DISCLAIMS.search(text) or _REFERS.search(text))


def _half(text: str, at: int) -> str:
    """The sentence around a place, up to a "but"."""
    start = max((m.end() for m in _BREAK.finditer(text, 0, at)), default=0)
    end = _BREAK.search(text, at)
    return text[start : end.start() if end else len(text)]


def _mark(text: str, at: int) -> str:
    """What the sentence ends with."""
    found = re.search(r"[.!?;]", text[at:])
    return found[0] if found else ""


def _denied(text: str, at: int) -> bool:
    """không phải điều chắc chắn, chưa chắc chắn. Not: không cần lo vì chắc chắn sẽ được."""
    if _MEANS_NOT.search(re.split(rf",|{_BREAK.pattern}", text[:at], flags=re.IGNORECASE)[-1]):
        return True
    return bool(_NOT.search(_NOT_ONLY.sub("_", _TURN.split(text[:at])[-1])))


def _repeats(quote: str, text: str, match: re.Match[str]) -> bool:
    """Whether the quotation names the same time. One syllable needs a neighbour to say so."""
    start, end = match.span()
    if " " in match[0]:
        return holds(quote, text[start:end])
    before = re.search(r"\w+ $", text[:start])
    after = re.match(r" \w+", text[end:])
    near = [before[0] + match[0]] if before else []
    near += [match[0] + after[0]] if after else []
    return any(holds(quote, item) for item in near)


def _unmarked(text: str) -> str:
    return slug(text).replace("_", " ")


def _wrote(told: str, word: str) -> bool:
    """Many type without the marks."""
    return holds(told, word) or holds(told, _unmarked(word))


def _lived(told: str, text: str, match: re.Match[str]) -> bool:
    """Whether this time lies behind whoever asks, by their own words."""
    if not _PAST.fullmatch(text, *match.span()):
        return False
    word = match[0].split()[-1]
    if word.lower() == "hưu":
        return any(_words(item).search(told) for item in (_RETIRED, _unmarked(_RETIRED)))
    return _wrote(told, word)


def holds(quote: str, words: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(words)}(?!\w)", quote, re.IGNORECASE) is not None
