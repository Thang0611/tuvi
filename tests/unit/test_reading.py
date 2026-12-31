"""FR-31, FR-75. What a model gets for one palace, what it is told and what readers see."""

import json
import re
from collections.abc import Iterator
from hashlib import sha256
from typing import Any

import pytest

from src.application.overview import overview
from src.application.reading import (
    LEAST,
    MOST,
    PROMPTS,
    compose,
    evidence_view,
    fingerprint,
    message,
    quotable,
    reader_article,
)
from src.domain import tuvi_rules as rules
from src.domain.chart import build_chart
from src.domain.knowledge.evidence import Library
from src.domain.knowledge.facts import BRANCHES, STEMS, Facts
from src.domain.knowledge.verify import Problem, verify
from src.domain.rule_samples import SAMPLES
from tests.unit.test_knowledge_evidence import SOURCE, charts, pack_units, star, unit

IDENT = "10000000-0000-4000-8000-000000000001"
LIBRARY = Library([SOURCE], pack_units())
KEY = "5" * 64
# All a message may say about the person. The notice a customer agrees to names the same things, so
# whoever adds one here writes a new notice as well.
PERSONAL = {"tuoi.can", "tuoi.chi", "ban_menh", "cuc", "menh_cuc", "gioi_tinh", "than_cu"}
# A changed prompt is another prompt. Give it a new name and pin that one as well.
PINNED = {"cung-1": "cfcef937c00b9c85cd4f97796b2249c78a0211449a9f54b43a3f2e748c7ce5ef"}


def chart_of(facts: Facts) -> dict[str, Any]:
    return {"chart_version_id": IDENT, **facts.chart}


def packs(count: int = 40, seed: int = 21, library: Library = LIBRARY) -> Iterator[dict[str, Any]]:
    for facts in charts(count, seed=seed):
        for palace, _ in rules.PALACES:
            pack = compose(chart_of(facts), palace, "thu-1", library)
            if pack is not None:
                yield pack


def two(*units: dict[str, Any]) -> tuple[Facts, Library]:
    """A chart with Tử Vi in Mệnh and a library of these statements."""
    facts = next(item for item in charts(400) if "Tử Vi" in item.palace("menh").stars)
    return facts, Library([SOURCE], units)


def test_a_pack_holds_what_the_overview_shows_for_the_palace() -> None:
    compared = 0
    for facts in charts(400, seed=5):
        chart = chart_of(facts)
        pack = compose(chart, "menh", "thu-1", LIBRARY)
        shown = overview(chart, "thu-1", LIBRARY)["sections"]
        listed = [*shown[0]["statements"], *shown[2]["statements"]]
        # The third section is about the birth alone. The reader has it here too, the model does not.
        assert (pack is None) == (len(shown[0]["statements"]) < LEAST)
        if pack is None:
            continue
        compared += 1
        evidence = pack["evidence"]
        assert (evidence["facts"], evidence["links"]) == (shown[0]["facts"], shown[0]["links"])
        assert {row["id"] for row in evidence["statements"]} == {row["id"] for row in listed}
        assert pack["palace"] == {"id": "menh", "name": "Mệnh"}
        assert pack["knowledge_version"] == "thu-1"
    assert compared > 30


def test_short_names_point_at_the_statements_of_the_pack() -> None:
    seen = 0
    for pack in packs(160):
        given, shown = pack["statements"], pack["evidence"]["statements"]
        assert [item["id"] for item in given] == [f"S{at}" for at in range(1, len(given) + 1)]
        by_unit = {row["id"]: row for row in shown}
        short = {item["unit"]: item["id"] for item in given}
        for item in given:
            row = by_unit[item["unit"]]
            assert item["quote"] == row["quote"] and item["general"] == row["general"]
            assert item["facts"] == [fact["id"] for fact in row["facts"]]
            assert item["opposed"] == [short[other] for other in row["opposed"]]
            assert all(pack["facts"][fact["id"]] == fact["text"] for fact in row["facts"])
            seen += 1
        assert set(pack["facts"]) == {ident for item in given for ident in item["facts"]}
        assert {book["id"] for book in pack["sources"]} == {row["source"] for row in shown}
    assert seen > 50


def test_a_model_gets_quotations_and_facts_and_only_the_named_things_about_the_person() -> None:
    looked = 0
    personal = set()
    seat = {"is": "branch", "in": list(BRANCHES)}
    about = (
        {"is": "sex", "sex": "male"},
        {"is": "stem", "in": list(STEMS[:5])},
        {"is": "year", "in": list(BRANCHES[:6])},
        {"is": "element", "in": list(rules.ELEMENTS[:3])},
    )
    everywhere = [ident for ident, _ in rules.PALACES]
    library = Library(
        [SOURCE],
        [
            *pack_units(),
            *(
                unit(f"nguoi-{at}", {"all": [seat, leaf]}, scope=everywhere, quote="Khéo tay.")
                for at, leaf in enumerate(about)
            ),
        ],
    )
    for sample in SAMPLES[:40]:
        chart = {"chart_version_id": IDENT, **build_chart(sample["input"])}
        birth, heaven = chart["birth"], chart["heaven"]
        for palace, name in rules.PALACES:
            pack = compose(chart, palace, "thu-1", library)
            if pack is None:
                continue
            looked += 1
            sent = message(pack)
            asked = json.loads(sent)
            assert set(asked) == {"palace", "facts", "statements"} and asked["palace"] == name
            assert all(
                set(item) == {"id", "quote", "facts", "opposed", "general", "layer"}
                for item in asked["statements"]
            )
            # Every fact has a statement that rests on it. Nothing is sent just in case.
            assert asked["facts"].keys() == {
                fact for item in asked["statements"] for fact in item["facts"]
            }
            personal |= {
                fact for fact in asked["facts"] if fact.partition(".")[0] not in dict(rules.PALACES)
            }
            # Not the date, not the hour, no pillar in one piece, no ID of the chart or a statement.
            private = [
                birth["solar"],
                birth["solar"][:4],
                birth["input"]["time"]["local"],
                *birth["pillars"].values(),
                heaven["can_chi"],
                heaven["nap_am"],
                IDENT,
                *(item["unit"] for item in pack["statements"]),
            ]
            assert not [value for value in private if value in sent]
    assert looked > 20
    assert {"gioi_tinh", "tuoi.can", "tuoi.chi", "ban_menh"} <= personal <= PERSONAL


def test_too_little_evidence_gives_no_pack() -> None:
    one = unit("mot", star("Tử Vi"))
    heavy = unit("nang", star("Tử Vi"), care=["cai_chet"])
    facts, library = two(one, heavy)
    assert compose(chart_of(facts), "menh", "thu-1", library) is None
    assert quotable(chart_of(facts), library)["menh"].statements == 1
    facts, library = two(one, heavy, unit("hai", star("Tử Vi")))
    pack = compose(chart_of(facts), "menh", "thu-1", library)
    assert pack is not None
    assert (len(pack["statements"]), pack["evidence"]["hidden"]) == (LEAST, 1)
    assert quotable(chart_of(facts), library)["menh"].statements == 2


def test_a_statement_only_a_hidden_one_contradicts_is_not_told() -> None:
    units = [
        unit("mot", star("Tử Vi")),
        unit("hai", star("Tử Vi")),
        unit("khen", star("Tử Vi"), polarity="tot"),
        unit("che-nang", star("Tử Vi"), polarity="xau", care=["cai_chet"]),
    ]
    facts, library = two(*units)
    pack = compose(chart_of(facts), "menh", "thu-1", library)
    assert pack is not None
    assert [item["unit"] for item in pack["statements"]] == ["mot", "hai"]
    # The reader sees it, marked as disputed, next to the number of hidden statements.
    shown = {row["id"]: row for row in pack["evidence"]["statements"]}
    assert shown["khen"]["opposed"] == ["che-nang"] and pack["evidence"]["hidden"] == 1
    assert quotable(chart_of(facts), library)["menh"].statements == 2


def test_a_statement_nobody_may_write_about_is_shown_but_not_told() -> None:
    """The checker refuses gambling and illness, so a writer is not handed a quotation on them."""
    units = [
        unit("mot", star("Tử Vi")),
        unit("hai", star("Tử Vi")),
        unit("bac", star("Tử Vi"), quote="Thích đánh bạc."),
        unit("khen", star("Tử Vi"), polarity="tot"),
        unit("che-yeu", star("Tử Vi"), polarity="xau", quote="Sức khỏe rất kém."),
        unit("nghe", star("Tử Vi"), quote="Làm thầy thuốc hay dạy học."),
    ]
    facts, library = two(*units)
    pack = compose(chart_of(facts), "menh", "thu-1", library)
    assert pack is not None
    assert [item["unit"] for item in pack["statements"]] == ["mot", "hai", "nghe"]
    shown = {row["id"] for row in pack["evidence"]["statements"]}
    assert shown == {item["id"] for item in units}
    assert quotable(chart_of(facts), library)["menh"].statements == 3


def test_a_statement_that_only_weighs_the_chart_is_shown_but_not_told() -> None:
    """Without its reason, which no article may tell, nothing is left of it but a hint at the birth."""
    facts, _ = two()
    units = [
        unit("mot", star("Tử Vi")),
        unit("hai", star("Tử Vi")),
        unit("tang", star("Tử Vi"), quote="Như vậy là thuận lý độ số gia tăng."),
        unit("giam", star("Tử Vi"), quote="Rất xấu, độ số cũng bị chiết giảm một phần."),
        unit("cuc", {"is": "menh_cuc", "in": [facts.menh_cuc]}, quote="Cũng được tốt đẹp."),
        unit("giau", star("Tử Vi"), quote="Gặp Lộc độ số gia tăng, được giàu có."),
    ]
    library = Library([SOURCE], units)
    pack = compose(chart_of(facts), "menh", "thu-1", library)
    assert pack is not None
    assert [item["unit"] for item in pack["statements"]] == ["mot", "hai", "giau"]
    assert "menh_cuc" not in pack["facts"]
    assert {row["id"] for row in pack["evidence"]["statements"]} == {item["id"] for item in units}
    assert quotable(chart_of(facts), library)["menh"].statements == 3


def test_the_count_of_a_palace_is_what_its_pack_would_hold() -> None:
    for facts in charts(30, seed=14):
        counts = quotable(chart_of(facts), LIBRARY)
        for palace, _ in rules.PALACES:
            pack = compose(chart_of(facts), palace, "thu-1", LIBRARY)
            if pack is None:
                assert counts[palace].statements < LEAST
                continue
            layers = [item["layer"] for item in pack["statements"]]
            assert counts[palace] == (len(layers), layers.count("rieng"))


def test_a_palace_with_nothing_about_this_person_says_so_beforehand() -> None:
    """Everybody with the same major star in the same place would read the same article."""
    facts, common = two(unit("mot", star("Tử Vi")), unit("hai", star("Tử Vi")))
    assert quotable(chart_of(facts), common)["menh"] == (2, 0)
    of_them = {"all": [star("Tử Vi"), {"is": "sex", "sex": facts.sex}]}
    closer = Library([SOURCE], [*common.units.values(), unit("ba", of_them)])
    assert quotable(chart_of(facts), closer)["menh"] == (3, 1)


def test_no_library_and_every_palace_counted() -> None:
    facts = charts(1)[0]
    counts = quotable(chart_of(facts), None)
    assert list(counts) == [ident for ident, _ in rules.PALACES]
    assert set(counts.values()) == {(0, 0)}


def test_a_long_list_is_cut_but_a_disagreement_stays_whole() -> None:
    crowd = [unit(f"chung-{at}", star("Tử Vi"), layer="khung") for at in range(MOST + 10)]
    pair = [
        unit("khen", star("Tử Vi"), polarity="tot", layer="rieng"),
        unit("che", star("Tử Vi"), polarity="xau", layer="rieng"),
    ]
    facts, library = two(*crowd, *pair)
    pack = compose(chart_of(facts), "menh", "thu-1", library)
    assert pack is not None
    given = {item["unit"]: item for item in pack["statements"]}
    assert len(given) == MOST
    # What sets this person apart goes first, and nobody hears one side only.
    assert {"khen", "che"} <= given.keys()
    assert given["khen"]["opposed"] == [given["che"]["id"]]
    # The reader still gets everything.
    assert len(pack["evidence"]["statements"]) == MOST + 12


def test_the_same_evidence_has_the_same_fingerprint() -> None:
    first, second = two(unit("mot", star("Tử Vi")), unit("hai", star("Tử Vi")))
    chart = chart_of(first)
    pack = compose(chart, "menh", "thu-1", second)
    assert pack is not None
    mark = fingerprint(pack, "gia-lap", "cung-1", KEY)
    assert re.fullmatch("[a-f0-9]{64}", mark)
    again = compose(chart | {"chart_version_id": IDENT[:-1] + "2"}, "menh", "thu-2", second)
    assert again is not None and fingerprint(again, "gia-lap", "cung-1", KEY) == mark
    assert fingerprint(pack, "khac", "cung-1", KEY) != mark
    assert fingerprint(pack, "gia-lap", "cung-2", KEY) != mark
    # Births are few enough to try them all, so nobody may compute a mark without the key.
    assert fingerprint(pack, "gia-lap", "cung-1", "6" * 64) != mark
    # Other words, and the same words as another statement.
    for changed in (
        unit("hai", star("Tử Vi"), quote="Câu khác."),
        unit("ba", star("Tử Vi"), quote="Câu hai."),
    ):
        _, other = two(unit("mot", star("Tử Vi")), changed)
        found = compose(chart, "menh", "thu-1", other)
        assert found is not None and fingerprint(found, "gia-lap", "cung-1", KEY) != mark


def test_a_repair_brings_back_the_draft_and_what_was_wrong() -> None:
    pack = next(packs())
    found = [Problem("name", "claims.0.interpretation", "“Phá Quân”: bỏ tên này.")]
    asked = json.loads(message(pack, "{bản nháp hỏng", found))
    assert asked["draft"] == "{bản nháp hỏng"
    assert asked["problems"] == [
        {"at": "claims.0.interpretation", "detail": "“Phá Quân”: bỏ tên này."}
    ]
    assert asked["statements"] == json.loads(message(pack))["statements"]


def test_a_prompt_keeps_its_words_under_its_name() -> None:
    assert {name: sha256(text.encode()).hexdigest() for name, text in PROMPTS.items()} == PINNED


@pytest.mark.parametrize("text", PROMPTS.values(), ids=PROMPTS)
def test_a_prompt_names_every_key_it_talks_about(text: str) -> None:
    for key in (
        "palace", "facts", "statements", "quote", "opposed", "general", "layer", "draft",
        "problems", "claims", "interpretation", "fact_ids", "source_ids", "limitations",
        "next_question",
    ):  # fmt: skip
        assert key in text, key


def article(pack: dict[str, Any], *cited: list[str]) -> dict[str, Any]:
    by_id = {item["id"]: item for item in pack["statements"]}
    return {
        "claims": [
            {
                "interpretation": "Ý này có thể ngắn.",
                "fact_ids": by_id[idents[0]]["facts"],
                "source_ids": idents,
            }
            for idents in cited
        ],
        "limitations": ["Chỉ dựa vào một sách."],
        "next_question": "Bạn thấy sao?",
    }


def test_readers_get_facts_in_words_and_real_statement_ids() -> None:
    pack = next(item for item in packs() if len(item["statements"]) > 2)
    shown = reader_article(pack, article(pack, ["S1"], ["S2", "S3"]), set())
    units = [item["unit"] for item in pack["statements"]]
    assert [claim["statements"] for claim in shown["claims"]] == [units[:1], units[1:3]]
    for claim in shown["claims"]:
        assert claim["facts"] and all(
            pack["facts"][fact["id"]] == fact["text"] for fact in claim["facts"]
        )
    assert shown["withdrawn"] == 0
    assert shown["limitations"] == ["Chỉ dựa vào một sách."]


def test_a_withdrawn_statement_takes_its_claims_with_it() -> None:
    pack = next(item for item in packs() if len(item["statements"]) > 2)
    units = [item["unit"] for item in pack["statements"]]
    gone = {units[2]}
    shown = reader_article(pack, article(pack, ["S1"], ["S2", "S3"]), gone)
    assert [claim["statements"] for claim in shown["claims"]] == [units[:1]]
    assert shown["withdrawn"] == 1
    evidence = evidence_view(pack, gone)
    assert units[2] not in {row["id"] for row in evidence["statements"]}
    assert len(evidence["statements"]) == len(pack["evidence"]["statements"]) - 1
    assert not any(units[2] in row["opposed"] for row in evidence["statements"])
    # The stored pack is left alone.
    assert units[2] in {row["id"] for row in pack["evidence"]["statements"]}


def test_the_checker_reads_a_pack_as_it_is() -> None:
    pack = next(packs())
    first = pack["statements"][0]
    verdict = verify(json.dumps(article(pack, [first["id"]]), ensure_ascii=False), pack)
    # The shape is right and the sources exist. Only the made-up words are too short.
    assert {problem.code for problem in verdict.problems} <= {"length", "impersonal"}
