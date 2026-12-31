"""Star names of the chart engine, and the short names Vietnamese books use for them."""

from collections.abc import Collection

from src.domain import tuvi_rules as rules

_MAJOR = tuple(name for name, _ in (*rules.TU_VI_GROUP, *rules.THIEN_PHU_GROUP))
SAT_TINH = ("Kình Dương", "Đà La", "Hỏa Tinh", "Linh Tinh", "Địa Không", "Địa Kiếp")
# Every star a chart holds. A test compares this list with the engine.
STARS = frozenset(
    (
        *_MAJOR,
        *SAT_TINH,
        *rules.THAI_TUE_RING,
        *rules.BAC_SI_RING,
        *(
            "Văn Xương|Văn Khúc|Thai Phụ|Phong Cáo|Tả Phù|Hữu Bật|Thiên Hình|Thiên Riêu|Thiên Y|"
            "Thiên Giải|Địa Giải|Tam Thai|Bát Tọa|Ân Quang|Thiên Quý|Lộc Tồn|Thiên Khôi|"
            "Thiên Việt|Quốc Ấn|Đường Phù|Văn Tinh|Lưu Hà|Thiên Trù|Thiên Quan|Thiên Phúc|"
            "Thiên Không|Thiên Mã|Đào Hoa|Hoa Cái|Kiếp Sát|Cô Thần|Quả Tú|Phá Toái|Thiên Khốc|"
            "Thiên Hư|Long Trì|Phượng Các|Giải Thần|Hồng Loan|Thiên Hỷ|Thiên Đức|Nguyệt Đức|"
            "Thiên Tài|Thiên Thọ|Đẩu Quân|Thiên Thương|Thiên Sứ|Thiên La|Địa Võng"
        ).split("|"),
    )
)

# A meaning is a star, "Hóa X" for a transformation or "@X" for a step of the Tràng Sinh ring.
# More than one meaning: the text decides through HINTS, or the question stays open.
SHORT: dict[str, tuple[str, ...]] = {
    "Tử": ("Tử Vi", "@Tử"),
    "Đế": ("Tử Vi",),
    "Vi": ("Tử Vi",),
    "Liêm": ("Liêm Trinh",),
    "Đồng": ("Thiên Đồng",),
    "Vũ": ("Vũ Khúc",),
    "Nhật": ("Thái Dương",),
    "Cơ": ("Thiên Cơ",),
    "Phủ": ("Thiên Phủ", "Quan Phủ"),
    "Nguyệt": ("Thái Âm",),
    "Âm": ("Thái Âm",),
    "Tham": ("Tham Lang",),
    "Cự": ("Cự Môn",),
    "Tướng": ("Thiên Tướng", "Tướng Quân"),
    "Lương": ("Thiên Lương",),
    "Sát": ("Thất Sát",),
    "Phá": ("Phá Quân",),
    "Kình": ("Kình Dương",),
    "Đà": ("Đà La",),
    "Hỏa": ("Hỏa Tinh",),
    "Linh": ("Linh Tinh",),
    "Kiếp": ("Địa Kiếp",),
    "Không": ("Địa Không", "Thiên Không"),
    "Xương": ("Văn Xương",),
    "Khúc": ("Văn Khúc",),
    "Khôi": ("Thiên Khôi",),
    "Việt": ("Thiên Việt",),
    "Tả": ("Tả Phù",),
    "Tả Phụ": ("Tả Phù",),
    "Hữu": ("Hữu Bật",),
    "Bật": ("Hữu Bật",),
    "Phụ": ("Tả Phù", "Thai Phụ"),
    "Lộc": ("Hóa Lộc", "Lộc Tồn"),
    "Tồn": ("Lộc Tồn",),
    "Quyền": ("Hóa Quyền",),
    "Khoa": ("Hóa Khoa",),
    "Kỵ": ("Hóa Kỵ",),
    "Mã": ("Thiên Mã",),
    "Đào": ("Đào Hoa",),
    "Hồng": ("Hồng Loan",),
    **{name: ("Thiên Hỷ", "Hỷ Thần") for name in ("Hỷ", "Hỉ")},
    "Hình": ("Thiên Hình",),
    "Riêu": ("Thiên Riêu",),
    "Y": ("Thiên Y",),
    "Long": ("Long Trì", "Thanh Long", "Long Đức"),
    "Phượng": ("Phượng Các",),
    "Thai": ("@Thai", "Tam Thai", "Thai Phụ"),
    "Tọa": ("Bát Tọa",),
    "Cáo": ("Phong Cáo",),
    "Quang": ("Ân Quang",),
    "Ân": ("Ân Quang",),
    "Quý": ("Thiên Quý",),
    "Quan": ("Thiên Quan", "@Lâm Quan"),
    "Phúc": ("Thiên Phúc", "Phúc Đức"),
    "Khốc": ("Thiên Khốc",),
    "Hư": ("Thiên Hư",),
    "Tang": ("Tang Môn",),
    "Hổ": ("Bạch Hổ",),
    "Khách": ("Điếu Khách",),
    "Điếu": ("Điếu Khách",),
    "Tuế": ("Thái Tuế",),
    "Phù": ("Quan Phù", "Tử Phù", "Trực Phù", "Bệnh Phù", "Đường Phù"),
    "Cô": ("Cô Thần",),
    "Quả": ("Quả Tú",),
    "Toái": ("Phá Toái",),
    "Cái": ("Hoa Cái",),
    "Ấn": ("Quốc Ấn",),
    "Tấu": ("Tấu Thư",),
    "Phi": ("Phi Liêm",),
    "Binh": ("Phục Binh",),
    "Phục": ("Phục Binh",),
    "Lực": ("Lực Sĩ",),
    "Lực Sỹ": ("Lực Sĩ",),
    "Bác Sỹ": ("Bác Sĩ",),
    "Lưu": ("Lưu Hà",),
    "Giải": ("Giải Thần", "Thiên Giải", "Địa Giải"),
    "Đẩu": ("Đẩu Quân",),
    "Thương": ("Thiên Thương",),
    "Sứ": ("Thiên Sứ",),
    "La": ("Thiên La",),
    "Võng": ("Địa Võng",),
    "Bệnh": ("@Bệnh", "Bệnh Phù"),
    "Mộc": ("@Mộc Dục",),
    "Vượng": ("@Đế Vượng",),
    "Sinh": ("@Tràng Sinh",),
    "Đới": ("@Quan Đới",),
    **{name: (f"@{name}",) for name in ("Suy", "Mộ", "Tuyệt", "Dưỡng")},
    **{name: (f"@{name}",) for name in ("Tràng Sinh", "Mộc Dục", "Quan Đới", "Lâm Quan")},
    "Đế Vượng": ("@Đế Vượng",),
    **{f"Hóa {kind}": (f"Hóa {kind}",) for kind in rules.HOA_TYPES},
    **{name: (name,) for name in STARS},
}
_MAJOR_SHORT = frozenset(
    "Tử Liêm Đồng Vũ Nhật Cơ Phủ Nguyệt Âm Tham Cự Tướng Lương Sát Phá".split()
)
# Companions that settle a short name: fixed groups every Vietnamese book writes together.
HINTS: dict[str, tuple[tuple[frozenset[str], str], ...]] = {
    "Tử": ((_MAJOR_SHORT, "Tử Vi"),),
    "Phủ": ((_MAJOR_SHORT, "Thiên Phủ"),),
    "Tướng": ((_MAJOR_SHORT, "Thiên Tướng"),),
    "Không": ((frozenset({"Kiếp"}), "Địa Không"),),
    "Phụ": ((frozenset({"Bật"}), "Tả Phù"), (frozenset({"Cáo"}), "Thai Phụ")),
    "Lộc": ((frozenset({"Khoa", "Quyền"}), "Hóa Lộc"),),
    **{name: ((frozenset({"Đào", "Hồng"}), "Thiên Hỷ"),) for name in ("Hỷ", "Hỉ")},
    "Long": ((frozenset({"Phượng"}), "Long Trì"),),
    "Giải": ((frozenset({"Phượng"}), "Giải Thần"),),
    "Thai": ((frozenset({"Tọa"}), "Tam Thai"), (frozenset({"Cáo"}), "Thai Phụ")),
    "Quan": ((frozenset({"Phúc"}), "Thiên Quan"),),
    "Phúc": ((frozenset({"Quan"}), "Thiên Phúc"),),
    "Phù": ((frozenset({"Tuế", "Hổ"}), "Quan Phù"),),
}


def resolve(short: str, beside: Collection[str], topic: Collection[str]) -> tuple[str, ...]:
    """Meanings of a short name, given its neighbours in the list and the stars of the section."""
    meanings = SHORT[short]
    if len(meanings) == 1:
        return meanings
    for meaning in meanings:
        if meaning in topic:
            return (meaning,)
    for companions, meaning in HINTS.get(short, ()):
        if companions & (set(beside) - {short}):
            return (meaning,)
        # A section about one major star only pairs it with other major stars.
        if meaning in _MAJOR and set(topic) & set(_MAJOR):
            return (meaning,)
    return meanings
