"""Which half of a statement is about the person a chart was cast for.

Every sentence here is made up. None of them is Tử Vi knowledge.
"""

import pytest

from src.domain.knowledge.sexes import theirs


@pytest.mark.parametrize(
    ("text", "male", "female"),
    [
        ("Trai lấy vợ khéo, gái lấy chồng vui tính.",
         "Trai lấy vợ khéo, (…).", "(…), gái lấy chồng vui tính."),
        ("Trai lấy vợ khéo. Gái lấy chồng vui tính. Nhà yên ấm.",
         "Trai lấy vợ khéo. (…) Nhà yên ấm.", "(…) Gái lấy chồng vui tính. Nhà yên ấm."),
        # What stands before the halves and after them is said of both.
        ("Phủ đồng cung: hay đi xa, đàn ông nhờ bạn còn đàn bà nhờ anh em. Về sau khá giả.",
         "Phủ đồng cung: hay đi xa, đàn ông nhờ bạn còn (…). Về sau khá giả.",
         "Phủ đồng cung: hay đi xa, (…) còn đàn bà nhờ anh em. Về sau khá giả."),
        ("Trai lấy vợ khéo, gái lấy chồng hiền, cả hai đều vui.",
         "Trai lấy vợ khéo, (…), cả hai đều vui.", "(…), gái lấy chồng hiền, cả hai đều vui."),
        ("Lấy nhau sớm, trai hay nể vợ.", "Lấy nhau sớm, trai hay nể vợ.", "Lấy nhau sớm, (…)."),
        ("Tất trai thì nể vợ, gái thì nể chồng.",
         "Tất trai thì nể vợ, (…).", "Tất (…), gái thì nể chồng."),
        # Said of the other half of mankind alone, it says nothing to this one.
        ("Trai lấy vợ khéo.", "Trai lấy vợ khéo.", None),
        ("Phủ đồng cung: gái lấy chồng xa.", None, "Phủ đồng cung: gái lấy chồng xa."),
        # Nobody else is spoken of, so what follows is about them still.
        ("Vui tính. Đàn bà hay đi xa. Sau này về quê.",
         "Vui tính. (…)", "Vui tính. Đàn bà hay đi xa. Sau này về quê."),
        ("Đàn ông hay đi xa. Các tuổi khác ở gần.", "Đàn ông hay đi xa. Các tuổi khác ở gần.", None),
        # A slip of the press.
        ("Trại lấy vợ khéo, gái lấy chồng hiền.",
         "Trại lấy vợ khéo, (…).", "(…), gái lấy chồng hiền."),
    ],
)  # fmt: skip
def test_each_reads_the_half_about_them(text: str, male: str | None, female: str | None) -> None:
    assert (theirs(text, "male"), theirs(text, "female")) == (male, female)


@pytest.mark.parametrize(
    "text",
    [
        "Hay lo xa.",
        # Kin, both at once, or a word that only sounds like it.
        "Con trai nhiều hơn con gái.",
        "Anh em trai ít hơn chị em gái.",
        "Trai hay gái đều muộn lập gia đình.",
        "Mến người đàn bà hiền.",
        "Ra ngoài có gái theo.",
        "Đàn ông con trai trong họ hay đi xa.",
        "Vợ nên là con gái trưởng.",
        "Có tiếng về chuyện trai gái.",
        "Gan dạ như đàn ông, về sau khá giả.",
    ],
)
def test_what_is_said_of_both_or_of_others_stays_whole(text: str) -> None:
    assert theirs(text, "male") == theirs(text, "female") == text
