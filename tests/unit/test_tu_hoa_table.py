"""FR-74. The Tứ Hóa table stays as the owner chose it until a documented change.

The expected rows were typed from page 86 of "Tử vi áo bí biện chứng học", not copied from the
code. docs/tuvi/tu-hoa-doi-chieu.md compares nine books and says what a change needs.
"""

from typing import Any

import pytest

from src.domain import tuvi_rules as rules
from src.domain.rulesets import BUILTIN, build, compare
from src.domain.tuvi_engine import Basis, cast

STEMS = "Giáp Ất Bính Đinh Mậu Kỷ Canh Tân Nhâm Quý".split()
PAGE_86 = """
Giáp Liêm Trinh, Phá Quân, Vũ Khúc, Thái Dương
Ất Thiên Cơ, Thiên Lương, Tử Vi, Thái Âm
Bính Thiên Đồng, Thiên Cơ, Văn Xương, Liêm Trinh
Đinh Thái Âm, Thiên Đồng, Thiên Cơ, Cự Môn
Mậu Tham Lang, Thái Âm, Hữu Bật, Thiên Cơ
Kỷ Vũ Khúc, Tham Lang, Thiên Lương, Văn Khúc
Canh Thái Dương, Vũ Khúc, Thiên Đồng, Thái Âm
Tân Cự Môn, Thái Dương, Văn Khúc, Văn Xương
Nhâm Thiên Lương, Tử Vi, Thiên Phủ, Vũ Khúc
Quý Phá Quân, Cự Môn, Thái Âm, Tham Lang
"""
BOOK = {
    line.split(" ", 1)[0]: line.split(" ", 1)[1].split(", ") for line in PAGE_86.strip().split("\n")
}
# The four cells the books disagree on, each as its own trial release.
TRIALS = {
    "nham-khoa": {"Nhâm": ["Thiên Lương", "Tử Vi", "Tả Phù", "Vũ Khúc"]},
    "canh": {"Canh": ["Thái Dương", "Vũ Khúc", "Thái Âm", "Thiên Đồng"]},
    "tan-quyen": {"Tân": ["Cự Môn", "Thiên Lương", "Văn Khúc", "Văn Xương"]},
}


def natal(year: int, **extra: Any) -> dict[str, str]:
    facts = cast(Basis(year, 5, 12, 7, True), year, calendar_version="test", **extra)
    placed = {
        star["hoa"]: star["name"] for p in facts["palaces"] for star in p["stars"] if star["hoa"]
    }
    # The list beside the chart and the marks on the stars must tell the same story.
    listed = {item["type"]: item["star"] for item in facts["tu_hoa"]["natal"]}
    assert placed == listed and tuple(listed) == rules.HOA_TYPES
    return listed


def test_default_table_is_locked() -> None:
    assert rules.DEFAULT_OPTIONS["tu_hoa"] == "vn"
    assert rules.RULES_VERSION == "tamhop-vn-0.1-dev"
    assert list(BOOK) == STEMS
    # 1984 is a Giáp year, so ten years in a row cover the ten stems.
    for offset, stem in enumerate(STEMS):
        assert natal(1984 + offset) == dict(zip(rules.HOA_TYPES, BOOK[stem], strict=True))


@pytest.mark.parametrize("name", TRIALS)
def test_a_trial_release_changes_only_its_own_cells(name: str) -> None:
    rows = TRIALS[name]
    trial = build(
        f"thu-{name}", {"options": dict(rules.DEFAULT_OPTIONS), "tables": {"tu_hoa": rows}}
    )
    assert {(item["table"], item["row"]) for item in compare(BUILTIN, trial)} == {
        ("tu_hoa", stem) for stem in rows
    }
    for offset, stem in enumerate(STEMS):
        old, new = natal(1984 + offset), natal(1984 + offset, ruleset=trial)
        assert (old != new) is (stem in rows)
        assert list(new.values()) == rows.get(stem, BOOK[stem])
    # The default is untouched by building a release.
    assert natal(1992)["Khoa"] == "Thiên Phủ" and natal(1990)["Kỵ"] == "Thái Âm"
