"""Word lists for praise, warning and care, on made-up sentences."""

import pytest

from src.domain.knowledge.tone import care, polarity


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("được hưởng giàu sang và sống lâu.", "tot"),
        ("suốt đời vất vả, hay mắc tai họa.", "xau"),
        ("lúc trẻ vất vả, về già sung túc.", "lan"),
        ("nên chuyên về công nghệ.", "khong_ro"),
        # A denied word turns around, a denied escape does not.
        ("chẳng mấy khi được xứng ý toại lòng.", "xau"),
        ("không đáng lo ngại.", "tot"),
        ("tránh được tai họa.", "tot"),
        ("khó tránh được tai họa.", "xau"),
        ("không những giàu có, lại còn sống lâu.", "tot"),
        # The denial ends with its clause.
        ("không thích đi xa, được giàu sang.", "tot"),
        # Praise that hangs on one more condition is no praise yet.
        ("cần phải gặp nhiều sao sáng sủa tốt đẹp mới được giàu sang.", "khong_ro"),
        ("chỉ có tu hành mới được hưởng phúc.", "khong_ro"),
        ("vất vả mới có tiền, phải đi xa mới đủ ăn, về già mới sung túc.", "lan"),
        # "If not this, then that" names two outcomes, it denies neither.
        ("nếu không cùng khổ cô đơn, chắc chắn là yểu tử.", "xau"),
        ("nếu không có uy quyền hiển hách, tất là bậc triệu phú.", "tot"),
        ("nếu chân tay không bị thương tàn, cũng hay mắc tai nạn.", "xau"),
        ("rất cần có sao cứu giải. Nếu không rất đáng lo ngại.", "xau"),
        # Advice to avoid something is still a warning.
        ("nên muộn lập gia đình để tránh những sự dở dang.", "xau"),
        ("khó tránh thoát được tai họa.", "xau"),
        ("phải lấy kế mới tránh được mấy độ buồn thương.", "xau"),
        ("không yểu tử thì cũng cô đơn.", "xau"),
        ("trong đời vui ít buồn nhiều.", "xau"),
        ("ít khi mắc tai nạn.", "tot"),
        ("lúc trẻ nghèo túng, về già khá giả.", "lan"),
        ("có quyền cao chức trọng, uy danh lừng lẫy.", "tot"),
        ("nếu không khắc cha mẹ, tất phải khắc vợ khắc con.", "xau"),
        ("rất tốt đẹp.", "tot"),
        # Words about the stars say nothing about the person.
        ("cần có Chính diệu sáng sủa tốt đẹp tọa thủ.", "khong_ro"),
        ("dù gặp nhiều sao mờ ám xấu xa cũng vẫn giàu có.", "tot"),
        # Parts of other words.
        ("có thời gian nghỉ, dáng yểu điệu.", "khong_ro"),
        ("tính gian trá.", "xau"),
    ],
)
def test_polarity(text: str, expected: str) -> None:
    assert polarity(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Cung Mệnh có Liêm Trinh tọa thủ, là người ngay thẳng.", []),
        ("Bệnh, Tử đồng cung: nên đi xa.", []),
        ("Bệnh tật liên miên.", ["suc_khoe"]),
        ("hay bị giam cầm và chết sớm.", ["cai_chet", "phap_luat"]),
        ("tất khắc hại chồng con.", ["gia_dinh"]),
        ("là kẻ dâm đãng.", ["tinh_duc"]),
        ("đi chơi lâu, có thời gian nghỉ.", []),
        ("hay mắc tai nạn xe cộ.", ["tai_nan"]),
        ("gặp tai họa khủng khiếp.", ["tai_nan"]),
        ("là kẻ gian xảo, bất lương.", ["nhan_pham"]),
        ("suốt đời cùng khổ, phải đi ăn xin.", ["khon_cung"]),
        ("nên tuổi thọ bị chiết giảm.", ["cai_chet"]),
        # The degree of the chart is cut here, not a life.
        ("độ số cũng bị chiết giảm một phần.", []),
        # One edition prints "thế" for "thể". A slip of the press does not make it harmless.
        ("nên không thế sống lâu.", ["cai_chet"]),
        ("hay vướng chuyện kiện cáo.", ["phap_luat"]),
        ("tất có ám tật.", ["suc_khoe"]),
        ("mang tật ở tay, thận hư.", ["suc_khoe"]),
        ("lâm cảnh nguy khốn vì súng đạn.", ["tai_nan"]),
        ("ra đường dễ bị đánh đập.", ["tai_nan"]),
        ("suốt đời khốn khổ.", ["khon_cung"]),
        # Nobody pays to read that they are ugly, stupid or low.
        ("thân hình thô xấu, răng xấu.", ["nhan_pham"]),
        ("tính hiền nhưng kém thông minh.", ["nhan_pham"]),
        ("là người nghèo hèn, ăn nói thô lỗ.", ["nhan_pham"]),
        ("là hạng tham quan, làm giàu phi nghĩa.", ["nhan_pham"]),
        ("là người hoang đàng, tàn nhẫn.", ["nhan_pham"]),
        ("tính biến lận.", ["nhan_pham"]),
        ("ví như ngọc có vết.", ["tinh_duc"]),
        # An ordinary setback or fault of temper stays visible.
        ("công danh trắc trở, thăng giáng thất thường.", []),
        ("tính nóng nảy, hay ghen và có phần kiêu căng.", []),
        ("không kém phần thông minh, dáng người cao.", []),
        ("xông pha chỗ nguy hiểm mà nên việc.", []),
    ],
)
def test_care(text: str, expected: list[str]) -> None:
    assert care(text) == expected
