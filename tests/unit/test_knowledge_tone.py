"""Word lists for praise, warning and care, on made-up sentences."""

import pytest

from src.domain.knowledge.tone import care, mild, polarity


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("được hưởng giàu sang và sống lâu.", "tot"),
        ("suốt đời vất vả, hay mắc tai họa.", "xau"),
        ("lúc trẻ vất vả, về già sung túc.", "lan"),
        ("nên chuyên về công nghệ.", "khong_ro"),
        # A denied word turns around, a denied escape does not.
        ("chẳng mấy khi được toại lòng.", "xau"),
        ("không đáng lo ngại.", "tot"),
        ("tránh được tai họa.", "tot"),
        ("khó tránh được tai họa.", "xau"),
        ("không những giàu có, lại còn sống lâu.", "tot"),
        # The denial ends with its clause.
        ("không thích đi xa, được giàu sang.", "tot"),
        # Praise that hangs on one more condition is no praise yet.
        ("cần phải gặp nhiều sao tốt đẹp mới được giàu sang.", "khong_ro"),
        ("chỉ có đi xa mới được hưởng phúc.", "khong_ro"),
        ("vất vả mới có tiền, phải đi xa mới đủ ăn, về già mới sung túc.", "lan"),
        # "If not this, then that" names two outcomes, it denies neither.
        ("nếu không vất vả cô đơn, chắc hẳn là yểu tử.", "xau"),
        ("nếu không có uy quyền, tất là người giàu có.", "tot"),
        ("nếu chân tay không bị thương tàn, cũng hay mắc tai nạn.", "xau"),
        ("nên có bạn giúp đỡ. Nếu không rất đáng lo ngại.", "xau"),
        # Advice to avoid something is still a warning.
        ("nên muộn lập gia đình để tránh những sự dở dang.", "xau"),
        ("khó tránh thoát được tai họa.", "xau"),
        # One copy leaves the mark out.
        ("khó tranh được tai họa.", "xau"),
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
        # A helping hand denies nothing.
        ("dễ gặp người giúp đỡ về tiền bạc hoặc nâng đỡ khi làm ăn.", "tot"),
        ("được đỡ vất vả.", "tot"),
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
        ("gái sát chồng.", ["gia_dinh"]),
        # One copy has the wrong mark.
        ("gái sát chổng.", ["gia_dinh"]),
        ("là kẻ dâm đãng.", ["tinh_duc"]),
        ("đi chơi lâu, có thời gian nghỉ.", []),
        ("hay mắc tai nạn xe cộ.", ["tai_nan"]),
        ("gặp tai họa khủng khiếp.", ["tai_nan"]),
        ("là kẻ gian xảo, bất lương.", ["nhan_pham"]),
        ("suốt đời cùng khổ, phải đi ăn xin.", ["khon_cung"]),
        ("nên tuổi thọ bị chiết giảm.", ["cai_chet"]),
        # The degree of the chart is cut here, not a life.
        ("độ số bị chiết giảm một phần.", []),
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
        ("Sinh nhiều nuối ít, con không ở gần cha mẹ lâu được.", ["cai_chet"]),
        ("là người vô dụng, bỏ đi.", ["nhan_pham"]),
        ("nên suốt đời cô đơn sầu khổ.", ["khon_cung"]),
        ("tính hay chán nản, làm việc gì cũng thất bại.", ["khon_cung"]),
        ("hung họa liên miên, khó giữ tiền.", ["khon_cung"]),
        ("chỉ có tu hành mới mong yên ổn.", ["khon_cung"]),
        ("sớm biết tu hành thì yên ổn.", []),
        ("mới ra làm ăn hay bị thất bại.", []),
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


@pytest.mark.parametrize(
    ("label", "texts"),
    [
        # Death, and children lost.
        (
            "cai_chet",
            [
                "Mẹ mất trước cha.",
                "hai thân một còn một mất.",
                "anh em một mất một còn.",
                "nếu không tử biệt cũng khó gần nhau.",
                "Tự sát.",
                "Khó nuôi con đầu lòng.",
                "sinh nhiều nuôi ít.",
                "Sinh ba lần, sau nuôi được một.",
                "sau cũng chỉ còn hai con.",
                "sinh nhiều cũng không nuôi được.",
                "đàn bà hay sẩy thai.",
                "vài lần hữu sinh vô dưỡng.",
                "lúc nhắm mắt không ở quê nhà.",
            ],
        ),
        # No children, and a family broken up.
        (
            "gia_dinh",
            [
                "Tuyệt tự.",
                "tất bị tuyệt dòng dõi.",
                "Không có con.",
                "lo về đường hiếm muộn.",
                "Hình khắc, nên lập gia đình muộn.",
                # Slips of the press: "bình" for "hình", "khác" for "khắc".
                "mới tránh được mọi bình khắc.",
                "tất bị hình khác.",
                "sớm khắc một trong hai thân.",
                "sớm lìa bỏ một trong hai thân.",
                "Cha mẹ bỏ nhau.",
                "dễ đi đến chỗ chia ly.",
                "họ hàng ly tán.",
                "hai ba lần lập gia đình.",
                "nên lập gia đình muộn để tránh mấy độ buồn thương.",
                "có anh chị em dị bào.",
                "anh em cùng cha khác mẹ.",
                "anh em cùng mẹ khác cha.",
                "thường có ngoại tình.",
                "đa mang lẽ mọn.",
                "có con riêng.",
                "trai hại vợ.",
            ],
        ),
        (
            "suc_khoe",
            [
                "phải mang cố tật.",
                "có người bị hình thương.",
                "Đau mắt, nhức đầu.",
                "Kình, Kỵ: đau đầu.",
                "mắt rất kém.",
                "Ho lao.",
                "hay ho vặt, phổi yếu.",
                "hay cảm sốt.",
                "thận suy, xấu máu.",
                "môi có tỳ vết.",
                "nhiều mụn nhọt.",
                "sức khỏe của mẹ suy kém.",
                "bộ tiêu hóa không được lành mạnh.",
                "hay bị lòa.",
                "đàn bà sinh đẻ khó khăn.",
            ],
        ),
        (
            "tinh_duc",
            [
                "đắm mê sắc dục.",
                "chị em có người lẳng lơ.",
                "trong nhà có chuyện loạn luân.",
                "có người chửa hoang.",
                "ưa việc trăng gió.",
                "hay theo trai.",
                "đi lại với nhau trước khi cưới.",
                "Di tinh.",
            ],
        ),
        (
            "tai_nan",
            [
                "bị thương.",
                "bị kẻ khác đâm chém.",
                "hay bị sét đánh.",
                "Chó dại cắn.",
                "phỏng nước hay phỏng lửa.",
            ],
        ),
        (
            "nhan_pham",
            [
                "là người bất chính.",
                "có người du đãng.",
                "con bất hiếu.",
                "là phá gia chi tử.",
            ],
        ),
    ],
)
def test_heavy_words_of_the_family_chapters(label: str, texts: list[str]) -> None:
    assert [text for text in texts if label not in care(text)] == []


@pytest.mark.parametrize(
    "text",
    [
        # Setbacks a reader can be told about.
        "Vợ chồng bất hòa.",
        "Anh chị em xa cách nhau.",
        "sớm xa cách cha mẹ.",
        "có con nuôi hiếu thảo.",
        "Muộn sinh con, ba con.",
        "phá tán tổ nghiệp, về sau sa sút.",
        "hay mắc thị phi, suốt đời phiêu bạt.",
        "con cái xung khắc với cha mẹ.",
        "họ hàng hiếm người.",
        # The same syllables in other phrases.
        "Hai hành tương khắc, thật khó khắc phục.",
        "sẽ mất hẳn ảnh hưởng cứu giải.",
        "được trước mất sau.",
        "không có con đường nào khác.",
        "lao tâm khổ tứ, sự nghiệp lớn lao.",
        "sốt sắng giúp người, tiếng tăm sáng lòa.",
        "hình dáng khác thường.",
        "chuyên về doanh thương.",
        "Cây trong vườn bị sét đánh.",
        "họ hàng hay đi lại với nhau.",
        "buổi đầu khó khăn, về sau nuôi được chí lớn.",
        "Hai con gái, ba con trai.",
        "rất khó nuôi súc vật.",
        "sớm khắc phục được trở ngại.",
        "con gái theo nghề của cha.",
        "không chịu nhắm mắt trước chỗ yếu.",
        "Sổ sách hay làm đau đầu, nên nhờ người khác.",
    ],
)
def test_ordinary_setbacks_and_look_alikes_carry_no_label(text: str) -> None:
    assert care(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("muộn sinh con mới dễ nuôi.", ["cai_chet"]),
        ("may mắn lắm mới có hai con.", ["cai_chet"]),
        ("sớm xa cách một trong hai thân.", ["cai_chet"]),
        ("Nhà hay bị cháy.", ["tai_nan"]),
        ("Trong nhà có ma quái ẩn náu.", ["tai_nan"]),
        ("Nhà cũ đã một lần bị cháy.", ["tai_nan"]),
        ("Nhà rất nhiều ma.", ["tai_nan"]),
        # A copy prints "chiết" for "chết".
        ("Về sau chiết ở xa nhà.", ["cai_chet"]),
        ("suốt đời phải than khóc.", ["cai_chet"]),
        # A long life that waits for something says how short it would be without.
        ("Nên đi xa mới mong được yên thân và sống lâu.", ["cai_chet"]),
        ("Muốn sống lâu thì nên đi xa.", ["cai_chet"]),
        ("Được yên thân, sống lâu.", []),
        ("Nhà nhiều mai vàng.", []),
        # Plain words that share a few letters with them.
        ("đông con, con nào cũng dễ nuôi.", []),
        ("về già mới tìm được chốn nương thân.", []),
        ("xa cách anh em.", []),
        ("nhà có mai vàng trước sân.", []),
    ],
)
def test_the_loss_of_kin_and_frights_of_the_house(text: str, expected: list[str]) -> None:
    assert care(text) == expected


@pytest.mark.parametrize(
    ("text", "left"),
    [
        # Nothing heavy, nothing cut.
        ("Đi xa thì gặp may. Hay được giúp đỡ.", "Đi xa thì gặp may. Hay được giúp đỡ."),
        ("Hay gặp phiền lòng khi ra ngoài. Sau này chết ở nơi khác.",
         "Hay gặp phiền lòng khi ra ngoài. (…)"),
        ("Đồng cung: giảm thọ. Phải làm ăn ở nơi khác. Họ hàng ly tán.",
         "Đồng cung: (…) Phải làm ăn ở nơi khác. (…)"),
        ("Vợ hay ghen; chồng ngoại tình.", "Vợ hay ghen; (…)"),
        # Heavy from end to end.
        ("Hay mắc tai nạn. Sau này chết ở nơi khác.", ""),
        # One sentence is not cut in two: its halves explain each other.
        ("Hay gặp phiền lòng, lúc chết ở nơi khác.", ""),
        # What leans on the part that is gone goes with it.
        ("Sớm khắc mẹ. Nếu không, cha mẹ cũng ít gặp nhau. Nhà thiếu hòa khí.",
         "(…) Nhà thiếu hòa khí."),
        ("Mắc bệnh khó chữa. Nên cần đi xa mới yên. Vì vậy phải chăm chỉ.", ""),
        # Praise that the heavy part takes back would be a lie on its own.
        ("Được hưởng giàu sang. Nhưng về già tù tội.", ""),
        ("Họ hàng khá giả. Song có nhiều người chết trẻ. Nhà cửa đẹp đẽ.", "(…) Nhà cửa đẹp đẽ."),
        # A condition inside may belong to either part.
        ("Mang tật trong mình. Trong trường hợp này, có nhiều sao tốt đẹp thì khéo tay.", ""),
        ("Hay mắc tai nạn. Tuổi Thìn gặp cách này thì được giúp đỡ.", ""),
        ("Hay mắc tai nạn. Cung Mệnh có Thiên Lương thì được giúp đỡ.", ""),
        ("Có con chết sớm. về sau thường ở xa cha mẹ.", ""),
        # The same words with a slip of the press.
        ("Mắc bệnh khó chữa. Chí có đi xa mới được yên thân.", ""),
        ("Mắc bệnh khó chữa. Không những thế, lúc trẻ lại rất vất vả.", ""),
        # Too little is left to say anything.
        ("Bất hòa. Sau này chết ở nơi khác.", ""),
    ],
)  # fmt: skip
def test_only_the_heavy_sentences_of_a_statement_are_left_out(text: str, left: str) -> None:
    assert mild(text) == left
    assert not care(left)
