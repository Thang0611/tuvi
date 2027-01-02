"""FR-28. A subject drawn from several palaces: which statements it gets and what a model is told.

The statements are made up. None of them is Tử Vi knowledge.
"""

import json
from typing import Any

import pytest

from src.application.reading import (
    ANSWERABLE,
    PLACES,
    PROMPTS,
    Count,
    compose,
    evidence_view,
    fingerprint,
    message,
    prompt_of,
    quotable,
    subject,
    units_of,
)
from src.application.topics import TOPICS
from src.domain.knowledge.evidence import Library
from src.domain.knowledge.facts import BRANCHES
from src.domain.knowledge.verify import verify
from tests.unit.test_knowledge_evidence import SOURCE, charts, unit
from tests.unit.test_reading import KEY, chart_of, joined

ANY = {"is": "branch", "in": list(BRANCHES)}
FACTS = next(iter(charts(1, seed=4)))
CHART = chart_of(FACTS)


def line(ident: str, palace: str, quote: str, **more: Any) -> dict[str, Any]:
    # A second place in the chapter keeps the made-up statements apart.
    return unit(ident, ANY, scope=[palace], quote=quote, **more)


UNITS = [
    line("viec-1", "quan_loc", "Làm việc bền."),
    line("viec-2", "quan_loc", "Hay đổi chỗ.", layer="rieng"),
    line("menh-nghe", "menh", "Hợp nghề thủ công."),
    line("menh-tinh", "menh", "Tính nóng nảy."),
    line("menh-cong", "menh", "Sớm có công danh.", layer="rieng"),
    line("menh-nang", "menh", "Công danh tan vỡ, chết sớm.", care=["cai_chet"]),
    line("tien", "tai_bach", "Buôn bán có lời."),
    line("nha", "dien_trach", "Buôn bán nhà đất."),
]
ALONE = {key: value for key, value in SOURCE.items() if key != "relations"}
WORK = joined(palace="quan_loc", **{"with": ["menh", "tai_bach"]})


def pack_of(topic: str = "cong_viec", source: dict[str, Any] = WORK) -> dict[str, Any] | None:
    return compose(CHART, topic, "thu-1", Library([source], UNITS))


def test_a_topic_takes_its_palace_and_what_the_others_say_about_the_subject() -> None:
    pack = pack_of()
    assert pack is not None
    assert pack["palace"] == {"id": "quan_loc", "name": "Quan Lộc"}
    assert pack["topic"] == {"id": "cong_viec", "name": "Công việc"}
    assert subject(pack) == pack["topic"]
    given = [item["unit"] for item in pack["statements"]]
    # Of Mệnh only what speaks of work, what sets the person apart first. Nothing of a palace the
    # book does not name here, and nothing heavy.
    assert given == ["viec-1", "viec-2", "menh-cong", "menh-nghe", "tien"]
    assert [part["palace"]["id"] for part in pack["evidence"]["related"]] == ["menh", "tai_bach"]
    assert units_of(pack) == {*given}
    assert evidence_view(pack, ())["related"][0]["basis"]["page"] == 7


def test_the_article_on_the_palace_itself_is_another_one() -> None:
    whole, palace = pack_of(), pack_of("quan_loc")
    assert whole is not None and palace is not None
    assert "topic" not in palace and subject(palace) == palace["palace"]
    marks = {fingerprint(pack, ("m", prompt_of(pack, "cung-2"), "r"), KEY)
             for pack in (whole, palace)}  # fmt: skip
    assert len(marks) == 2
    assert prompt_of(palace, "cung-2") == "cung-2"
    assert prompt_of(whole, "cung-2").startswith("chu-de-") and prompt_of(whole, "") in PROMPTS


def test_a_topic_needs_a_book_that_joins_the_palaces() -> None:
    assert pack_of(source=ALONE) is None
    assert pack_of("quan_he") is None
    # The palace alone can still be told.
    assert pack_of("quan_loc", ALONE) is not None


def test_an_answer_may_rest_on_one_statement_and_an_article_may_not() -> None:
    library = Library([WORK], UNITS)
    assert compose(CHART, "dien_trach", "thu-1", library) is None
    pack = compose(CHART, "dien_trach", "thu-1", library, least=ANSWERABLE)
    assert pack is not None and [item["unit"] for item in pack["statements"]] == ["nha"]
    assert compose(CHART, "huynh_de", "thu-1", library, least=ANSWERABLE) is None
    # A topic still needs a book that joins the palaces, however little is asked for.
    alone = Library([ALONE], UNITS)
    assert compose(CHART, "cong_viec", "thu-1", alone, least=ANSWERABLE) is None


def test_a_model_is_told_the_subject_and_which_palace_a_statement_is_from() -> None:
    pack = pack_of()
    assert pack is not None
    asked = json.loads(message(pack))
    assert set(asked) == {"topic", "palace", "statements", "related"}
    assert asked["topic"] == "Công việc" and asked["palace"] == "Quan Lộc"
    assert [part["palace"] for part in asked["related"]] == ["Mệnh", "Tài Bạch"]
    # What a statement of another palace is worth, told as for the palace itself.
    assert set(asked["related"][0]["statements"][0]) == {"id", "quote", "layer"}


def test_the_count_of_a_topic_is_what_its_pack_would_hold() -> None:
    for source in (WORK, ALONE):
        counts = quotable(CHART, Library([source], UNITS))
        assert counts.keys() == {*PLACES, *TOPICS}
        for topic in TOPICS:
            pack = pack_of(topic, source)
            layers = [item["layer"] for item in pack["statements"]] if pack else []
            assert counts[topic] == Count(len(layers), layers.count("rieng"))
    assert not any(any(count) for count in quotable(CHART, None).values())


def test_a_checked_article_must_use_what_is_the_persons_own() -> None:
    pack = pack_of()
    assert pack is not None
    claim = {
        "title": "Làm lâu với một việc",
        "interpretation": "Bạn thường ở lại lâu với một việc và làm tới nơi tới chốn, sách cho là vậy.",
        "insight": "Người ở lại lâu dễ được giao việc khó hơn, vì ai cũng quen với cách bạn làm.",
        "advice": "Ghi lại việc bạn đã làm tới nơi.",
        "source_ids": ["S1"],
    }
    article = {
        "claims": [claim],
        "summary": {
            "text": "Bạn thường bền với việc mình chọn và hợp với việc làm bằng đôi tay hơn.",
            "source_ids": ["S1", "S4"],
        },
        "limitations": [],
        "next_question": "Việc nào bạn đã làm lâu nhất?",
    }
    found = verify(json.dumps(article), pack)
    assert {problem.code for problem in found.problems} == {"impersonal"}


@pytest.mark.parametrize(
    ("topic", "quote", "speaks"),
    [
        ("cong_viec", "Quyền đồng cung: hay ốm.", False),
        ("cong_viec", "Hao: có uy quyền, nhiều người nể.", True),
        ("cong_viec", "Điều quan trọng là giữ lời.", False),
        ("quan_ly_tien", "Song Hao: tính nóng.", False),
        ("quan_ly_tien", "Tham: giàu có nhưng về già.", True),
        ("quan_ly_tien", "Kiếm tiền dễ dàng.", True),
        ("quan_he", "Hồng: vợ chồng hòa hợp.", True),
        ("quan_he", "Tính tình thất thường.", False),
    ],
)
def test_the_name_of_a_star_is_no_word_about_the_subject(
    topic: str, quote: str, speaks: bool
) -> None:
    assert TOPICS[topic].speaks(quote) is speaks
