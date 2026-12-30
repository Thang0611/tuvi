"""Chart calculation: base Tam Hợp placement plus the Tứ Hóa flying-star layer.

Pure functions over the rule tables in tuvi_rules. The caller resolves the calendar first and
passes the lunar year, the month and day used for placement, the hour branch and the sex.
"""

from dataclasses import dataclass
from typing import Any

from src.domain import tuvi_rules as rules
from src.domain.lunar import BRANCHES, MAX_YEAR, MIN_YEAR, STEMS, label, year_stem_branch
from src.domain.rulesets import BUILTIN, RuleSet

MAX_AGE = 120


@dataclass(frozen=True)
class Basis:
    """Calculation inputs after calendar conversion. hour is a branch index, Tý=0."""

    lunar_year: int
    month: int
    day: int
    hour: int
    male: bool

    def __post_init__(self) -> None:
        for value in (self.lunar_year, self.month, self.day, self.hour):
            if type(value) is not int:
                raise ValueError("Chart inputs must be integers")
        if type(self.male) is not bool:
            raise ValueError("Sex must be a boolean")
        if not (1 <= self.month <= 12 and 1 <= self.day <= 30 and 0 <= self.hour <= 11):
            raise ValueError("Chart inputs out of range")


def nap_am(stem: int, branch: int) -> tuple[str, str]:
    """Name and element of a stem-branch pair in the sixty-year cycle."""
    if (stem - branch) % 2:
        raise ValueError("Not a stem-branch pair of the sixty-year cycle")
    return rules.NAP_AM[(6 * stem - 5 * branch) % 60 // 2]


def palace_stem(year_stem: int, branch: int) -> int:
    """Stem of the palace at a branch: the year's month stems, from Dần around to Sửu."""
    return (year_stem * 2 + 2 + (branch - 2) % 12) % 10


def tu_vi_branch(cuc: int, day: int) -> int:
    borrowed = -day % cuc
    base = 1 + (day + borrowed) // cuc
    return (base - borrowed if borrowed % 2 else base + borrowed) % 12


def _options(ruleset: RuleSet, options: dict[str, str] | None) -> dict[str, str]:
    chosen = {**ruleset.options, **(options or {})}
    if chosen.keys() != rules.OPTIONS.keys() or any(
        chosen[key] not in allowed for key, allowed in rules.OPTIONS.items()
    ):
        raise ValueError("Unknown rule option")
    return chosen


class _Chart:
    """Working state for one calculation. Positions are branch indexes."""

    def __init__(self, basis: Basis, options: dict[str, str], ruleset: RuleSet):
        self.basis, self.options, self.ruleset = basis, options, ruleset
        self.stem, self.branch = year_stem_branch(basis.lunar_year)
        self.forward = (self.stem % 2 == 0) == basis.male
        self.menh = (2 + basis.month - 1 - basis.hour) % 12
        self.than = (2 + basis.month - 1 + basis.hour) % 12
        self.cuc_element = nap_am(palace_stem(self.stem, self.menh), self.menh)[1]
        self.cuc = rules.CUC[self.cuc_element]
        self.stars: list[list[dict[str, Any]]] = [[] for _ in range(12)]
        self.where: dict[str, int] = {}

    def put(self, name: str, branch: int, kind: str = "minor", ring: str | None = None) -> None:
        branch %= 12
        table = self.ruleset.brightness_row(name)
        self.where[name] = branch
        self.stars[branch].append(
            {
                "name": name,
                "kind": kind,
                "brightness": rules.BRIGHTNESS_NAMES[table[branch]] if table else None,
                "nature": "bad" if name in rules.BAD_STARS else "good",
                "ring": ring,
                "hoa": None,
            }
        )

    def place(self) -> None:
        b, stem, branch = self.basis, self.stem, self.branch
        step = 1 if self.forward else -1
        tu_vi = tu_vi_branch(self.cuc, b.day)
        for name, offset in rules.TU_VI_GROUP:
            self.put(name, tu_vi + offset, "major")
        for name, offset in rules.THIEN_PHU_GROUP:
            self.put(name, 4 - tu_vi + offset, "major")

        # By hour.
        xuong, khuc = 10 - b.hour, 4 + b.hour
        self.put("Văn Xương", xuong)
        self.put("Văn Khúc", khuc)
        self.put("Địa Không", 11 - b.hour)
        self.put("Địa Kiếp", 11 + b.hour)
        self.put("Thai Phụ", khuc + 2)
        self.put("Phong Cáo", khuc - 2)
        # By month.
        ta, huu = 4 + b.month - 1, 10 - (b.month - 1)
        self.put("Tả Phù", ta)
        self.put("Hữu Bật", huu)
        self.put("Thiên Hình", 9 + b.month - 1)
        self.put("Thiên Riêu", 1 + b.month - 1)
        self.put("Thiên Y", 1 + b.month - 1)
        self.put("Thiên Giải", 8 + b.month - 1)
        self.put("Địa Giải", 7 + b.month - 1)
        # By day, counted from the hour and month stars.
        self.put("Tam Thai", ta + b.day - 1)
        self.put("Bát Tọa", huu - (b.day - 1))
        self.put("Ân Quang", xuong + b.day - 2)
        self.put("Thiên Quý", khuc - b.day + 2)

        # By year stem.
        loc_ton = rules.LOC_TON[stem]
        self.put("Lộc Tồn", loc_ton)
        self.put("Kình Dương", loc_ton + 1)
        self.put("Đà La", loc_ton - 1)
        for index, name in enumerate(rules.BAC_SI_RING):
            self.put(name, loc_ton + step * index, ring="bac_si")
        khoi, viet = self.ruleset.stem_row("khoi_viet", stem)
        self.put("Thiên Khôi", khoi)
        self.put("Thiên Việt", viet)
        self.put("Quốc Ấn", loc_ton + 8)
        self.put("Đường Phù", loc_ton - 7)
        self.put("Văn Tinh", loc_ton + 3)
        self.put("Lưu Hà", self.ruleset.stem_row("luu_ha", stem)[0])
        self.put("Thiên Trù", self.ruleset.stem_row("thien_tru", stem)[0])
        self.put("Thiên Quan", self.ruleset.stem_row("thien_quan", stem)[0])
        self.put("Thiên Phúc", self.ruleset.stem_row("thien_phuc", stem)[0])

        # By year branch.
        for index, name in enumerate(rules.THAI_TUE_RING):
            self.put(name, branch + index, ring="thai_tue")
        self.put("Thiên Không", branch + 1)
        self.put("Thiên Mã", rules.THIEN_MA[branch])
        self.put("Đào Hoa", rules.DAO_HOA[branch])
        self.put("Hoa Cái", rules.HOA_CAI[branch])
        self.put("Kiếp Sát", rules.KIEP_SAT[branch])
        self.put("Cô Thần", rules.CO_THAN[branch])
        self.put("Quả Tú", rules.QUA_TU[branch])
        self.put("Phá Toái", rules.PHA_TOAI[branch])
        self.put("Thiên Khốc", 6 - branch)
        self.put("Thiên Hư", 6 + branch)
        self.put("Long Trì", 4 + branch)
        self.put("Phượng Các", 10 - branch)
        self.put("Giải Thần", 10 - branch)
        self.put("Hồng Loan", 3 - branch)
        self.put("Thiên Hỷ", 9 - branch)
        self.put("Thiên Đức", 9 + branch)
        self.put("Nguyệt Đức", 5 + branch)
        hoa_step = step if self.options["hoa_linh"] == "vn" else 1
        linh_step = -step if self.options["hoa_linh"] == "vn" else 1
        self.put("Hỏa Tinh", rules.HOA_TINH_START[branch] + hoa_step * b.hour)
        self.put("Linh Tinh", rules.LINH_TINH_START[branch] + linh_step * b.hour)
        self.put("Thiên Tài", self.menh + branch)
        self.put("Thiên Thọ", self.than + branch)
        self.put("Đẩu Quân", branch - (b.month - 1) + b.hour)
        # Fixed palaces.
        self.put("Thiên Thương", self.menh + 5)
        self.put("Thiên Sứ", self.menh + 7)
        self.put("Thiên La", 4)
        self.put("Địa Võng", 10)

    def palace_id(self, branch: int) -> str:
        return rules.PALACES[(branch - self.menh) % 12][0]

    def hoa(self, stem: int) -> list[tuple[str, str, int]]:
        """Type, star and branch of the four transformations of a stem."""
        row = self.ruleset.hoa_row(stem, self.options["tu_hoa"])
        return [
            (kind, star, self.where[star]) for kind, star in zip(rules.HOA_TYPES, row, strict=True)
        ]


def cast(
    basis: Basis,
    target_year: int,
    *,
    calendar_version: str,
    options: dict[str, str] | None = None,
    ruleset: RuleSet = BUILTIN,
) -> dict[str, Any]:
    """Return the chart facts for one birth. target_year only sets the displayed age."""
    chosen = _options(ruleset, options)
    age = _age(basis.lunar_year, target_year)
    chart = _Chart(basis, chosen, ruleset)
    chart.place()
    natal = chart.hoa(chart.stem)
    for kind, star, branch in natal:
        next(item for item in chart.stars[branch] if item["name"] == star)["hoa"] = kind

    stage_start = rules.TRANG_SINH_START[chart.cuc]
    step = 1 if chart.forward else -1
    tuan = {(chart.branch - chart.stem + offset) % 12 for offset in (10, 11)}
    triet = set(rules.TRIET[chart.stem])
    ids = [chart.palace_id(branch) for branch in range(12)]
    palaces = []
    for branch in range(12):
        index = (branch - chart.menh) % 12
        order = index if chart.forward else -index % 12
        stem = palace_stem(chart.stem, branch)
        stars = chart.stars[branch]
        markers = [name for name, hit in (("Tuần", tuan), ("Triệt", triet)) if branch in hit]
        if not any(star["kind"] == "major" for star in stars):
            markers.append("Vô chính diệu")
        palaces.append(
            {
                "id": ids[branch],
                "name": rules.PALACES[index][1],
                "branch": BRANCHES[branch],
                "stem": STEMS[stem],
                "body": branch == chart.than,
                "stars": sorted(stars, key=lambda star: star["kind"] != "major"),
                "markers": markers,
                "trine": [ids[(branch + 4) % 12], ids[(branch + 8) % 12]],
                "opposite": ids[(branch + 6) % 12],
                "life_stage": rules.TRANG_SINH_RING[(branch - stage_start) * step % 12],
                "major_period": {
                    "start_age": chart.cuc + 10 * order,
                    "end_age": chart.cuc + 10 * order + 9,
                },
                "flights": [
                    {"type": kind, "star": star, "to": ids[to]}
                    for kind, star, to in chart.hoa(stem)
                ],
            }
        )

    year_name, year_element = nap_am(chart.stem, chart.branch)
    origin = next(
        branch for branch in range(2, 12) if palace_stem(chart.stem, branch) == chart.stem
    )
    return {
        "is_example": False,
        "status": "unverified",
        "rules_version": ruleset.version,
        "calendar_version": calendar_version,
        "target_year": target_year,
        "options": chosen,
        "basis": {
            "lunar_year": basis.lunar_year,
            "month": basis.month,
            "day": basis.day,
            "hour": basis.hour,
            "sex": "male" if basis.male else "female",
        },
        "heaven": {
            "can_chi": label(chart.stem, chart.branch),
            "polarity": ("Dương" if chart.stem % 2 == 0 else "Âm")
            + (" nam" if basis.male else " nữ"),
            "nap_am": year_name,
            "cuc": rules.CUC_NAMES[chart.cuc],
            "menh_lord": rules.MENH_CHU[chart.branch],
            "than_lord": rules.THAN_CHU[chart.branch],
            "menh_cuc": _relation(year_element, chart.cuc_element),
            "direction": "forward" if chart.forward else "reverse",
            "age": age,
        },
        "palaces": palaces,
        "tu_hoa": {
            "table": chosen["tu_hoa"],
            "natal": [
                {"type": kind, "star": star, "palace_id": ids[branch]}
                for kind, star, branch in natal
            ],
            "origin": ids[origin],
        },
    }


def _relation(menh: str, cuc: str) -> str:
    if menh == cuc:
        return "Mệnh Cục bình hòa"
    if rules.GENERATES[menh] == cuc:
        return "Mệnh sinh Cục"
    if rules.GENERATES[cuc] == menh:
        return "Cục sinh Mệnh"
    return "Mệnh khắc Cục" if rules.OVERCOMES[menh] == cuc else "Cục khắc Mệnh"


def _age(lunar_year: int, year: int) -> int:
    if (
        type(year) is not int
        or not MIN_YEAR <= year <= MAX_YEAR
        or not 1 <= year - lunar_year + 1 <= MAX_AGE
    ):
        raise ValueError("Year outside the life span of this chart")
    return year - lunar_year + 1


def period(facts: dict[str, Any], year: int, ruleset: RuleSet = BUILTIN) -> dict[str, Any]:
    """Major period, minor period and transit stars of one viewing year for chart facts.

    ruleset must be the one the chart was cast with, so a chart keeps one transformation table.
    """
    basis = facts["basis"]
    age = _age(basis["lunar_year"], year)
    male = basis["sex"] == "male"
    palaces = facts["palaces"]
    ids = [palace["id"] for palace in palaces]
    where = {star["name"]: i for i, palace in enumerate(palaces) for star in palace["stars"]}
    stem, branch = year_stem_branch(year)
    birth_branch = year_stem_branch(basis["lunar_year"])[1]

    current = next(
        (
            p
            for p in palaces
            if p["major_period"]["start_age"] <= age <= p["major_period"]["end_age"]
        ),
        None,
    )
    if current is None:
        # Before the first ten-year period the palace of Mệnh applies.
        first = min(p["major_period"]["start_age"] for p in palaces)
        major = {"palace_id": "menh", "start_age": 1, "end_age": first - 1}
    else:
        major = {"palace_id": current["id"], **current["major_period"]}

    turn = (branch - birth_branch) * (1 if male else -1)
    minor = (rules.TIEU_VAN_START[birth_branch] + turn) % 12
    loc_ton = rules.LOC_TON[stem]
    transits = (
        ("Lưu Thái Tuế", branch),
        ("Lưu Tang Môn", branch + 2),
        ("Lưu Bạch Hổ", branch + 8),
        ("Lưu Thiên Khốc", 6 - branch),
        ("Lưu Thiên Hư", 6 + branch),
        ("Lưu Lộc Tồn", loc_ton),
        ("Lưu Kình Dương", loc_ton + 1),
        ("Lưu Đà La", loc_ton - 1),
        ("Lưu Thiên Mã", rules.THIEN_MA[branch]),
    )
    table = ruleset.hoa_row(stem, facts["options"]["tu_hoa"])
    return {
        "year": year,
        "age": age,
        "period_id": f"{ruleset.version}-{year}",
        "version": ruleset.version,
        "is_example": False,
        "can_chi": label(stem, branch),
        "direction": facts["heaven"]["direction"],
        "major": major,
        "minor": {"palace_id": ids[minor]},
        "stars": [
            {"palace_id": ids[position % 12], "name": name, "kind": "transit", "brightness": None}
            for name, position in transits
        ],
        "hoa": [
            {"type": kind, "star": star, "palace_id": ids[where[star]]}
            for kind, star in zip(rules.HOA_TYPES, table, strict=True)
        ],
    }
