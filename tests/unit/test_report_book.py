"""FR-65, FR-71. The reports that tell all twelve palaces and name no book. Made-up people."""

import json
import re
from functools import cache
from pathlib import Path

import pytest

from src.adapters.typeset import typeset
from src.adapters.writers import MODELS, Call
from src.application.chart_map import chart_map
from src.application.essay import ESSAY, compose_essay
from src.application.reading import PROMPTS, compose, message
from src.application.report import TEMPLATE, Content
from src.application.report_bat_tu import four_pillars
from src.application.report_book import printed
from src.application.report_pages import Misfit, Pages, Written
from src.application.report_templates import BOTH, TEMPLATES
from src.domain import tuvi_rules as rules
from src.domain.knowledge.verify import form, verify
from tests.unit.test_report_pages import CODE, FULLEST, LIBRARY, articles, frozen

WORKER = Path(__file__).parents[2] / "apps/worker"
BARE = {"knowledge_version": "thu-1", "sources": [], "sections": []}
PALACES = [ident for ident, _ in rules.PALACES]


def told(template: str = TEMPLATE, **changes: object) -> Content:
    whole = frozen(**changes)  # type: ignore[arg-type]
    four = four_pillars(whole.chart["birth"]["input"], 2027) if template == BOTH else None
    return whole._replace(template=template, overview=BARE, map=chart_map(whole.chart), bat_tu=four)


def essay(whole: Content, section: str) -> Written:
    pack = compose_essay(whole.chart, section, compose(whole.chart, section, "thu-1", LIBRARY))
    assert pack is not None
    asked = Call(PROMPTS[ESSAY], message(pack), 9000, 30, form(pack))
    verdict = verify(MODELS["gia-lap"].make().write(asked).text, pack)
    assert verdict.article is not None, verdict.problems
    return Written(section, pack, verdict.article, "gia-lap", "gia-lap", True)


def with_essays(whole: Content) -> tuple[Content, list[Written]]:
    rows = [
        {**row, "kind": "article" if row["id"] in {"quan_loc", "tat_ach"} else row["kind"]}
        for row in whole.sections
    ]
    whole = whole._replace(sections=rows)  # type: ignore[arg-type]
    plain = {one.section: one for one in articles(frozen())}
    return whole, [
        essay(whole, ident) if ident in {"quan_loc", "tat_ach"} else plain[ident]
        for ident in whole.articles()
    ]


@cache
def full() -> tuple[Content, list[Written], Pages]:
    whole, found = with_essays(told())
    return whole, found, printed(whole, CODE, found, ())


def test_every_palace_has_a_chapter_with_something_to_read() -> None:
    for opened in ((), ("menh", "quan_loc")):
        whole = told(opened=opened)
        found = [one for one in articles(frozen()) if one.section in whole.articles()]
        result = printed(whole, CODE, found, ())
        assert [one["id"] for one in result.data["sections"]][:12] == PALACES
        assert result.chapters[:2] == ["la_so", "noi_bat"] and result.chapters[-1] == "gioi_han"
        for one in result.data["sections"]:
            assert one["parts"] and one["facts"] and one["status"]
            assert all(part["paragraphs"] and part["basis"] for part in one["parts"])
        # A topic is never told from points, so it is named with the reason.
        assert len(result.data["unread"]) == 3 and "chuyen_de" in result.chapters


def test_an_essay_is_printed_whole_and_in_its_palace() -> None:
    whole, found, result = full()
    shown = {one["id"]: one for one in result.data["sections"]}
    for one in found:
        if "sections" not in one.article:
            continue
        here = shown[one.section]
        assert (
            here["summary"] == one.article["summary"] and here["next"] == one.article["follow_ups"]
        )
        assert [part["paragraphs"] for part in here["parts"]] == [
            part["paragraphs"] for part in one.article["sections"]
        ]
    assert "không thay cho khám chữa bệnh" in " ".join(shown["tat_ach"]["notes"])
    assert not result.data["unread"] and "chuyen_de" not in result.chapters


def test_no_book_is_named_and_nothing_is_quoted() -> None:
    _, found, result = full()
    said = json.dumps(
        {name: value for name, value in result.data.items() if name != "versions"},
        ensure_ascii=False,
    )
    for one in found:
        for book in one.pack["sources"]:
            assert book["title"] not in said
    for name in ("quotes", "where", "books"):
        assert f'"{name}"' not in said
    source = (WORKER / TEMPLATES[TEMPLATE].file).read_text(encoding="utf-8")
    assert not re.search("Sách nói|Sách viết|câu sách|Sách đã trích", source)


def test_a_part_falls_with_the_statement_behind_it() -> None:
    whole, found, before = full()
    one = next(one for one in found if one.section == "menh")
    source = one.article["claims"][0]["source_ids"][0]
    gone = next(row["unit"] for row in one.pack["statements"] if row["id"] == source)
    after = printed(whole, CODE, found, {gone})
    assert gone in before.units and gone not in after.units
    shown = next(one for one in after.data["sections"] if one["id"] == "menh")
    assert shown["withdrawn"] >= 1


def test_it_opens_again_as_it_was_frozen() -> None:
    whole = told(BOTH)
    assert Content.opened(whole.sealed()) == whole
    assert '"bat_tu"' not in told().sealed() and '"map"' not in frozen().sealed()


def test_a_report_of_both_needs_its_pillars() -> None:
    whole = told(BOTH)._replace(bat_tu=None)
    with pytest.raises(Misfit):
        printed(whole, CODE, articles(frozen()), ())


@pytest.mark.parametrize("template, sample", [(TEMPLATE, 0), (BOTH, 0), (TEMPLATE, FULLEST)])
def test_the_file_is_made(template: str, sample: int) -> None:
    if sample:
        whole = told(template, sample=sample, opened=(), name="Đặng Thị Ngọc Huyền Trân")
        found: list[Written] = []
    else:
        whole, found = with_essays(told(template))
    result = printed(whole, CODE, found, ())
    assert ("bat_tu" in result.chapters) == (template == BOTH)
    source = (WORKER / TEMPLATES[template].file).read_bytes()
    file = typeset(source, result.data, result.chapters)
    assert 15 <= file.pages <= 70
