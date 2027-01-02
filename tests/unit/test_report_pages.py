"""FR-65, FR-68. What a report prints, before anything is typeset. Made-up people and a made-up book."""

import json
import re
from collections.abc import Collection, Mapping
from datetime import date
from functools import cache
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from src.adapters.writers import MODELS, Call
from src.application.overview import overview
from src.application.reading import (
    PROMPTS,
    SILENT,
    Count,
    compose,
    message,
    prompt_of,
    quotable,
    units_of,
)
from src.application.report import FIRST, Content, Section, content, contents
from src.application.report_pages import Misfit, Pages, Written, named_in, pages, quoted
from src.application.shop import SECTIONS
from src.domain import tuvi_rules as rules
from src.domain.chart import build_chart
from src.domain.knowledge.evidence import Library
from src.domain.knowledge.facts import BRANCHES
from src.domain.knowledge.tone import CUT
from src.domain.knowledge.verify import form, verify
from src.domain.periods import for_year
from src.domain.rule_samples import GENERATED
from tests.unit.test_knowledge_evidence import SOURCE, pack_units, unit

IDENT = "10000000-0000-4000-8000-000000000001"
CODE = "TVP7KQ2M9XC"
NAME = "Người Thử Một"
# Ten lucky stars beside one major one: the fullest palace among the made-up births.
FULLEST = 192
# Sentences that hold for anybody, as no real book has them. {} is the palace.
SAYS = (
    "{}: làm việc gì cũng thong thả, trước chậm sau nhanh, càng về sau càng vững.",
    "Cung {} được nhiều người giúp đỡ,\ncó việc khó vẫn tìm ra lối đi.",
    "{}: hay lo xa, tiêu tiền có chừng mực, việc nhỏ cũng tính trước, nên ít khi bị động.",
    "Bàn về cung {}: tính tình rộng rãi, giao thiệp khéo, được bạn bè quý trọng, công việc hay "
    "gặp người dẫn đường, tiền bạc đến chậm mà giữ được lâu.",
)
EVERYWHERE = {"is": "branch", "in": list(BRANCHES)}
SOURCES = [
    SOURCE
    | {
        "relations": [
            {
                "palace": here,
                "with": ["menh"],
                "page": 5,
                "quote": "Xem cung này phải xem cả Mệnh",
            }
            for here in ("quan_loc", "phu_the", "tai_bach")
        ]
    }
]
LIBRARY = Library(
    SOURCES,
    [
        *pack_units(),
        *(
            unit(
                sha256(f"{here}-{at}".encode()).hexdigest()[:20],
                # The last one is for a woman.
                {"all": [EVERYWHERE, {"is": "sex", "sex": "female"}]} if at == 3 else EVERYWHERE,
                scope=[here],
                # "Phúc Đức" is also a star, and a sentence that names one is another matter.
                quote=text.format(name.removesuffix(" Đức")),
                pages=[10 + at, 10 + at + at % 2],
            )
            for here, name in rules.PALACES
            for at, text in enumerate(SAYS)
        ),
    ],
)


@cache
def chart(sample: int = 0) -> dict[str, Any]:
    return {"chart_version_id": IDENT, **build_chart(GENERATED[sample]["input"])}


def written(facts: Mapping[str, Any], section: str) -> Written:
    """An article as the worker of readings leaves it, by the simulated model."""
    pack = compose(facts, section, "thu-1", LIBRARY)
    assert pack is not None, section
    asked = Call(PROMPTS[prompt_of(pack, "cung-2")], message(pack), 9000, 30, form(pack))
    verdict = verify(MODELS["gia-lap"].make().write(asked).text, pack)
    assert verdict.article is not None, verdict.problems
    return Written(section, pack, verdict.article, "gia-lap", "gia-lap", True)


def frozen(
    sample: int = 0,
    name: str = NAME,
    opened: Collection[str] = tuple(SECTIONS),
    counts: Mapping[str, Count] | None = None,
    year: int = 2027,
) -> Content:
    """What the API freezes for this made-up birth."""
    facts = chart(sample)
    values = {
        "name": name,
        "birth": facts["birth"]["input"],
        "birth_date": facts["birth"]["solar"],
        "chart": facts,
    }
    bare = {key: value for key, value in facts.items() if key != "chart_version_id"}
    period = {"chart_version_id": IDENT, **for_year(bare, year)}
    return content(
        values,
        period,
        overview(facts, "thu-1", LIBRARY),
        contents(counts or quotable(facts, LIBRARY), opened, ()),
        date(2027, 1, 2),
        FIRST,
    )


def articles(whole: Content) -> list[Written]:
    return [written(whole.chart, section) for section in whole.articles()]


def made(
    whole: Content | None = None,
    found: list[Written] | None = None,
    gone: Collection[str] = (),
) -> Pages:
    whole = whole or frozen()
    return pages(whole, CODE, articles(whole) if found is None else found, gone)


def said(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def test_the_chapters_follow_the_frozen_list() -> None:
    whole = frozen()
    result = made(whole)
    sections = whole.articles()
    assert len(sections) == 14
    assert result.chapters == ["la_so", "tong_quan", *sections, "khong_luan", "nam_xem", "gioi_han"]
    assert [one["id"] for one in result.data["articles"]] == sections
    titles = [one["title"] for one in result.data["articles"]]
    assert titles[0] == "Cung Mệnh" and titles[-1] == "Chuyên đề Quản lý tiền"
    # It goes to the template as JSON.
    assert json.loads(json.dumps(result.data)) == result.data


def test_what_has_no_article_is_named_with_the_reason() -> None:
    counts = {ident: Count(5, 1) for ident in SECTIONS} | {"phu_mau": Count(1, 0)}
    whole = frozen(opened=["menh", "phu_mau", "tat_ach"], counts=counts)
    rows = {row["name"]: row["why"] for row in made(whole).data["unread"]}
    assert len(rows) == 14 and "Cung Mệnh" not in rows
    assert "nói quá ít" in rows["Cung Phụ Mẫu"]
    assert "không luận" in rows["Cung Tật Ách"]
    assert "chưa được mở" in rows["Cung Quan Lộc"]


def test_the_palace_of_illness_is_never_read() -> None:
    assert SILENT == {"tat_ach"}
    assert [row["name"] for row in made().data["unread"]] == ["Cung Tật Ách"]


def test_an_article_shows_its_ground() -> None:
    whole = frozen()
    found = articles(whole)
    shown = made(whole, found).data["articles"][0]
    article, pack = found[0].article, found[0].pack
    assert len(shown["claims"]) == len(article["claims"])
    given = {item["id"]: item for item in pack["statements"]}
    for claim, stored in zip(shown["claims"], article["claims"], strict=True):
        for part in ("title", "interpretation", "insight", "advice"):
            assert claim[part] == stored[part]
        assert claim["basis"] == [pack["facts"][ident] for ident in stored["fact_ids"]]
        assert {quote["text"] for quote in claim["quotes"]} == {
            given[ident]["quote"] for ident in stored["source_ids"]
        }
        for quote in claim["quotes"]:
            assert re.fullmatch(r"Sách giả để thử, trang \d+(–\d+)?", quote["where"])
    assert shown["summary"] == article["summary"]["text"]
    assert shown["limitations"] == article["limitations"]
    assert shown["question"] == article["next_question"]


def test_a_simulated_article_says_so_and_so_does_the_cover() -> None:
    whole = frozen()
    found = articles(whole)
    result = made(whole, found)
    assert result.data["simulated"]
    assert all("giả lập" in one["status"] for one in result.data["articles"])
    real = [one._replace(simulated=False) for one in found]
    result = made(whole, real)
    assert not result.data["simulated"]
    status = result.data["articles"][0]["status"]
    assert status.startswith("Bài do AI viết") and "Chưa có người có chuyên môn" in status


def test_what_rests_on_a_withdrawn_statement_is_left_out() -> None:
    whole = frozen()
    found = articles(whole)
    before = made(whole, found)
    for part in (0, 1):
        source = found[0].article["claims"][part]["source_ids"][0]
        gone = next(row["unit"] for row in found[0].pack["statements"] if row["id"] == source)
        assert gone in before.units
        quote = next(row["quote"] for row in found[0].pack["statements"] if row["unit"] == gone)
        after = made(whole, found, {gone})
        assert gone not in after.units
        first = after.data["articles"][0]
        assert first["withdrawn"] >= 1
        assert len(first["claims"]) + first["withdrawn"] == len(found[0].article["claims"])
        # Not in the overview either, nor anywhere else.
        assert said(quote)[1:-1] in said(before.data)
        assert said(quote)[1:-1] not in said(after.data)


def test_a_statement_withdrawn_from_the_overview_alone() -> None:
    whole = frozen()
    shown = [row for part in whole.overview["sections"] for row in part["statements"]]
    for row in shown:
        after = made(whole, gone={row["id"]})
        assert row["id"] not in after.units


def test_every_printed_statement_is_on_the_list() -> None:
    """A book can be withdrawn later, and then every file that quotes it has to go."""
    whole = frozen()
    found = articles(whole)
    result = made(whole, found)
    by_quote = {row["quote"]: row["id"] for row in LIBRARY.units.values()}
    printed = {
        by_quote[quote["text"]]
        for one in result.data["articles"]
        for claim in one["claims"]
        for quote in claim["quotes"]
    } | {
        by_quote[item["text"]]
        for part in result.data["overview"]["parts"]
        for group in part["groups"]
        for item in group["items"]
    }
    assert printed <= set(result.units)
    assert result.units == sorted(set(result.units))
    # What a summary rests on counts too: with it gone, the summary goes.
    summed = {
        row["unit"]
        for one in found
        for row in one.pack["statements"]
        if row["id"] in one.article["summary"]["source_ids"]
    }
    assert summed <= set(result.units)
    # And nobody is asked about fewer.
    assert set(result.units) <= quoted(whole, found)
    assert all(units_of(one.pack) <= quoted(whole, found) for one in found)


def test_articles_that_do_not_belong_here_are_refused() -> None:
    whole = frozen()
    found = articles(whole)
    other = dict(found[0].pack) | {"chart_version_id": IDENT.replace("1", "2")}
    for wrong in (
        found[1:],
        [*found, found[0]],
        [found[1], found[0], *found[2:]],
        [found[0]._replace(pack=other), *found[1:]],
        [found[0]._replace(pack=found[1].pack), *found[1:]],
    ):
        with pytest.raises(Misfit) as caught:
            made(whole, wrong)
        assert str(caught.value) in ("sections", "chart", "subject")


def test_the_cover_says_who_when_and_how_sure() -> None:
    data = made().data
    facts = chart()
    assert data["name"] == NAME and not data["name_cut"]
    assert data["code"] == CODE and data["made_on"] == "02/01/2027"
    rows = {row["label"]: row["text"] for row in data["birth"]}
    day = date.fromisoformat(facts["birth"]["solar"])
    assert rows["Dương lịch"] == day.strftime("%d/%m/%Y")
    lunar = facts["birth"]["lunar"]
    assert rows["Âm lịch"].startswith(f"{lunar['day']:02}/{lunar['month']:02}/{lunar['year']}")
    assert rows["Giờ sinh"].startswith(facts["birth"]["hour_branch"] + " · ")
    # The words of the site, so that nobody reads two different ones.
    site = Path("apps/web/lib/chart-facts.ts").read_text(encoding="utf-8")
    assert data["notice"] and f'notice="{data["notice"]}"' in site
    checked = frozen()
    checked = checked._replace(chart=dict(checked.chart) | {"status": "verified"})
    assert made(checked).data["notice"] is None


@pytest.mark.parametrize("sample", [0, 1, 50, FULLEST])
def test_the_board_holds_every_star_once(sample: int) -> None:
    whole = frozen(sample)
    board = made(whole).data["chart"]["palaces"]
    assert len(board) == 12
    assert len({(cell["column"], cell["row"]) for cell in board}) == 12
    assert all(cell["column"] in (0, 3) or cell["row"] in (0, 3) for cell in board)
    # Tỵ stands in the corner at the top left, and the year goes round with the clock.
    seat = {cell["seat"].split()[-1]: (cell["column"], cell["row"]) for cell in board}
    assert (seat["Tỵ"], seat["Ngọ"], seat["Dần"], seat["Hợi"]) == ((0, 0), (1, 0), (0, 3), (3, 3))
    for cell, palace in zip(board, whole.chart["palaces"], strict=True):
        printed = [
            star["name"]
            for group in ("major", "good", "bad", "thai_tue", "bac_si")
            for star in cell[group]
        ]
        assert sorted(printed) == sorted(star["name"] for star in palace["stars"])
        period = palace["major_period"]
        assert cell["years"] == f"{period['start_age']}–{period['end_age']}"
        assert cell["marks"] == [mark for mark in palace["markers"] if mark != "Vô chính diệu"]
        assert cell["body"] == palace["body"] and cell["stage"] == palace["life_stage"]
        for star in palace["stars"]:
            if star["hoa"]:
                assert said({"hoa": star["hoa"]})[1:-1] in said(cell)


def test_the_year_is_told_in_facts_alone() -> None:
    whole = frozen(1)
    year = made(whole).data["year"]
    names = {palace["id"]: palace["name"] for palace in whole.chart["palaces"]}
    period = whole.period
    assert (year["year"], year["can_chi"], year["age"]) == (2027, period["can_chi"], period["age"])
    assert year["major"]["palace"] == names[period["major"]["palace_id"]]
    assert year["minor"] == names[period["minor"]["palace_id"]]
    assert sum(len(row["stars"]) for row in year["stars"]) == len(period["stars"])
    assert [row["type"] for row in year["hoa"]] == ["Lộc", "Quyền", "Khoa", "Kỵ"]


def test_versions_and_books() -> None:
    whole = frozen()
    data = made(whole).data
    rows = {row["label"]: row["text"] for row in data["versions"]}
    assert rows["Bản mẫu"] == whole.template
    assert rows["Quy tắc an sao"] == whole.chart["rules_version"]
    assert rows["Lịch"] == whole.chart["calendar_version"]
    assert rows["Bản tri thức"] == "thu-1"
    assert "gia-lap" in rows["Mô hình viết"]
    assert len(data["books"]) == 1 and "Sách giả để thử" in data["books"][0]
    # A book of which nothing is printed is not one of them.
    everything = quoted(whole, articles(whole))
    assert made(whole, gone=everything).data["books"] == []


def test_without_a_book_the_overview_says_so() -> None:
    whole = frozen()
    bare = whole._replace(overview=overview(whole.chart, None, None))
    shown = made(bare).data["overview"]
    assert "Chưa có tài liệu nào được dùng" in shown["gap"]
    assert all(not part["groups"] and part["empty"] is None for part in shown["parts"])


def test_sentences_that_disagree_point_at_each_other() -> None:
    whole = frozen()
    section = whole.overview["sections"][0]
    first, second = section["statements"][:2]
    first = first | {"opposed": [second["id"], "elsewhere", "nowhere"], "partial": True}
    other = whole.overview["sections"][2]
    far = first | {"id": "elsewhere", "opposed": []}
    sections = [
        section | {"statements": [first, second]},
        whole.overview["sections"][1],
        other | {"statements": [far]},
    ]
    whole = whole._replace(overview=dict(whole.overview) | {"sections": sections})
    notes = made(whole).data["overview"]["parts"][0]["groups"][0]["items"][0]["notes"]
    assert "chưa đối chiếu" in notes and "ở cùng mục này" in notes
    assert "ở mục Mệnh và Cục" in notes and "không hiện vì lời nặng nề" in notes
    # One that was withdrawn contradicts nobody any more.
    after = made(whole, gone={"elsewhere", "nowhere", second["id"]})
    assert "ngược lại" not in said(after.data["overview"])


def test_the_mark_of_a_cut_is_explained_only_where_there_is_one() -> None:
    whole = frozen()
    assert not made(whole).data["cut"]
    section = whole.overview["sections"][0]
    row = section["statements"][0] | {"quote": f"Hay lo {CUT} rồi cũng xong."}
    sections = [section | {"statements": [row]}, *whole.overview["sections"][1:]]
    assert made(whole._replace(overview=dict(whole.overview) | {"sections": sections})).data["cut"]


@pytest.mark.parametrize(
    ("name", "printed", "cut"),
    [
        ("Nguyễn Thị Hoàng Ánh", "Nguyễn Thị Hoàng Ánh", False),
        ("Żółć Ærøskøbing d'Été", "Żółć Ærøskøbing d'Été", False),
        ("Minh 🌸🌸", "Minh □", True),
        ("👩‍👩‍👧 Nhà mình", "□ Nhà mình", True),
        ("王小明", "□", True),
        ('#eval("1") $x$ <b>*a*</b> \\ [] @x `y`', '#eval("1") $x$ <b>*a*</b> \\ [] @x `y`', False),
    ],
)
def test_letters_no_font_has_are_shown_as_missing(name: str, printed: str, cut: bool) -> None:
    assert named_in(name) == (printed, cut)
    data = made(frozen(name=name)).data
    assert (data["name"], data["name_cut"]) == (printed, cut)


def test_no_letter_of_an_article_costs_the_file() -> None:
    assert "□" not in json.dumps(made(frozen()).data, ensure_ascii=False)
    whole = frozen()
    found = [written(whole.chart, one) for one in whole.articles()]
    first = found[0]
    article = json.loads(json.dumps(first.article))
    article["summary"]["text"] = "Khởi đầu ﬁnh gọn １２ rồi 王 tới…"
    found[0] = first._replace(article=article)
    data = pages(whole, "TVP7KQ2M9XC", found, set()).data
    told = json.dumps(data["articles"][0], ensure_ascii=False)
    assert "Khởi đầu finh gọn 12 rồi □ tới…" in told


def test_every_section_has_a_kind_that_is_known() -> None:
    odd: list[Section] = [{"id": "menh", "name": "Mệnh", "kind": "khac"}]  # type: ignore[typeddict-item]
    with pytest.raises(KeyError):
        made(frozen()._replace(sections=odd), [])
