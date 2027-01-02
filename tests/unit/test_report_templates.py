"""FR-52, FR-71. The list of templates and the report of both systems. Made-up people."""

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from src.adapters.typeset import typeset
from src.application.report import FIRST as TEMPLATE
from src.application.report import Content, ReportError
from src.application.report_bat_tu import BAT_TU, TU_VI, four_pillars
from src.application.report_pages import Misfit, Pages, pages
from src.application.report_templates import BOTH_FIRST as BOTH
from src.application.report_templates import OFFERED, TEMPLATES, input_schema
from tests.unit.test_report_pages import CODE, FULLEST, articles, frozen, made
from tests.unit.test_report_typeset import longest

WORKER = Path(__file__).parents[2] / "apps/worker"
KEY = "ab" * 32
YEAR = 2027


def birth(**changes: Any) -> dict[str, Any]:
    return {
        "calendar": "solar",
        "date": "1990-03-15",
        "is_leap_month": False,
        "time": {"kind": "exact", "local": "10:30"},
        "zone": "Asia/Ho_Chi_Minh",
        "sex": "male",
    } | changes


def both(**changes: Any) -> Content:
    whole = frozen(**changes)
    return whole._replace(template=BOTH, bat_tu=four_pillars(whole.chart["birth"]["input"], YEAR))


def rows(value: Any) -> list[dict[str, str]]:
    """Every line of the parts about Bát Tự and about both."""
    if isinstance(value, dict):
        if "text" in value:
            return [value]
        return [row for one in value.values() for row in rows(one)]
    return [row for one in value for row in rows(one)] if isinstance(value, list) else []


def built(result: Pages) -> bytes:
    source = (WORKER / TEMPLATES[BOTH].file).read_bytes()
    return typeset(source, result.data, result.chapters).data


def test_the_list_of_templates_holds_together() -> None:
    assert list(TEMPLATES) == [*OFFERED, TEMPLATE, BOTH]
    assert OFFERED == ("bao-cao-2", "song-he-2")
    for ident, one in TEMPLATES.items():
        assert one.id == ident and one.version >= 1 and one.charts == 1
        assert (WORKER / one.file).is_file()
        assert one.contents and one.name and one.summary and one.conditions
        schema = input_schema(one)
        assert schema["required"] == ["profile_id", "year"]
        assert schema["properties"]["template"] == {"const": ident}
    assert TEMPLATES[TEMPLATE].systems == ("tu_vi",)
    assert TEMPLATES[BOTH].systems == ("tu_vi", "bat_tu")


# Taken before the second template was written. A template that has made a file is never changed:
# the bytes that are sealed, marked and handed to Typst stay. A change of the chart engine moves
# these too, and only then may they be taken again.
@pytest.mark.parametrize(
    "opened, pages_, sealed, mark",
    [
        (
            None,
            "e3dd1a64fc5c4d6cb7f9f3ee5e9b5fe2b0328697909afa819e3d8a26f94e5c0d",
            "60ee16b97d7b004fa74f38f87174135c7af79fb4006e3d2529c79ff0180b100a",
            "7d8f63aed542fa95a93e8eaa6043397bd862de0930cb5ddd1020f4c64e86f526",
        ),
        (
            (),
            "e0643d0a2cb670ecfc69466db0e72d2660d4488f82fb60c47bd66331ba4074f8",
            "7ffc74e045ca4762916c81632916800a309f06a26ad69a3787eb498d1f5ccf58",
            "5a2ffd4b3a90f445e53962ab02bfa9ba0478dd2a2119ec08330272c7ba69b2ac",
        ),
    ],
)
def test_the_first_template_is_fed_the_same_bytes(
    opened: tuple[()] | None, pages_: str, sealed: str, mark: str
) -> None:
    whole = frozen() if opened is None else frozen(opened=opened)
    result = made(whole, None if opened is None else [])
    said = json.dumps([result.data, result.chapters], ensure_ascii=False)
    assert sha256(said.encode()).hexdigest() == pages_
    assert sha256(whole.sealed().encode()).hexdigest() == sealed
    assert whole.mark(KEY) == mark


def test_the_first_template_itself_is_not_touched() -> None:
    assert sha256((WORKER / f"{TEMPLATE}.typ").read_bytes()).hexdigest() == (
        "9d313211eac438898ed0ad780458d9ba656e93d18bf8a2c704afd9fe771479e8"
    )


def test_both_systems_are_frozen_and_open_again() -> None:
    whole = both()
    assert Content.opened(whole.sealed()) == whole
    assert whole.mark(KEY) != frozen().mark(KEY)
    assert whole.bat_tu and whole.bat_tu["annual"]["year"] == YEAR


def test_every_line_names_its_system() -> None:
    result = made(both())
    four = rows([result.data["bat_tu"]])
    assert len(four) > 30 and {row["system"] for row in four} == {BAT_TU}
    side = result.data["compare"]["groups"]
    assert side
    for group in side:
        assert {row["system"] for row in group["rows"]} == {TU_VI, BAT_TU}
    said = json.dumps(result.data["bat_tu"], ensure_ascii=False)
    assert "chưa có bộ quy tắc được duyệt" in said
    assert "không lấy trung bình" in result.data["compare"]["note"]


def test_the_part_about_tu_vi_is_the_same_as_in_the_first_template() -> None:
    one, two = made(), made(both())
    for name in ("chart", "overview", "articles", "unread", "year", "books"):
        assert two.data[name] == one.data[name], name
    assert two.chapters == [*one.chapters[:-1], "bat_tu", "bat_tu_van", "doi_chieu", "gioi_han"]


def test_a_report_of_both_without_its_pillars_is_refused() -> None:
    whole = frozen()._replace(template=BOTH)
    with pytest.raises(Misfit):
        made(whole, articles(whole))


@pytest.mark.parametrize(
    "clock, sex",
    [
        ({"kind": "exact", "local": "10:30"}, "male"),
        ({"kind": "branch", "branch": "ty_late"}, "female"),
    ],
)
def test_both_systems_make_a_real_pdf(clock: dict[str, str], sex: str) -> None:
    whole = frozen()
    four = four_pillars(birth(time=clock, sex=sex), YEAR)
    data = built(made(whole._replace(template=BOTH, bat_tu=four)))
    assert data.startswith(b"%PDF-1.7") and data.rstrip().endswith(b"%%EOF")


def test_the_longest_report_of_both_still_fits() -> None:
    whole, found = longest(frozen(FULLEST))
    four = four_pillars(whole.chart["birth"]["input"], YEAR)
    result = pages(whole._replace(template=BOTH, bat_tu=four), CODE, found, ())
    # No letter of the new parts is missing from the font.
    assert "□" not in json.dumps(
        [result.data["bat_tu"], result.data["compare"]], ensure_ascii=False
    )
    assert built(result)


def test_a_rough_time_beside_a_term_is_refused_by_name() -> None:
    # Lập Xuân 2024 came at 15:26.
    near = birth(date="2024-02-04", time={"kind": "branch", "branch": "than"})
    with pytest.raises(ReportError) as refused:
        four_pillars(near, YEAR)
    assert (refused.value.status, refused.value.code) == (409, "TERM_BOUNDARY")


def test_what_the_four_pillars_cannot_do_has_a_code() -> None:
    for given, year, code in [
        (birth(date="1900-01-31"), 1950, "BAT_TU_UNSUPPORTED"),
        # Born before Tết and after Lập Xuân would be the other way round: a year too early.
        (birth(), 1989, "YEAR_OUT_OF_RANGE"),
    ]:
        with pytest.raises(ReportError) as refused:
            four_pillars(given, year)
        assert refused.value.code == code
