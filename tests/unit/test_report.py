"""FR-65. What a report contains and when two of them are the same."""

from datetime import date
from typing import Any

from src.application.reading import Count
from src.application.report import Content, content, contents, filename, mail_key, report_key
from src.application.shop import SECTIONS

KEY = "ab" * 32
VALUES: dict[str, Any] = {
    "name": "Hồ sơ mẫu",
    "birth": {"sex": "male"},
    "birth_date": "1990-01-01",
    "chart": {"chart_version_id": "c"},
}


def made(**changes: Any) -> Content:
    counts = {ident: Count(5, 1) for ident in SECTIONS}
    whole = content(
        VALUES, {"year": 2027}, {"sections": []}, contents(counts, SECTIONS, ()), date(2027, 1, 2)
    )
    return whole._replace(**changes)


def test_every_section_is_named_with_the_reason_it_has_no_article() -> None:
    counts = {ident: Count(5, 1) for ident in SECTIONS} | {
        "phu_mau": Count(1, 0),
        "tu_tuc": Count(0, 0),
    }
    rows = contents(counts, {"menh", "phu_mau", "tu_tuc"}, {"tu_tuc"})
    assert [row["id"] for row in rows] == list(SECTIONS)
    kinds = {row["id"]: row["kind"] for row in rows}
    # An article that is there stays, whatever the books in use say today.
    assert kinds["menh"] == kinds["tu_tuc"] == "article"
    assert kinds["phu_mau"] == "thin"
    assert kinds["tat_ach"] == "silent"
    assert kinds["quan_loc"] == "closed"


def test_an_essay_about_the_palace_of_illness_is_taken_along_and_never_ordered() -> None:
    counts = {ident: Count(9, 9) for ident in SECTIONS}
    for opened, written, kind in (
        (SECTIONS, SECTIONS, "article"),
        (SECTIONS, (), "silent"),
        ((), SECTIONS, "silent"),
    ):
        kinds = {row["id"]: row["kind"] for row in contents(counts, opened, written)}
        assert kinds["tat_ach"] == kind


def test_the_same_content_has_the_same_mark_on_another_day() -> None:
    mark = made().mark(KEY)
    assert made(made_on="2027-03-04").mark(KEY) == mark
    for change in ({"name": "Tên khác"}, {"period": {"year": 2028}}, {"template": "bao-cao-1"}):
        assert made(**change).mark(KEY) != mark
    assert made().mark("cd" * 32) != mark


def test_what_was_frozen_opens_again_and_its_length_tells_nothing() -> None:
    whole = made()
    assert Content.opened(whole.sealed()) == whole
    sizes = {len(made(name=name).sealed().encode()) for name in ("A", "Nguyễn Thị Hoàng Ánh")}
    assert len(sizes) == 1
    assert sizes.pop() % 65_536 == 0


def test_each_worker_has_its_own_key() -> None:
    assert len({KEY, report_key(KEY), mail_key(KEY)}) == 3


def test_the_name_of_the_file_says_nothing_about_its_owner() -> None:
    assert filename("TVP7KQ2M9XC") == "bao-cao-TVP7KQ2M9XC.pdf"
