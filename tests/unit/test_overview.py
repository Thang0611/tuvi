"""FR-25. The free overview is put together from chart facts and quotations, without any AI."""

import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker

from src.application.overview import overview
from src.domain import rulesets
from src.domain import tuvi_rules as rules
from src.domain.knowledge.evidence import Library
from src.domain.knowledge.facts import Facts, slug
from src.domain.tuvi_engine import Basis
from tests.unit.test_knowledge_evidence import (
    EMPTY_CAREER,
    FIXTURES,
    SCHOOL,
    SOURCE,
    book,
    charts,
    facts_of,
    pack_units,
    star,
    unit,
)

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
SPEC = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
CHECK = Draft202012Validator(
    {"$ref": "#/components/schemas/ChartOverview", "components": SPEC["components"]},
    format_checker=FormatChecker(),
)
LIBRARY = Library([SOURCE], pack_units())
IDENT = "10000000-0000-4000-8000-000000000001"
VERDICT = {
    "verdict": "verified",
    "reviewer": "Người đọc thử",
    "reference": "Sách giả, trang 3",
    "reviewed_on": "2026-12-31",
}


def compose(facts: Facts, library: Library | None = LIBRARY, **more: Any) -> dict[str, Any]:
    version = more.pop("version", "thu-1" if library else None)
    result = overview({"chart_version_id": IDENT, **facts.chart}, version, library, **more)
    CHECK.validate(result)
    return result


def section(result: dict[str, Any], ident: str) -> dict[str, Any]:
    return next(item for item in result["sections"] if item["id"] == ident)


def with_care(*care: str) -> dict[str, Any]:
    return unit("nang", star("Tử Vi"), quote="Câu nặng nề.", care=list(care))


def test_three_sections_open_with_the_chart() -> None:
    facts = facts_of(Basis(1990, 5, 12, 3, False))
    result = compose(facts)
    assert [item["id"] for item in result["sections"]] == ["menh", "than", "menh_cuc"]
    menh, than, cuc = result["sections"]
    palace, body = facts.palace("menh"), facts.palace("than")
    assert (menh["palace"], than["palace"], cuc["palace"]) == ("menh", body.id, None)
    texts = [line["text"] for line in menh["facts"]]
    assert texts[0] == facts.text("menh.chi")
    for name in palace.majors:
        assert facts.text(f"menh.sao.{slug(name)}") in texts
    assert than["facts"][0]["text"] == facts.text("than_cu")
    assert [line["facts"] for line in cuc["facts"]] == [["ban_menh"], ["cuc"], ["menh_cuc"]]
    # The opposite palace first, then the two of the trine, each with its major stars.
    ring = [facts.palaces[(palace.branch + gap) % 12].id for gap in (6, 4, 8)]
    assert [line["facts"] for line in menh["links"]] == [
        [f"menh.{'xung_chieu' if at == 0 else 'tam_hop'}.{ident}", f"{ident}.chinh_tinh"]
        for at, ident in enumerate(ring)
    ]
    assert result["origin"] == "template"


def test_every_line_names_facts_and_every_quotation_its_page() -> None:
    printed = " ".join((FIXTURES / "sach-gia.md").read_text(encoding="utf-8").split())
    seen = 0
    for facts in charts(150, seed=11):
        result = compose(facts)
        known = {source["id"] for source in result["sources"]}
        for part in result["sections"]:
            for line in (*part["facts"], *part["links"]):
                assert line["text"] == ". ".join(facts.text(ident) for ident in line["facts"])
            for item in part["statements"]:
                seen += 1
                assert item["source"] in known and item["pages"][0] <= item["pages"][1]
                assert " ".join(item["quote"].split()) in printed
                for fact in item["facts"]:
                    assert fact["text"] == facts.text(fact["id"])
            for item in part["open"]:
                assert item["source"] in known
                assert all(reason["text"] for reason in item["reasons"])
    assert seen > 300


def test_heavy_statements_are_counted_not_shown() -> None:
    facts = next(item for item in charts(400) if "Tử Vi" in item.palace("menh").stars)
    library = Library([SOURCE], [with_care("cai_chet"), unit("nhe", star("Tử Vi"))])
    menh = section(compose(facts, library), "menh")
    assert [item["id"] for item in menh["statements"]] == ["nhe"]
    assert menh["hidden"] == 1
    # Neither the words nor the ID of a heavy statement leave the server.
    assert "nang" not in json.dumps(menh, ensure_ascii=False)
    heavy = unit("mo", {"is": "unread", "text": "x", "why": "unread"}, care=["phap_luat"])
    menh = section(compose(facts, Library([SOURCE], [heavy])), "menh")
    assert (menh["open"], menh["open_hidden"]) == ([], 1)


def test_an_opposite_statement_that_is_hidden_is_still_announced() -> None:
    facts = next(item for item in charts(400) if "Tử Vi" in item.palace("menh").stars)
    good = unit("tot", star("Tử Vi"), "a", polarity="tot")
    bad = unit("xau", star("Tử Vi"), "b", polarity="xau")
    both = Library([book("a"), book("b")], [good, bad])
    shown = {
        item["id"]: item["opposed"] for item in section(compose(facts, both), "menh")["statements"]
    }
    assert shown == {"tot": ["xau"], "xau": ["tot"]}
    label = {c["group"]: c["label"] for c in section(compose(facts, both), "menh")["coverage"]}
    assert label["chinh_tinh"] == "trai_nhau"
    heavy = Library([book("a"), book("b")], [good, bad | {"care": ["cai_chet"]}])
    menh = section(compose(facts, heavy), "menh")
    assert [item["opposed"] for item in menh["statements"]] == [["xau"]]


def test_body_in_the_same_palace_repeats_nothing() -> None:
    same = other = 0
    for facts in charts(300, seed=5):
        menh, than, _ = compose(facts)["sections"]
        ids = {item["id"] for item in (*menh["statements"], *menh["open"])}
        again = ids & {item["id"] for item in (*than["statements"], *than["open"])}
        assert facts.body is not None
        if facts.body.id == "menh":
            same += 1
            assert not again and than["links"] == [] and than["coverage"] == []
            assert [line["facts"] for line in than["facts"]] == [["than_cu"]]
            assert (than["hidden"], than["open_hidden"]) == (0, 0)
        else:
            other += 1
            assert than["links"] and than["facts"][1]["facts"] == [f"{facts.body.id}.chi"]
    assert same > 10 and other > 100


def test_statements_about_the_person_have_their_own_section() -> None:
    kinds: Counter[str] = Counter()
    for facts in charts(80, seed=2):
        menh, _, cuc = compose(facts)["sections"]
        (item,) = cuc["statements"]
        assert item["about"] is None and [fact["id"] for fact in item["facts"]] == ["menh_cuc"]
        assert item["id"] not in {row["id"] for row in menh["statements"]}
        kinds[facts.menh_cuc] += 1
    assert len(kinds) == 5


def test_the_star_a_statement_is_about_and_the_order() -> None:
    facts = next(
        item
        for item in charts(900)
        if {"Tử Vi", "Kình Dương"} <= item.palace("menh").stars.keys()
        and item.palace("menh").branch == 6
    )
    here = {"is": "branch", "in": ["Ngọ"]}
    both = {"all": [star("Kình Dương"), star("Tử Vi")]}
    units = [
        unit("vi_tri", here),
        unit("kinh", star("Kình Dương")),
        unit("chung", star("Tử Vi")),
        unit("hep", {"all": [star("Tử Vi"), here]}),
        unit("kinh_tu", both),
    ]
    order = [
        (item["id"], item["about"], item["general"])
        for item in section(compose(facts, Library([SOURCE], units)), "menh")["statements"]
    ]
    # Major stars first, the narrower statement before the general one, places last.
    assert order == [
        ("hep", "Tử Vi", False),
        ("chung", "Tử Vi", True),
        ("kinh_tu", "Kình Dương", False),
        ("kinh", "Kình Dương", True),
        ("vi_tri", None, True),
    ]


def test_a_borrowed_star_is_named_and_marked() -> None:
    empty = next(item for item in charts(200) if not item.palace("menh").majors)
    lender = empty.opposite("menh")
    name = lender.majors[0]
    library = Library([SOURCE], [unit("muon", star(name), borrow=True)])
    menh = section(compose(empty, library), "menh")
    (item,) = menh["statements"]
    assert (item["about"], item["borrowed"]) == (name, True)
    assert {fact["id"] for fact in item["facts"]} == {
        f"menh.xung_chieu.{lender.id}",
        f"{lender.id}.sao.{slug(name)}",
    }
    assert menh["facts"][1]["facts"] == ["menh.chinh_tinh"]
    assert "không có chính tinh" in menh["facts"][1]["text"]


def test_what_else_a_palace_holds_can_be_the_subject() -> None:
    names: set[str] = set()
    units = [
        unit("trong", {"is": "marker", "marker": "Vô chính diệu"}),
        unit("tuan", {"is": "marker", "marker": "Tuần"}),
        unit("khong_triet", {"not": {"is": "marker", "marker": "Triệt"}}),
        unit("loc", {"is": "hoa", "hoa": "Lộc", "at": "here"}),
    ]
    subject = {"trong": "Vô chính diệu", "tuan": "Tuần", "khong_triet": None, "loc": "Hóa Lộc"}
    for facts in charts(60, seed=8):
        rows = section(compose(facts, Library([SOURCE], units)), "menh")["statements"]
        assert all(item["about"] == subject[item["id"]] for item in rows)
        names |= {item["id"] for item in rows}
    assert names == subject.keys()


def test_facts_of_this_palace_come_first() -> None:
    facts = facts_of(EMPTY_CAREER)
    far = next(name for name, seat in facts.where.items() if seat.id == "tat_ach")
    when = {"all": [{"not": star(far)}, {"is": "branch", "in": [facts_branch(facts)]}]}
    menh = section(compose(facts, Library([SOURCE], [unit("a", when)])), "menh")
    (item,) = menh["statements"]
    assert [fact["id"] for fact in item["facts"]] == ["menh.chi", f"tat_ach.sao.{slug(far)}"]


def facts_branch(facts: Facts) -> str:
    return facts.text("menh.chi").rpartition(" ")[2]


def test_without_knowledge_the_chart_still_speaks() -> None:
    facts = charts(1)[0]
    result = compose(facts, None)
    assert result["knowledge_version"] is None and result["sources"] == []
    for part in result["sections"]:
        assert part["facts"] and part["statements"] == part["open"] == []
        assert part["hidden"] == part["open_hidden"] == 0
        assert {item["label"] for item in part["coverage"]} <= {"chua_co"}


def test_a_book_of_another_school_stays_out() -> None:
    facts = facts_of(Basis(1990, 5, 12, 3, False), SCHOOL)
    result = compose(facts)
    # Knowledge is served, only none of it fits how this chart was cast.
    assert result["knowledge_version"] == "thu-1" and result["sources"] == []
    assert not any(part["statements"] or part["open"] for part in result["sections"])


def test_expert_status_is_empty_until_a_person_says_so() -> None:
    facts = next(item for item in charts(400) if "Tử Vi" in item.palace("menh").stars)
    library = Library([SOURCE], [unit("a", star("Tử Vi")), unit("b", star("Tử Vi"))])
    menh = section(compose(facts, library, reviews={"a": VERDICT}), "menh")
    assert {item["id"]: item["expert"] for item in menh["statements"]} == {"a": VERDICT, "b": None}


def test_a_changed_rule_table_leaves_its_statements_open() -> None:
    facts = next(item for item in charts(400) if item.palace("menh") is item.hoa["Khoa"])
    row = [facts.carrier[kind] for kind in rules.HOA_TYPES]
    row[2] = next(name for name in ("Tả Phù", "Hữu Bật") if name not in row)
    changed = rulesets.build(
        "TEST-2026.12",
        {"options": dict(rules.DEFAULT_OPTIONS), "tables": {"tu_hoa": {facts.stem: row}}},
    )
    library = Library([SOURCE], [unit("khoa", {"is": "hoa", "hoa": "Khoa", "at": "here"})])
    menh = section(compose(facts, library, ruleset=changed), "menh")
    assert menh["statements"] == [] and [item["id"] for item in menh["open"]] == ["khoa"]
    assert section(compose(facts, library), "menh")["statements"][0]["id"] == "khoa"


def test_the_example_of_the_contract_is_what_the_code_writes() -> None:
    chart = json.loads((CONTRACTS / "examples/chart.json").read_text(encoding="utf-8"))
    result = overview(chart, "vi-du", LIBRARY)
    assert result == json.loads((CONTRACTS / "examples/overview.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("part", ["fact", "page"])
def test_the_contract_refuses_a_line_without_ground(part: str) -> None:
    result = json.loads((CONTRACTS / "examples/overview.json").read_text(encoding="utf-8"))
    CHECK.validate(result)
    if part == "fact":
        result["sections"][0]["facts"][0]["facts"] = []
    else:
        del result["sections"][0]["statements"][0]["pages"]
    assert not CHECK.is_valid(result)


def test_choosing_for_a_whole_chart_is_quick() -> None:
    """A guard against accidents. The real figure is measured on the real book."""
    many = charts(40, seed=9)
    started = time.perf_counter()
    for facts in many:
        overview({"chart_version_id": IDENT, **facts.chart}, "thu-1", LIBRARY)
    assert (time.perf_counter() - started) / len(many) < 0.05
