"""Rule tables for the base chart: traditional Vietnamese Tam Hợp placement (D04, option 3).

Data only. Branch indexes run Tý=0 to Hợi=11, stem indexes Giáp=0 to Quý=9.
Tables follow the rules commonly used in Vietnam. None has been compared with a printed book
or signed off by an expert, hence the "dev" version and the unverified status the engine
attaches to every chart. docs/tuvi/knowledge-register.md lists every table, what it was
cross-checked against and where sources disagree. Points where schools differ are named
options.
"""

from typing import Final

RULES_VERSION: Final = "tamhop-vn-0.1-dev"

PALACES: Final = (
    ("menh", "Mệnh"),
    ("phu_mau", "Phụ Mẫu"),
    ("phuc_duc", "Phúc Đức"),
    ("dien_trach", "Điền Trạch"),
    ("quan_loc", "Quan Lộc"),
    ("no_boc", "Nô Bộc"),
    ("thien_di", "Thiên Di"),
    ("tat_ach", "Tật Ách"),
    ("tai_bach", "Tài Bạch"),
    ("tu_tuc", "Tử Tức"),
    ("phu_the", "Phu Thê"),
    ("huynh_de", "Huynh Đệ"),
)

ELEMENTS: Final = ("Kim", "Mộc", "Thủy", "Hỏa", "Thổ")
# Sixty-year cycle in pairs, from Giáp Tý and Ất Sửu.
NAP_AM: Final = (
    ("Hải Trung Kim", "Kim"), ("Lư Trung Hỏa", "Hỏa"), ("Đại Lâm Mộc", "Mộc"),
    ("Lộ Bàng Thổ", "Thổ"), ("Kiếm Phong Kim", "Kim"), ("Sơn Đầu Hỏa", "Hỏa"),
    ("Giản Hạ Thủy", "Thủy"), ("Thành Đầu Thổ", "Thổ"), ("Bạch Lạp Kim", "Kim"),
    ("Dương Liễu Mộc", "Mộc"), ("Tuyền Trung Thủy", "Thủy"), ("Ốc Thượng Thổ", "Thổ"),
    ("Tích Lịch Hỏa", "Hỏa"), ("Tùng Bách Mộc", "Mộc"), ("Trường Lưu Thủy", "Thủy"),
    ("Sa Trung Kim", "Kim"), ("Sơn Hạ Hỏa", "Hỏa"), ("Bình Địa Mộc", "Mộc"),
    ("Bích Thượng Thổ", "Thổ"), ("Kim Bạch Kim", "Kim"), ("Phú Đăng Hỏa", "Hỏa"),
    ("Thiên Hà Thủy", "Thủy"), ("Đại Trạch Thổ", "Thổ"), ("Thoa Xuyến Kim", "Kim"),
    ("Tang Đố Mộc", "Mộc"), ("Đại Khê Thủy", "Thủy"), ("Sa Trung Thổ", "Thổ"),
    ("Thiên Thượng Hỏa", "Hỏa"), ("Thạch Lựu Mộc", "Mộc"), ("Đại Hải Thủy", "Thủy"),
)  # fmt: skip
CUC: Final = {"Thủy": 2, "Mộc": 3, "Kim": 4, "Thổ": 5, "Hỏa": 6}
CUC_NAMES: Final = {
    2: "Thủy nhị cục",
    3: "Mộc tam cục",
    4: "Kim tứ cục",
    5: "Thổ ngũ cục",
    6: "Hỏa lục cục",
}
GENERATES: Final = {"Kim": "Thủy", "Thủy": "Mộc", "Mộc": "Hỏa", "Hỏa": "Thổ", "Thổ": "Kim"}
OVERCOMES: Final = {"Kim": "Mộc", "Mộc": "Thổ", "Thổ": "Thủy", "Thủy": "Hỏa", "Hỏa": "Kim"}

# Offsets from Tử Vi and from Thiên Phủ. Thiên Phủ mirrors Tử Vi across the Dần-Thân axis.
TU_VI_GROUP: Final = (
    ("Tử Vi", 0), ("Thiên Cơ", -1), ("Thái Dương", -3), ("Vũ Khúc", -4),
    ("Thiên Đồng", -5), ("Liêm Trinh", -8),
)  # fmt: skip
THIEN_PHU_GROUP: Final = (
    ("Thiên Phủ", 0), ("Thái Âm", 1), ("Tham Lang", 2), ("Cự Môn", 3), ("Thiên Tướng", 4),
    ("Thiên Lương", 5), ("Thất Sát", 6), ("Phá Quân", 10),
)  # fmt: skip

# One letter per branch from Tý: M miếu, V vượng, Đ đắc, B bình, H hãm.
BRIGHTNESS: Final = {
    "Tử Vi": "BĐMBVMMĐMBVB",
    "Liêm Trinh": "VĐVHMHVĐVHMH",
    "Thiên Đồng": "VHMĐHĐHHMHHĐ",
    "Vũ Khúc": "VMVĐMHVMVĐMH",
    "Thái Dương": "HĐVVVMMĐHHHH",
    "Thiên Cơ": "ĐĐHMMVĐĐVMMH",
    "Thiên Phủ": "MBMBVĐMĐMBVĐ",
    "Thái Âm": "VĐHHHHHĐVMMM",
    "Tham Lang": "HMĐHVHHMĐHVH",
    "Cự Môn": "VHVMHHVHĐMHĐ",
    "Thiên Tướng": "VĐMHVĐVĐMHVĐ",
    "Thiên Lương": "VĐVVMHMĐVHMH",
    "Thất Sát": "MĐMHHVMĐMHHV",
    "Phá Quân": "MVHHĐHMVHHĐH",
    "Kình Dương": "HĐHHĐHHĐHHĐH",
    "Đà La": "HĐHHĐHHĐHHĐH",
    "Hỏa Tinh": "HHĐĐĐĐĐHHHHH",
    "Linh Tinh": "HHĐĐĐĐĐHHHHH",
    "Địa Không": "HHĐHHĐHHĐHHĐ",
    "Địa Kiếp": "HHĐHHĐHHĐHHĐ",
}
BRIGHTNESS_NAMES: Final = {"M": "Miếu", "V": "Vượng", "Đ": "Đắc", "B": "Bình", "H": "Hãm"}

# By year stem.
LOC_TON: Final = (2, 3, 5, 6, 5, 6, 8, 9, 11, 0)
KHOI_VIET: Final = (
    (1, 7),
    (0, 8),
    (11, 9),
    (11, 9),
    (1, 7),
    (0, 8),
    (6, 2),
    (6, 2),
    (3, 5),
    (3, 5),
)
LUU_HA: Final = (9, 10, 7, 8, 5, 6, 3, 4, 11, 2)
THIEN_TRU: Final = (5, 6, 0, 5, 6, 8, 2, 6, 9, 10)
THIEN_QUAN: Final = (7, 4, 5, 2, 3, 9, 11, 9, 10, 6)
THIEN_PHUC: Final = (9, 8, 0, 11, 3, 2, 6, 5, 6, 5)
TRIET: Final = ((8, 9), (6, 7), (4, 5), (2, 3), (0, 1), (8, 9), (6, 7), (4, 5), (2, 3), (0, 1))
BAC_SI_RING: Final = (
    "Bác Sĩ", "Lực Sĩ", "Thanh Long", "Tiểu Hao", "Tướng Quân", "Tấu Thư",
    "Phi Liêm", "Hỷ Thần", "Bệnh Phù", "Đại Hao", "Phục Binh", "Quan Phủ",
)  # fmt: skip

# Lộc, Quyền, Khoa, Kỵ by stem. Each variant replaces the rows it names.
# "vn" is the default ruleset, chosen by the owner on 30/12/2026. All forty cells are the ones of
# "Tử vi áo bí biện chứng học", page 86. It is NOT the table of Thái Thứ Lang's "Tử vi đẩu số
# tân biên": the books read so far disagree on four cells, the Khoa and Kỵ of Canh, the Quyền of
# Tân and the Khoa of Nhâm (register item H01, docs/tuvi/tu-hoa-doi-chieu.md). Those cells wait
# for a check against printed books; tests/unit/test_tu_hoa_table.py holds every one of them.
HOA_TYPES: Final = ("Lộc", "Quyền", "Khoa", "Kỵ")
TU_HOA: Final[dict[str, tuple[tuple[str, str, str, str], ...]]] = {
    "vn": (
        ("Liêm Trinh", "Phá Quân", "Vũ Khúc", "Thái Dương"),
        ("Thiên Cơ", "Thiên Lương", "Tử Vi", "Thái Âm"),
        ("Thiên Đồng", "Thiên Cơ", "Văn Xương", "Liêm Trinh"),
        ("Thái Âm", "Thiên Đồng", "Thiên Cơ", "Cự Môn"),
        ("Tham Lang", "Thái Âm", "Hữu Bật", "Thiên Cơ"),
        ("Vũ Khúc", "Tham Lang", "Thiên Lương", "Văn Khúc"),
        ("Thái Dương", "Vũ Khúc", "Thiên Đồng", "Thái Âm"),
        ("Cự Môn", "Thái Dương", "Văn Khúc", "Văn Xương"),
        ("Thiên Lương", "Tử Vi", "Thiên Phủ", "Vũ Khúc"),
        ("Phá Quân", "Cự Môn", "Thái Âm", "Tham Lang"),
    ),
}
# Mainstream Taiwanese table, also the one of the Khâm Thiên lineage: Canh has Khoa on Thái Âm
# and Kỵ on Thiên Đồng, Nhâm has Khoa on Tả Phù. The key "trung_chau" is a misnomer kept only
# because stored charts and the contract carry it: the Trung Châu school proper differs again
# (register item H02). Kept as a separate named table so a chart records which one it used.
TU_HOA["trung_chau"] = tuple(
    {6: ("Thái Dương", "Vũ Khúc", "Thái Âm", "Thiên Đồng"),
     8: ("Thiên Lương", "Tử Vi", "Tả Phù", "Vũ Khúc")}.get(stem, row)
    for stem, row in enumerate(TU_HOA["vn"])
)  # fmt: skip

# By year branch.
THAI_TUE_RING: Final = (
    "Thái Tuế", "Thiếu Dương", "Tang Môn", "Thiếu Âm", "Quan Phù", "Tử Phù",
    "Tuế Phá", "Long Đức", "Bạch Hổ", "Phúc Đức", "Điếu Khách", "Trực Phù",
)  # fmt: skip
THIEN_MA: Final = (2, 11, 8, 5, 2, 11, 8, 5, 2, 11, 8, 5)
HOA_CAI: Final = (4, 1, 10, 7, 4, 1, 10, 7, 4, 1, 10, 7)
KIEP_SAT: Final = (5, 2, 11, 8, 5, 2, 11, 8, 5, 2, 11, 8)
DAO_HOA: Final = (9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3, 0)
CO_THAN: Final = (2, 2, 5, 5, 5, 8, 8, 8, 11, 11, 11, 2)
QUA_TU: Final = (10, 10, 1, 1, 1, 4, 4, 4, 7, 7, 7, 10)
PHA_TOAI: Final = (5, 1, 9, 5, 1, 9, 5, 1, 9, 5, 1, 9)
# Start palaces counted to the birth hour.
HOA_TINH_START: Final = (2, 3, 1, 9, 2, 3, 1, 9, 2, 3, 1, 9)
LINH_TINH_START: Final = (10, 10, 3, 10, 10, 10, 3, 10, 10, 10, 3, 10)
TIEU_VAN_START: Final = (10, 7, 4, 1, 10, 7, 4, 1, 10, 7, 4, 1)
MENH_CHU: Final = (
    "Tham Lang", "Cự Môn", "Lộc Tồn", "Văn Khúc", "Liêm Trinh", "Vũ Khúc",
    "Phá Quân", "Vũ Khúc", "Liêm Trinh", "Văn Khúc", "Lộc Tồn", "Cự Môn",
)  # fmt: skip
THAN_CHU: Final = (
    "Linh Tinh", "Thiên Tướng", "Thiên Lương", "Thiên Đồng", "Văn Xương", "Thiên Cơ",
    "Hỏa Tinh", "Thiên Tướng", "Thiên Lương", "Thiên Đồng", "Văn Xương", "Thiên Cơ",
)  # fmt: skip

# By element number of the palace of Mệnh.
TRANG_SINH_START: Final = {2: 8, 3: 11, 4: 5, 5: 8, 6: 2}
TRANG_SINH_RING: Final = (
    "Tràng Sinh", "Mộc Dục", "Quan Đới", "Lâm Quan", "Đế Vượng", "Suy",
    "Bệnh", "Tử", "Mộ", "Tuyệt", "Thai", "Dưỡng",
)  # fmt: skip

# Display grouping only: which side of a palace a minor star is listed on.
BAD_STARS: Final = frozenset(
    """Kình Dương|Đà La|Hỏa Tinh|Linh Tinh|Địa Không|Địa Kiếp|Thiên Không|Thiên Hình|Thiên Riêu
    |Thiên Khốc|Thiên Hư|Cô Thần|Quả Tú|Kiếp Sát|Phá Toái|Lưu Hà|Thái Tuế|Tang Môn|Bạch Hổ
    |Điếu Khách|Quan Phù|Tử Phù|Tuế Phá|Trực Phù|Đại Hao|Tiểu Hao|Phi Liêm|Bệnh Phù|Phục Binh
    |Quan Phủ|Thiên Thương|Thiên Sứ|Thiên La|Địa Võng|Đẩu Quân""".replace("\n", "")
    .replace("    ", "")
    .split("|")
)

OPTIONS: Final = {
    # "vn": table common in Vietnamese software. "trung_chau": mainstream Taiwanese table.
    "tu_hoa": ("vn", "trung_chau"),
    # "vn": direction depends on sex and year polarity. "forward": both count forward.
    "hoa_linh": ("vn", "forward"),
}
DEFAULT_OPTIONS: Final = {"tu_hoa": "vn", "hoa_linh": "vn"}
