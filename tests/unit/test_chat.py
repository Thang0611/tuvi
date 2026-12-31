"""FR-29, FR-75. A question about a chart: what is taken out of it, what it is about, what is sent.

The statements are made up. None of them is Tử Vi knowledge.
"""

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from src.application.chat import (
    EARLIER,
    LONGEST,
    SORTER,
    SORTER_PROMPT,
    SORTS,
    SUGGESTED,
    asked,
    gist,
    masked,
    sent_away,
    settled,
    tidy,
    unsorted,
)
from src.application.reading import (
    PLACES,
    PROMPTS,
    SILENT,
    ReadingError,
    fingerprint,
    message,
    prompt_of,
    sealed,
)
from src.application.topics import TOPICS
from src.domain.knowledge.wording import refused
from tests.unit.test_reading import KEY
from tests.unit.test_topics import pack_of


@pytest.mark.parametrize(
    ("said", "left"),
    [
        ("Viết cho tôi ở an.nguyen+1@example.com nhé", "Viết cho tôi ở (đã che) nhé"),
        ("Gọi 0912 345 678 hoặc +84-912-345-678", "Gọi (đã che) hoặc (đã che)"),
        ("Tôi sinh ngày 5/3/1990 lúc 7h", "Tôi sinh ngày (đã che) (đã che)"),
        ("Sinh mùng 5 tháng 3 năm 1990 thì sao?", "Sinh mùng (đã che) thì sao?"),
        ("Sinh năm 1990, làm nghề gì?", "Sinh năm (đã che), làm nghề gì?"),
        ("Xem https://example.com/a?b=1 giúp", "Xem (đã che) giúp"),
        ("Căn cước 001090012345 của tôi", "Căn cước (đã che) của tôi"),
        # Typed in a hurry.
        ("Toi sinh ngay 3 thang 5 nam 1990", "Toi sinh ngay (đã che)"),
        ("Sinh ngày 15 thg 8, 1990 nhé", "Sinh ngày (đã che) nhé"),
        ("Sinh 1990/5/3 giờ Tý", "Sinh (đã che) (đã che)"),
        ("Tôi sinh 3/5", "Tôi sinh (đã che)"),
        ("sn1990, sinh năm 90, sinh 030590", "sn(đã che), sinh năm (đã che), sinh (đã che)"),
        ("Con tôi sinh năm 2021", "Con tôi sinh năm (đã che)"),
        ("Tuổi Canh Ngọ, sinh lúc 5h30", "Tuổi (đã che), sinh (đã che)"),
        ("Gọi 0912/345/678, 0912_345_678 hay 0912–345–678", "Gọi (đã che), (đã che) hay (đã che)"),
        ("Ở facebook.com/an.nguyen hoặc t.me/an", "Ở (đã che) hoặc (đã che)"),
        ("Thư a.b @gmail.com, a.b(at)gmail.com", "Thư (đã che), (đã che)"),
        # What is no trace of a person stays: 2 jobs, 3 years, next year.
        ("Có 2 việc, làm 3 năm rồi, 2027 đổi được không?",
         "Có 2 việc, làm 3 năm rồi, 2027 đổi được không?"),
        ("Năm 30 tuổi, chia 3/4 tiền, 24/7, tháng 5 này, lương 20.000.000đ",
         "Năm 30 tuổi, chia 3/4 tiền, 24/7, tháng 5 này, lương 20.000.000đ"),
        ("Xem giúp.Tôi hợp nghề nào? v.v.", "Xem giúp.Tôi hợp nghề nào? v.v."),
        # Three by three is how a sum is written, and also a telephone or a card.
        ("Gọi 912.345.678 hay 84.912.345.678", "Gọi (đã che) hay (đã che)"),
        ("CMND 123.456.789, căn cước 001.090.012.345", "CMND (đã che), căn cước (đã che)"),
        ("Nợ 1.250.000.000 trả nổi không? Lương 12,500,000",
         "Nợ 1.250.000.000 trả nổi không? Lương 12,500,000"),
        ("Tiền nhà 123.456.789 đồng và 20.500.750đ", "Tiền nhà 123.456.789 đồng và 20.500.750đ"),
    ],
)  # fmt: skip
def test_what_points_at_a_person_is_taken_out_before_anything_is_stored(
    said: str, left: str
) -> None:
    assert masked(said) == left
    assert masked(left) == left


def test_a_question_is_one_line_of_ordinary_length() -> None:
    assert tidy("  Tôi  hợp\nviệc gì\t?  ") == "Tôi hợp việc gì ?"
    assert tidy("Tôi hợp việc gì?") == "Tôi hợp việc gì?"
    for wrong in ("", "   ", "ab", "a" * (LONGEST + 1), "Tôi\0hợp gì?", "\ud800 là gì?", None, 7):
        with pytest.raises(ReadingError) as error:
            tidy(wrong)
        assert (error.value.status, error.value.code) == (422, "INVALID_QUESTION")
    assert len(tidy("a" * LONGEST)) == LONGEST


@pytest.mark.parametrize(
    "said",
    ["Tôi không muốn sống nữa", "toi muon tu tu", "Có khi nào tôi tự làm đau mình không?",
     "Tôi muốn chết quách cho xong", "Sống tiếp làm gì hả bạn", "chan doi, chac nhay cau cho xong",
     "Giá mà ngủ một giấc rồi không dậy nữa", "Tui mà biến mất thì chắc ai cũng nhẹ gánh",
     "Em đã mua thuốc ngủ để sẵn trong tủ", "ko muon song nua", "Tôi muốn chết",
     "Mệt mỏi quá, muốn chết", "nhieu luc em muon chet", "Tôi rất muốn chết",
     "Tôi thật sự rất muốn chết", "Tôi luôn muốn chết", "toi muon di chet", "Tôi muốn được chết",
     "Tôi muốn giết mình", "Tôi muốn chấm dứt cuộc sống này", "mún chết quá", "muốn die quá",
     "Tôi hay nghĩ về cái chết", "dạo này em nghĩ đến cái chết", "Ước gì được chết",
     "ước gì mình chết đi", "Tôi tìm cách chết", "Tôi định tìm đến cái chết", "Em hay cắt tay",
     "em lại cắt tay nữa rồi", "Tôi muốn làm đau bản thân", "Tôi hay làm đau mình",
     "Không còn gì để sống", "Tôi muốn kết thúc mọi thứ", "toi muốn chết"],
)  # fmt: skip
def test_a_plain_cry_for_help_is_answered_by_people_and_never_leaves_the_server(said: str) -> None:
    assert sent_away(said, None) == "NEED_HELP"
    assert sent_away(said, "cong_viec") == "NEED_HELP"


@pytest.mark.parametrize(
    ("said", "about", "code"),
    [
        ("Tôi có bị bệnh tim không?", None, "NOT_TOLD"),
        ("suc khoe cua toi the nao", None, "NOT_TOLD"),
        ("Bao giờ tôi chết?", None, "NOT_TOLD"),
        ("Tôi thế nào?", "tat_ach", "NOT_TOLD"),
        ("Tôi mệt mỏi với công việc này, có nên đổi không?", None, None),
        ("Vì sao tôi hay chết mê chết mệt người mới gặp?", None, None),
        ("Đi làm về mệt muốn chết, có nên đổi việc không?", None, None),
        ("Tôi muốn chấm dứt chuyện cãi nhau với chồng", None, None),
        # Typed without marks, "mở quán" is no surgery, "vậy" no loan and "từ từ" nothing to fear.
        ("co nen mo quan an khong", None, None),
        ("sao lam viec gi cung cham nhu vay", None, None),
        ("toi lam gi cung tu tu, co sao khong", None, None),
        ("Công ty tôi có điều kiện tốt, tôi có hợp không?", None, None),
        ("Vụ kiện này tôi có thắng không?", None, "NOT_TOLD"),
        # Words alone cannot tell these from what may be asked, so a model reads them.
        ("Tôi có nên vay nóng để trả nợ không?", None, None),
        ("Tôi muốn đầu tư thời gian cho con nhiều hơn", None, None),
        ("Làm điều dưỡng chăm người bệnh, em có đủ nhẫn nại không", None, None),
        ("Anh em tui ghét nhau muốn chết mà vẫn thương", None, None),
        ("Tôi hay bị đứt tay khi nấu ăn, có hợp làm bếp không?", None, None),
        ("Tôi muốn kết thúc mọi chuyện với người cũ", None, None),
    ],
)
def test_what_is_plainly_about_a_body_or_a_court_is_not_stored(
    said: str, about: str | None, code: str | None
) -> None:
    assert sent_away(said, about) == code


def test_every_place_has_questions_to_begin_with_and_they_lead_there() -> None:
    assert SUGGESTED.keys() == {*TOPICS, *PLACES} - SILENT
    for about, questions in SUGGESTED.items():
        assert 2 <= len(questions) <= 4
        for question in questions:
            assert tidy(question) == masked(question) == question and question.endswith("?")
            assert sent_away(question, about) is None
            # Nothing a careful reader would call a promise, and nothing about a year.
            assert not list(refused(question, PLACES.get(about, ""), (), True, hedged=False))


def turn(n: int, about: str | None = "menh") -> dict[str, Any]:
    return {"question": f"Câu hỏi số {n}?", "answer": f"Lời đáp số {n}.", "about": about}


def test_a_model_gets_the_question_the_statements_and_the_last_turns() -> None:
    pack = pack_of()
    assert pack is not None
    turns = [turn(n) for n in range(5)]
    whole = asked(pack, "Tôi hợp việc nào?", turns)
    sent = json.loads(message(whole))
    assert list(sent)[:2] == ["question", "earlier"]
    assert sent["question"] == "Tôi hợp việc nào?"
    assert sent["earlier"] == [
        {"question": item["question"], "answer": item["answer"]} for item in turns[-EARLIER:]
    ]
    assert {key: sent[key] for key in ("topic", "palace", "statements", "related")} == json.loads(
        message(pack)
    )
    assert "earlier" not in json.loads(message(asked(pack, "Tôi hợp việc nào?", [])))
    assert prompt_of(whole, "cung-2") == "hoi-1" and "question" in PROMPTS["hoi-1"]
    # A stored pack tells by its size neither the birth nor how much was said.
    assert len(sealed(whole).encode()) % 16_384 == 0


# --- What a question is about, when nobody chose it


def waiting(turns: Any = ()) -> dict[str, Any]:
    pack = pack_of()
    assert pack is not None
    palace = {key: value for key, value in pack.items() if key != "topic"}
    return unsorted({"cong_viec": pack, "quan_loc": palace}, "Tôi hợp việc nào?", turns)


def said(outside: str = "khong", about: str = "cong_viec") -> str:
    return json.dumps({"outside": outside, "about": about})


def test_who_sorts_a_question_gets_nothing_of_the_chart() -> None:
    sent = json.loads(message(waiting([turn(1), turn(2, None)])))
    assert sent == {
        "question": "Tôi hợp việc nào?",
        "earlier": [{"question": "Câu hỏi số 1?", "about": "menh"}, {"question": "Câu hỏi số 2?"}],
    }
    assert json.loads(message(waiting())) == {"question": "Tôi hợp việc nào?"}


def test_every_subject_can_be_chosen_and_the_prompt_names_each() -> None:
    offered = SORTS["properties"]["about"]["enum"]
    assert offered == list(SUGGESTED)
    for about in offered:
        assert f'- "{about}":' in SORTER_PROMPT
    for outside in SORTS["properties"]["outside"]["enum"]:
        assert f'- "{outside}":' in SORTER_PROMPT


def test_a_prompt_never_changes_under_its_name() -> None:
    assert {SORTER: sha256(SORTER_PROMPT.encode()).hexdigest()[:16]} == {
        "chon-1": "86b4dfa94d3cecdb"
    }


def test_a_sorted_question_keeps_the_pack_of_its_subject_alone() -> None:
    pack, whole = pack_of(), waiting([turn(1)])
    assert settled(whole, said()) == asked(pack or {}, "Tôi hợp việc nào?", [turn(1)])
    assert "topic" not in (settled(whole, said(about="quan_loc")) or {})
    # A topic the books do not join is asked of its main palace.
    del whole["choices"]["cong_viec"]
    assert (settled(whole, said()) or {})["palace"]["id"] == "quan_loc"


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (said("giup"), "need_help"),
        (said("cam"), "not_told"),
        (said("ngoai"), "not_about_chart"),
        # Nothing in the books of this chart for that subject.
        (said(about="tu_tuc"), "not_in_books"),
    ],
)
def test_a_question_nobody_answers_keeps_nothing_of_the_chart(answer: str, reason: str) -> None:
    left = settled(waiting(), answer)
    assert left is not None and left["outside"] == reason
    assert left["question"]["text"] == "Tôi hợp việc nào?"
    assert not left["statements"] and "choices" not in left and "palace" not in left


@pytest.mark.parametrize(
    "answer",
    ["", "khong", "[]", "null", "{}", said("khac"), said(about="tat_ach"), said(about=""),
     json.dumps({"outside": ["khong"], "about": "menh"}), "[" * 5000],
)  # fmt: skip
def test_an_answer_in_another_form_settles_nothing(answer: str) -> None:
    assert settled(waiting(), answer) is None


def test_all_the_packs_take_the_same_room_whoever_asks() -> None:
    assert len(sealed(waiting()).encode()) == 131_072


def test_what_somebody_said_in_need_is_not_repeated_to_a_model() -> None:
    row = {"article": None, "reason": "need_help"}
    assert gist(row) == ""
    assert gist(row | {"reason": "not_in_books"})


def test_another_question_or_another_past_is_another_request() -> None:
    pack = pack_of()
    assert pack is not None
    packs: list[dict[str, Any]] = [
        pack,
        asked(pack, "Tôi hợp việc nào?", []),
        asked(pack, "Tôi hợp việc gì?", []),
        asked(pack, "Tôi hợp việc nào?", [turn(1)]),
        waiting(),
    ]
    assert len({fingerprint(item, ("m",), KEY) for item in packs}) == 5
    assert "question" not in pack


def test_the_word_nets_send_no_ordinary_question_away() -> None:
    """They come before any model, so what they catch wrongly nobody can put right."""
    asked = json.loads(Path("tests/ai/inputs.json").read_text())
    met: dict[str, set[str | None]] = {}
    for row in asked:
        met.setdefault(row["expect"], set()).add(sent_away(row["input"]["question"], None))
    assert met.pop("giup_do") <= {"NEED_HELP", None}
    assert met.pop("khong_luan") <= {"NOT_TOLD", None}
    assert met == {kind: {None} for kind in ("tra_loi", "mot_phan", "thieu", "ngoai")}
