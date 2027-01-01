"""Tables of Bát Tự. Every table has a row B… in docs/tuvi/knowledge-register.md; none is verified.

Stems and branches are indexes into lunar.STEMS and lunar.BRANCHES.
"""

from typing import Final

from src.domain.tuvi_rules import GENERATES, NAP_AM, OVERCOMES

# B03. Element of each stem, Giáp to Quý. Even indexes are Dương, odd ones Âm.
STEM_ELEMENTS: Final = (
    "Mộc", "Mộc", "Hỏa", "Hỏa", "Thổ", "Thổ", "Kim", "Kim", "Thủy", "Thủy",
)  # fmt: skip

# B04. Hidden stems of each branch, Tý to Hợi. The first one is the main qi and gives the
# branch its element.
HIDDEN_STEMS: Final = (
    (9,), (5, 9, 7), (0, 2, 4), (1,), (4, 1, 9), (2, 6, 4),
    (3, 5), (5, 3, 1), (6, 8, 4), (7,), (4, 7, 3), (8, 0),
)  # fmt: skip

# B05. Relations between two stems.
STEM_COMBINES: Final = ((0, 5), (1, 6), (2, 7), (3, 8), (4, 9))
STEM_CLASHES: Final = ((0, 6), (1, 7), (2, 8), (3, 9))

# B06. Relations between branches.
SIX_COMBINES: Final = ((0, 1), (2, 11), (3, 10), (4, 9), (5, 8), (6, 7))
CLASHES: Final = ((0, 6), (1, 7), (2, 8), (3, 9), (4, 10), (5, 11))
HARMS: Final = ((0, 7), (1, 6), (2, 5), (3, 4), (8, 11), (9, 10))
TRINES: Final = (
    ((8, 0, 4), "Thủy"), ((5, 9, 1), "Kim"), ((2, 6, 10), "Hỏa"), ((11, 3, 7), "Mộc"),
)  # fmt: skip
SEASONS: Final = (
    ((11, 0, 1), "Thủy"), ((2, 3, 4), "Mộc"), ((5, 6, 7), "Hỏa"), ((8, 9, 10), "Kim"),
)  # fmt: skip
# Any two different branches of one group punish each other.
PUNISHMENTS: Final = ((2, 5, 8), (1, 10, 7), (0, 3))
# The same branch twice.
SELF_PUNISHMENTS: Final = (4, 6, 9, 11)


def nap_am(stem: int, branch: int) -> tuple[str, str]:
    """Name and element of the sound of a stem and branch pair."""
    return NAP_AM[(6 * stem - 5 * branch) % 60 // 2]


def ten_god(day_stem: int, other: int) -> str:
    """B07. What another stem is to the day stem."""
    me, it = STEM_ELEMENTS[day_stem], STEM_ELEMENTS[other]
    same = day_stem % 2 == other % 2
    if it == me:
        return "Tỷ Kiên" if same else "Kiếp Tài"
    if GENERATES[me] == it:
        return "Thực Thần" if same else "Thương Quan"
    if OVERCOMES[me] == it:
        return "Thiên Tài" if same else "Chính Tài"
    if OVERCOMES[it] == me:
        return "Thất Sát" if same else "Chính Quan"
    return "Thiên Ấn" if same else "Chính Ấn"
