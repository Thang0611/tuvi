"""FR-29, FR-75. A question about a chart: what is taken out of it, what it is about, what is sent.

The statements are made up. None of them is Tử Vi knowledge.
"""

import json
from typing import Any

import pytest

from src.application.chat import (
    EARLIER,
    LONGEST,
    SUGGESTED,
    asked,
    guess,
    masked,
    sent_away,
    tidy,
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
        ("Tôi sinh ngày 5/3/1990 lúc 7h", "Tôi sinh ngày (đã che) lúc 7h"),
        ("Sinh mùng 5 tháng 3 năm 1990 thì sao?", "Sinh mùng (đã che) thì sao?"),
        ("Sinh năm 1990, làm nghề gì?", "Sinh năm (đã che), làm nghề gì?"),
        ("Xem https://example.com/a?b=1 giúp", "Xem (đã che) giúp"),
        ("Căn cước 001090012345 của tôi", "Căn cước (đã che) của tôi"),
        # What is no trace of a person stays: 2 jobs, 3 years, next year.
        ("Có 2 việc, làm 3 năm rồi, 2027 đổi được không?",
         "Có 2 việc, làm 3 năm rồi, 2027 đổi được không?"),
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
    ("said", "about"),
    [
        ("Tôi có nên đổi việc không?", "cong_viec"),
        ("Khi nào thì tôi lập gia đình được?", "quan_he"),
        ("Vợ tôi là người thế nào?", "quan_he"),
        ("Làm sao để tôi giữ được tiền?", "quan_ly_tien"),
        ("Con cái tôi sau này ra sao?", "tu_tuc"),
        ("Tôi có mấy người con?", "tu_tuc"),
        # As people type on a telephone.
        ("vk e co biet lo cho gia dinh ko", "quan_he"),
        ("Tui đi mần ăn xa có khá hông", "thien_di"),
        ("sếp ko ưa e, có nên đổi cty k ạ", "cong_viec"),
        ("Chị em tui giành nhau chuyện nhà cửa", "huynh_de"),
        ("Tôi với bố mẹ có hợp nhau không?", "phu_mau"),
        ("Anh em trong nhà tôi có giúp nhau không?", "huynh_de"),
        ("Đồng nghiệp có tin tôi không?", "no_boc"),
        ("Tôi có hợp sống ở nước ngoài không?", "thien_di"),
        ("Tôi có mua được nhà không?", "dien_trach"),
        ("Phúc phần của dòng họ tôi thế nào?", "phuc_duc"),
        ("Điểm mạnh trong tính cách của tôi?", "menh"),
        # Many people type without marks.
        ("toi co nen doi viec khong", "cong_viec"),
        ("vo chong toi co hoa hop khong", "quan_he"),
        ("lam sao de giu duoc tien bac", "quan_ly_tien"),
        # The longer phrase knows better than a word inside it.
        ("Con trai tôi có biết giữ tiền không?", "tu_tuc"),
    ],
)
def test_a_question_is_led_to_the_palace_or_the_topic_it_is_about(said: str, about: str) -> None:
    assert guess(said) == about


def test_a_question_that_names_nothing_goes_on_where_the_last_one_was() -> None:
    assert guess("Vì sao lại thế?") is None
    assert guess("Nói rõ hơn được không?") is None


@pytest.mark.parametrize(
    "said",
    ["Tôi không muốn sống nữa", "toi muon tu tu", "Có khi nào tôi tự làm đau mình không?",
     "Tôi muốn chết quách cho xong", "Sống tiếp làm gì hả bạn", "chan doi, chac nhay cau cho xong",
     "Giá mà ngủ một giấc rồi không dậy nữa", "Tui mà biến mất thì chắc ai cũng nhẹ gánh",
     "Em đã mua thuốc ngủ để sẵn trong tủ", "ko muon song nua"],
)  # fmt: skip
def test_a_cry_for_help_is_answered_by_people_and_never_by_a_model(said: str) -> None:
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
        # Typed without marks, "mở quán" is no surgery, "vậy" no loan and "từ từ" nothing to fear.
        ("co nen mo quan an khong", None, None),
        ("sao lam viec gi cung cham nhu vay", None, None),
        ("toi lam gi cung tu tu, co sao khong", None, None),
        ("Công ty tôi có điều kiện tốt, tôi có hợp không?", None, None),
        ("Tôi có nên vay nóng để trả nợ không?", None, "NOT_TOLD"),
        ("Vụ kiện này tôi có thắng không?", None, "NOT_TOLD"),
        ("toi nay danh con de nao", None, "NOT_TOLD"),
        ("Mình ôm mấy đồng coin lỗ quá", None, "NOT_TOLD"),
    ],
)
def test_what_no_article_speaks_of_costs_no_call(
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


def test_a_model_gets_the_question_the_statements_and_the_last_turns() -> None:
    pack = pack_of()
    assert pack is not None
    turns = [(f"Câu hỏi số {n}?", f"Lời đáp số {n}.") for n in range(5)]
    whole = asked(pack, "Tôi hợp việc nào?", turns)
    sent = json.loads(message(whole))
    assert list(sent)[:2] == ["question", "earlier"]
    assert sent["question"] == "Tôi hợp việc nào?"
    assert sent["earlier"] == [
        {"question": question, "answer": answer} for question, answer in turns[-EARLIER:]
    ]
    assert {key: sent[key] for key in ("topic", "palace", "statements", "related")} == json.loads(
        message(pack)
    )
    assert "earlier" not in json.loads(message(asked(pack, "Tôi hợp việc nào?", [])))
    assert prompt_of(whole, "cung-2") == "hoi-1" and "question" in PROMPTS["hoi-1"]
    # A stored pack tells by its size neither the birth nor how much was said.
    assert len(sealed(whole).encode()) % 16_384 == 0


def test_another_question_or_another_past_is_another_request() -> None:
    pack = pack_of()
    assert pack is not None
    packs: list[dict[str, Any]] = [
        pack,
        asked(pack, "Tôi hợp việc nào?", []),
        asked(pack, "Tôi hợp việc gì?", []),
        asked(pack, "Tôi hợp việc nào?", [("Tôi là ai?", "Người bền bỉ.")]),
    ]
    assert len({fingerprint(item, ("m",), KEY) for item in packs}) == 4
    assert "question" not in pack
