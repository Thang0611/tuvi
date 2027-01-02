"""FR-31, FR-75. What a model gets for one palace, what it is told and what readers see."""

import json
import re
from collections.abc import Iterator
from hashlib import sha256
from typing import Any

import pytest

from src.application.answering import REPLY
from src.application.essay import ESSAY, TOPIC_ESSAY
from src.application.overview import overview
from src.application.reading import (
    LEAST,
    MOST,
    PROMPTS,
    Count,
    compose,
    evidence_view,
    fingerprint,
    message,
    quotable,
    reader_article,
    units_of,
)
from src.application.topics import TOPICS
from src.domain import tuvi_rules as rules
from src.domain.chart import build_chart
from src.domain.knowledge.evidence import Library
from src.domain.knowledge.facts import BRANCHES, STEMS, Facts
from src.domain.knowledge.tone import CUT
from src.domain.knowledge.verify import Problem, verify
from src.domain.rule_samples import SAMPLES
from tests.unit.test_knowledge_evidence import SOURCE, charts, pack_units, star, unit

IDENT = "10000000-0000-4000-8000-000000000001"
LIBRARY = Library([SOURCE], pack_units())
KEY = "5" * 64
# An essay has a pack of its own: see test_essay.py.
ARTICLES = {name: text for name, text in PROMPTS.items() if name not in (ESSAY, TOPIC_ESSAY, REPLY)}
WRITER = ("gia-lap", "gia-lap", "cung-2", "soat-5")
# A changed prompt is another prompt. Give it a new name and pin that one as well.
PINNED = {
    "cung-2": "6afd81e7c73365f85d34d4145ce00538fc7ef2ad39fbfe068158cb13fb33bdd0",
    "chu-de-1": "a9dbef53697bd59bc2e823928ea3e917c76aec5b2caddf3c8789efc56529919d",
    "luan-1": "25b3aa9fcb1980ad5fe0522627e0fc134fd22e74898e1e32ad703a959df7103d",
    "chu-de-2": "7307f325df7874515ba69acdcbf7b19d02d4abf7db00324c7e7eac732365a85a",
    "hoi-3": "0042ce068a6593e2bb45a88e5334a9eb37ede3907a29ded54da3579346c828e8",
    "hoi-1": "0d1d1504a648415bee942b72a9e119845c520f1ff547c22ded774244157f75ec",
}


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
        given, evidence = pack["statements"], pack["evidence"]
        shown = [row for part in (evidence, *evidence["related"]) for row in part["statements"]]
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


def test_a_model_gets_quotations_only_and_nothing_else_about_the_person() -> None:
    looked = 0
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
            assert set(asked) - {"related"} == {"palace", "statements"} and asked["palace"] == name
            assert all(
                set(item) == {"id", "quote", "opposed", "general", "layer"}
                for item in asked["statements"]
            )
            assert all(
                set(part) == {"palace", "statements"}
                and all(set(item) == {"id", "quote"} for item in part["statements"])
                for part in asked.get("related", ())
            )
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
            # The facts stay here: a claim may not tell them, so a writer has no use for them.
            assert not [text for text in pack["facts"].values() if text in sent]
    assert looked > 20


def joined(**relation: Any) -> dict[str, Any]:
    basis = {"palace": "menh", "with": ["quan_loc", "than"], "page": 7, "quote": "Phải xem cả."}
    return SOURCE | {"relations": [basis | relation]}


def test_a_palace_is_weighed_with_those_the_book_names() -> None:
    facts, _ = two()
    work = facts.palace("quan_loc").majors or ["Vô chính diệu"]
    seat = star(next(iter(work))) if facts.palace("quan_loc").majors else {
        "is": "branch", "in": list(BRANCHES)
    }  # fmt: skip
    units = [
        unit("mot", star("Tử Vi")),
        unit("hai", star("Tử Vi")),
        unit("chung", seat, scope=["quan_loc"], quote="Làm việc bền."),
        unit("rieng", seat, scope=["quan_loc"], quote="Giỏi tính toán.", layer="rieng"),
        unit("ba", seat, scope=["quan_loc"], quote="Hay đổi chỗ."),
        unit("nang", seat, scope=["quan_loc"], quote="Rất xấu.", care=["cai_chet"]),
        unit("bac", seat, scope=["quan_loc"], quote="Thích đánh bạc."),
        unit("dien", seat, scope=["dien_trach"], quote="Nhà rộng."),
    ]
    chart = chart_of(facts)
    apart = compose(chart, "menh", "thu-1", Library([SOURCE], units))
    pack = compose(chart, "menh", "thu-1", Library([joined()], units))
    assert apart is not None and pack is not None
    assert apart["evidence"]["related"] == []
    (work_part,) = pack["evidence"]["related"]
    assert work_part["palace"] == {"id": "quan_loc", "name": "Quan Lộc"}
    # The sentence of the book that joins the two, for the reader to look up.
    assert work_part["basis"] == {"source": SOURCE["id"], "page": 7, "quote": "Phải xem cả."}
    # What sets the person apart goes first, and no palace takes over the article.
    assert [row["id"] for row in work_part["statements"]] == ["rieng", "chung"]
    given = {item["unit"]: item for item in pack["statements"]}
    assert [*given] == ["mot", "hai", "rieng", "chung"]
    assert [item["id"] for item in given.values()] == ["S1", "S2", "S3", "S4"]
    assert given["rieng"]["palace"] == "quan_loc" and given["mot"]["palace"] == "menh"
    assert set(given["rieng"]["facts"]) <= pack["facts"].keys()
    asked = json.loads(message(pack))
    assert [item["id"] for item in asked["statements"]] == ["S1", "S2"]
    assert asked["related"] == [
        {
            "palace": "Quan Lộc",
            "statements": [
                {"id": "S3", "quote": "Giỏi tính toán."},
                {"id": "S4", "quote": "Làm việc bền."},
            ],
        }
    ]
    assert units_of(pack) == {"mot", "hai", "rieng", "chung"}
    # They do not make up for a palace the book says too little about.
    alone = Library([joined()], [units[0], *units[2:]])
    assert compose(chart, "menh", "thu-1", alone) is None
    # Another palace of the same relation is not concerned.
    other = compose(chart, "menh", "thu-1", Library([joined(palace="tat_ach")], units))
    assert other is not None and other["evidence"]["related"] == []


def test_a_pair_printed_under_both_stars_is_one_statement() -> None:
    units = [
        unit("mot", star("Tử Vi"), quote="Phủ đồng cung: giàu có, bền vững."),
        unit("hai", star("Tử Vi"), quote="Tử đồng cung: giàu có, bền vững."),
        unit("ba", star("Tử Vi"), quote="Tử đồng cung: hay đi xa."),
        unit("bon", star("Tử Vi"), quote="Hay đi xa."),
    ]
    facts, library = two(*units)
    pack = compose(chart_of(facts), "menh", "thu-1", library)
    assert pack is not None
    assert [item["unit"] for item in pack["statements"]] == ["mot", "ba"]
    assert quotable(chart_of(facts), library)["menh"].statements == 2
    # The overview shows the book as it is.
    assert len(pack["evidence"]["statements"]) == 4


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


def test_nothing_of_the_palace_of_illness_is_handed_over() -> None:
    """Its chapter is about wounds and diseases. No article may speak of those, whoever asks."""
    places = [ident for ident, _ in rules.PALACES]
    seat = {"is": "branch", "in": list(BRANCHES)}
    units = [unit(f"cau-{at}", seat, scope=places, quote=f"Khéo tay {at}.") for at in range(3)]
    chart = chart_of(next(iter(charts(1, seed=3))))
    library = Library([joined(palace="menh", **{"with": ["tat_ach"]})], units)
    assert compose(chart, "tat_ach", "thu-1", library) is None
    assert quotable(chart, library)["tat_ach"] == Count()
    pack = compose(chart, "menh", "thu-1", library)
    assert pack is not None and pack["evidence"]["related"] == []


def test_a_statement_that_only_weighs_the_chart_is_shown_but_not_told() -> None:
    """Without its reason, which no article may tell, nothing is left of it but a hint at the birth."""
    facts, _ = two()
    units = [
        unit("mot", star("Tử Vi")),
        unit("hai", star("Tử Vi")),
        unit("tang", star("Tử Vi"), quote="Thuận lý, độ số gia tăng."),
        unit("giam", star("Tử Vi"), quote="Rất xấu, độ số cũng bị giảm một phần."),
        unit("cuc", {"is": "menh_cuc", "in": [facts.menh_cuc]}, quote="Cũng được tốt đẹp."),
        unit("giau", star("Tử Vi"), quote="Độ số gia tăng, được giàu có."),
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
            layers = [item["layer"] for item in pack["statements"] if item["palace"] == palace]
            assert counts[palace] == Count(len(layers), layers.count("rieng"))


def test_a_palace_with_nothing_about_this_person_says_so_beforehand() -> None:
    """Everybody with the same major star in the same place would read the same article."""
    facts, common = two(unit("mot", star("Tử Vi")), unit("hai", star("Tử Vi")))
    assert quotable(chart_of(facts), common)["menh"] == Count(2, 0)
    of_them = {"all": [star("Tử Vi"), {"is": "sex", "sex": facts.sex}]}
    closer = Library([SOURCE], [*common.units.values(), unit("ba", of_them)])
    assert quotable(chart_of(facts), closer)["menh"] == Count(3, 1)


def test_no_library_and_every_palace_counted() -> None:
    facts = charts(1)[0]
    counts = quotable(chart_of(facts), None)
    assert list(counts) == [*(ident for ident, _ in rules.PALACES), *TOPICS]
    assert set(counts.values()) == {Count()}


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
    mark = fingerprint(pack, WRITER, KEY)
    assert re.fullmatch("[a-f0-9]{64}", mark)
    again = compose(chart | {"chart_version_id": IDENT[:-1] + "2"}, "menh", "thu-2", second)
    assert again is not None and fingerprint(again, WRITER, KEY) == mark
    for at in range(len(WRITER)):
        other = [*WRITER[:at], "khac", *WRITER[at + 1 :]]
        assert fingerprint(pack, other, KEY) != mark
    # Births are few enough to try them all, so nobody may compute a mark without the key.
    assert fingerprint(pack, WRITER, "6" * 64) != mark
    # Other words, and the same words as another statement.
    for changed in (
        unit("hai", star("Tử Vi"), quote="Câu khác."),
        unit("ba", star("Tử Vi"), quote="Câu hai."),
    ):
        _, shelf = two(unit("mot", star("Tử Vi")), changed)
        found = compose(chart, "menh", "thu-1", shelf)
        assert found is not None and fingerprint(found, WRITER, KEY) != mark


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


@pytest.mark.parametrize("text", ARTICLES.values(), ids=ARTICLES)
def test_a_prompt_says_what_the_mark_of_a_cut_means(text: str) -> None:
    assert f'"{CUT}"' in text


@pytest.mark.parametrize("text", ARTICLES.values(), ids=ARTICLES)
def test_a_prompt_names_every_key_it_talks_about(text: str) -> None:
    for key in (
        "palace", "statements", "related", "quote", "opposed", "general", "layer", "draft",
        "problems", "claims", "title", "interpretation", "insight", "advice", "source_ids",
        "summary", "limitations", "next_question",
    ):  # fmt: skip
        assert key in text, key


def article(pack: dict[str, Any], *cited: list[str]) -> dict[str, Any]:
    by_id = {item["id"]: item for item in pack["statements"]}

    def rests(idents: list[str]) -> dict[str, Any]:
        facts = dict.fromkeys(fact for ident in idents for fact in by_id[ident]["facts"])
        return {"source_ids": idents, "fact_ids": [*facts]}

    return {
        "claims": [
            {
                "title": "Một ý",
                "interpretation": "Ý này có thể ngắn.",
                "insight": "Suy ra điều này.",
                "advice": "Thử xem.",
            }
            | rests(idents)
            for idents in cited
        ],
        "summary": {"text": "Tóm lại có thể thế."} | rests(["S1", "S2"]),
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
        assert [claim[part] for part in ("title", "insight", "advice")] == [
            "Một ý", "Suy ra điều này.", "Thử xem."
        ]  # fmt: skip
    assert shown["summary"]["text"] == "Tóm lại có thể thế."
    assert shown["summary"]["statements"] == units[:2] and shown["summary"]["facts"]
    assert shown["withdrawn"] == 0
    assert shown["limitations"] == ["Chỉ dựa vào một sách."]


def test_a_withdrawn_statement_takes_its_claims_with_it() -> None:
    def rows(evidence: Any) -> list[Any]:
        return [row for part in (evidence, *evidence["related"]) for row in part["statements"]]

    pack = next(item for item in packs() if len(item["statements"]) > 2)
    units = [item["unit"] for item in pack["statements"]]
    gone = {units[2]}
    shown = reader_article(pack, article(pack, ["S1"], ["S2", "S3"]), gone)
    assert [claim["statements"] for claim in shown["claims"]] == [units[:1]]
    assert shown["withdrawn"] == 1 and shown["summary"] is not None
    assert reader_article(pack, article(pack, ["S1"]), {units[1]})["summary"] is None
    evidence = evidence_view(pack, gone)
    assert units[2] not in {row["id"] for row in rows(evidence)}
    assert len(rows(evidence)) == len(rows(pack["evidence"])) - 1
    assert not any(units[2] in row["opposed"] for row in rows(evidence))
    # The stored pack is left alone.
    assert units[2] in {row["id"] for row in rows(pack["evidence"])}


def test_an_article_of_the_first_prompt_can_still_be_read() -> None:
    pack = next(item for item in packs() if len(item["statements"]) > 2)
    old = article(pack, ["S1"])
    del old["summary"], pack["evidence"]["related"]
    for part in ("title", "insight", "advice"):
        del old["claims"][0][part]
    shown = reader_article(pack, old, set())
    assert shown["summary"] is None
    assert shown["claims"][0]["interpretation"] == "Ý này có thể ngắn."
    assert shown["claims"][0]["insight"] == ""
    assert evidence_view(pack, set())["related"] == []


def test_a_withdrawn_statement_leaves_a_related_palace_as_well() -> None:
    row = {"id": "x", "opposed": []}
    part = {"palace": {"id": "than", "name": "Thân"}, "basis": {}, "statements": [row]}
    pack = {"evidence": {"statements": [], "related": [part]}}
    assert evidence_view(pack, set())["related"] == [part]
    assert evidence_view(pack, {"x"})["related"] == []


def test_the_checker_reads_a_pack_as_it_is() -> None:
    pack = next(packs())
    written = article(pack, [pack["statements"][0]["id"]])
    for item in (written["summary"], *written["claims"]):
        del item["fact_ids"]
    verdict = verify(json.dumps(written, ensure_ascii=False), pack)
    # The shape is right and the sources exist. Only the made-up words are too short.
    assert {problem.code for problem in verdict.problems} <= {"length", "impersonal"}
