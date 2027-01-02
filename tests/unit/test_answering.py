"""FR-29. An answer written from the points of the chart: what is sent, what passes, what is read."""

import json
from functools import cache
from typing import Any

import pytest

from src.adapters.writers import MODELS, Call
from src.application import answering
from src.application.chat import SUGGESTED, asked, gist, unsorted
from src.application.essay import compose_essay
from src.application.reading import PROMPTS, message, prompt_of, reader_article, sealed
from src.application.rereading import faults, questions, reader_of, without
from src.domain.knowledge.verify import CODES, OUTSIDE, Verdict, form, verify
from tests.unit.test_essay import ESSAY, SAMPLE, answers

ASKED = "Tôi hợp làm một mình hay làm cùng người khác?"
EARLIER = [{"question": "Tôi mạnh ở đâu?", "answer": "Bạn bền.", "about": "menh"}]


@cache
def pack_of(about: str = "cong_viec", sample: int = 0) -> dict[str, Any]:
    pack = compose_essay(SAMPLE[sample], about, None)
    assert pack
    return asked(pack, ASKED, EARLIER)


def written(pack: dict[str, Any]) -> dict[str, Any]:
    call = Call(PROMPTS[answering.REPLY], message(pack), 4000, 30, form(pack))
    value: dict[str, Any] = json.loads(MODELS["gia-lap"].make().write(call).text)
    return value


def judged(pack: dict[str, Any], **changes: Any) -> Verdict:
    return verify(json.dumps(written(pack) | changes, ensure_ascii=False), pack)


@pytest.mark.parametrize("about", SUGGESTED)
def test_every_subject_is_answered_from_the_chart(about: str) -> None:
    for sample in range(0, 40, 8):
        pack = pack_of(about, sample)
        verdict = judged(pack)
        assert verdict.article, verdict.problems
        assert len(verdict.article["sections"]) <= 2
        shown = reader_article(pack, verdict.article, ())
        ESSAY.validate(shown)
        assert all(part["facts"] for part in shown["sections"])


def test_the_writer_hears_the_question_and_not_what_the_palace_asks() -> None:
    pack = pack_of()
    sent = json.loads(message(pack))
    assert [*sent][:2] == ["asks", "earlier"]
    assert sent["asks"] == ASKED and "question" not in sent
    assert sent["earlier"] == [{"question": "Tôi mạnh ở đâu?", "answer": "Bạn bền."}]
    assert sent["points"] and sent["facts"] and sent["topic"] == "Công việc"
    assert "earlier" not in json.loads(message(pack | {"question": {"text": "x", "earlier": []}}))
    for key in (*sent, "draft", "problems", "summary", "sections", "point_ids", "follow_ups"):
        assert key in PROMPTS[answering.REPLY], key
    for word in OUTSIDE:
        assert f'- "{word}":' in PROMPTS[answering.REPLY]
    assert prompt_of(pack, "luan-1") == answering.REPLY


def test_the_writer_is_told_to_weigh_both_sides_and_to_start_from_the_person() -> None:
    """The first two real answers left out what spoke against the plan, and who was asking."""
    prompt = PROMPTS[answering.REPLY]
    for rule in ("nét đỡ và nét cản", "cung Mệnh", "2 hoặc 3 phần", "chọn hai đến bốn ý"):
        assert rule in prompt, rule
    assert "lấy một đến ba ý" not in prompt


def test_readers_see_one_kind_of_quotation_marks() -> None:
    pack = pack_of()
    article = judged(pack).article
    assert article
    part = article["sections"][0]
    said = part | {"paragraphs": ["Họ nói: «Để tôi xem.» Rồi « thôi »."]}
    shown = reader_article(pack, article | {"summary": "Câu «tạm được».", "sections": [said]}, ())
    assert shown["summary"] == "Câu “tạm được”."
    assert shown["sections"][0]["paragraphs"] == ["Họ nói: “Để tôi xem.” Rồi “thôi”."]


def test_an_answer_may_leave_out_a_main_point_and_an_essay_may_not() -> None:
    pack = pack_of()
    one = written(pack)["sections"][:1]
    assert judged(pack, sections=one).article
    assert judged(pack, sections=[]).article is None
    plain = {key: value for key, value in pack.items() if key != "question"}
    found = verify(json.dumps({**written(pack), "sections": one * 2} | {"outside": "khong"}), plain)
    # An essay has no such key.
    assert [item.code for item in found.problems] == ["shape"]


@pytest.mark.parametrize("word", [word for word, reason in OUTSIDE.items() if reason])
def test_a_question_that_is_not_answered_says_why_and_nothing_else(word: str) -> None:
    verdict = verify(json.dumps({"outside": word}), pack_of())
    assert (verdict.article, verdict.outside) == (None, OUTSIDE[word])


@pytest.mark.parametrize("word", [None, "khac", ["khong"]])
def test_an_answer_has_to_say_whether_it_is_one(word: Any) -> None:
    assert [item.code for item in judged(pack_of(), outside=word).problems] == ["shape"]


def test_the_second_reader_knows_what_was_asked() -> None:
    pack = pack_of()
    article = judged(pack).article
    assert article
    sent, reader = json.loads(questions(article, pack)), reader_of(pack)
    assert sent["told"] == ["Tôi mạnh ở đâu?", ASKED]
    assert reader.name == answering.REPLY_READER
    for kind, code in reader.faults.items():
        assert code is None or (code in CODES and f'- "{kind}"' in reader.prompt)
    count = len(article["sections"])
    draft = json.dumps(written(pack), ensure_ascii=False)
    aside = faults(answers(count, (0, "lac")), count, (), reader.faults)
    # An answer beside the question is no answer, whatever its parts are worth.
    assert aside and without(draft, pack, aside, 1, headless=True) is None
    part = faults(answers(count, (count, "sai")), count, (), reader.faults)
    left = part and without(draft, pack, part, 1, headless=True)
    assert left and len(left["sections"]) == count - 1


def test_what_an_answer_came_to_is_told_in_a_few_words() -> None:
    pack = pack_of()
    article = judged(pack).article
    assert article
    shown = reader_article(pack, article, ())
    told = gist({"article": shown, "reason": None})
    assert told.startswith(shown["summary"]) and shown["sections"][0]["title"] in told


def test_all_the_packs_take_the_same_room_whoever_asks() -> None:
    sizes = set()
    for chart in SAMPLE[:6]:
        packs = {about: compose_essay(chart, about, None) for about in SUGGESTED}
        whole = unsorted({about: pack for about, pack in packs.items() if pack}, ASKED, EARLIER)
        assert prompt_of(whole, "luan-1") == answering.REPLY
        # Who sorts a question still gets nothing of the chart.
        assert set(json.loads(message(whole))) == {"question", "earlier"}
        sizes.add(len(sealed(whole).encode()))
    assert sizes == {262_144}
