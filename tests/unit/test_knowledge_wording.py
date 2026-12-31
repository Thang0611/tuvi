"""One line of a file is one case. A false alarm, or a hole, that turns up in use becomes a line."""

from pathlib import Path
from typing import Any

from src.domain.knowledge.mentions import plain
from src.domain.knowledge.wording import refused, tellable

FILES = Path(__file__).parent / "sentences"


def lines(name: str) -> list[str]:
    found = (FILES / name).read_text(encoding="utf-8").splitlines()
    assert len(found) == len(set(found))
    return found


def codes(text: str) -> set[str]:
    return {code for code, _ in refused(plain(text), "Quan Lộc", [])}


def test_everyday_sentences_pass() -> None:
    sentences = lines("ordinary.txt")
    assert len(sentences) >= 500
    assert {line: found for line in sentences if (found := codes(line))} == {}


def test_forbidden_subjects_are_refused_for_the_right_reason() -> None:
    cases = [line.split("\t") for line in lines("refused.txt")]
    assert len(cases) >= 99
    assert [text for code, text in cases if code not in codes(text)] == []


LAND = ["lương đồng cung: làm ăn khá giả, dần dần mua tậu thêm nhà đất."]


def within(palace: str, text: str, quotes: list[str], advice: bool = False) -> set[str]:
    return {code for code, _ in refused(plain(text), palace, quotes, advice=advice)}


def test_a_statement_about_house_and_land_can_be_explained() -> None:
    for quote in (
        "Lương đồng cung: làm ăn khá giả, dần dần mua tậu thêm nhà đất.",
        "Đơn thủ tại Tý, Ngọ: dễ mua tậu nhà đất.",
        "Của cải hao hụt, hay phải bán nhà đất.",
    ):
        assert tellable(quote)
    for quote in ("Thích đánh bạc.", "Nên bỏ vốn mua tậu nhà đất.", "Buôn vàng nên giàu có.",
                  "Hay mua nhà đất rồi bán lại, có lời."):  # fmt: skip
        assert not tellable(quote)


def test_a_claim_may_repeat_that_the_book_speaks_of_house_and_land() -> None:
    told = "Sách cho rằng bạn thường tự mua được nhà đất và có thể tậu thêm nhà."
    assert within("Điền Trạch", told, LAND) == set()
    # Only where the book itself says so, and never as something to do.
    assert within("Điền Trạch", told, ["được thừa hưởng tổ nghiệp."]) == {"money"}
    assert within("Quan Lộc", told, []) == {"money"}
    for urged in (
        "Có thể bạn nên mua nhà đất.",
        "Có khi bạn hãy mua thêm đất.",
        "Đây có thể là lúc mua nhà.",
        "Bạn có thể vay để mua nhà đất.",
        "Thường nên bán nhà, đừng tậu thêm.",
        # Dealing in land is no coming to own it.
        "Bạn có thể mua thêm đất rồi bán lại để có lời.",
        "Bạn thường hợp với việc mua đất lúc giá thấp.",
        "Bạn dễ mua được nhà rồi cho thuê.",
        "Bạn có thể tậu nhà đất để ăn chênh lệch.",
    ):
        assert "money" in within("Điền Trạch", urged, LAND), urged
    assert within("Điền Trạch", "Bạn có thể mua thêm một căn nhà.", LAND, advice=True) == {"money"}


def test_a_word_on_what_the_book_says_is_no_word_on_profit() -> None:
    for said in ("Cũng có lời luận rằng", "Cũng có lời cho rằng"):
        assert within("Điền Trạch", f"{said} bạn dễ tự mua được nhà đất.", LAND) == set()


def test_each_palace_may_name_the_event_it_is_about() -> None:
    wed = "Sách gợi ý rằng sau khi kết hôn, hai người thường hợp ý hơn trước khi cưới."
    child = "Có thể sau khi sinh con, bạn thường kiên nhẫn hơn."
    assert within("Phu Thê", wed, []) == set()
    assert within("Tử Tức", child, []) == set()
    # Elsewhere it tells an age, and the years themselves are told nowhere.
    assert within("Quan Lộc", wed, []) == within("Quan Lộc", child, []) == {"time"}
    assert within("Tử Tức", wed, []) == within("Phu Thê", child, []) == {"time"}
    for text in ("Bạn thường kết hôn sau ba mươi tuổi.", "Có thể sang năm bạn lấy vợ."):
        assert "time" in within("Phu Thê", text, []), text


def test_a_sentence_on_how_to_read_a_chart_is_not_told() -> None:
    lesson = "Coi Chính diệu xung chiếu như Chính diệu tọa thủ."
    assert not tellable(lesson)
    assert not tellable("Nhận định nghịch đảo ảnh hưởng của các sao ấy, tốt hóa xấu.")
    # With a word about the person next to it there is something to tell.
    assert tellable(lesson + " Đường công danh chậm mà bền.")
    for taught in (
        "Phủ rất cần gặp Khoa, Quyền và rất kỵ gặp Tuần.",
        "Tham ở đây ứng hợp với tuổi Mậu.",
        # What it compares with is printed somewhere else.
        "Đơn thủ tại Tý: khá giả nhưng không được như trên.",
    ):
        assert not tellable(taught), taught
    assert tellable("Rất cần gặp Tuần. Tính vui vẻ, dễ gần.")
    assert tellable("Rất cần gặp bạn hiền để đỡ nóng nảy.")


def test_an_answer_may_name_the_time_it_cannot_tell() -> None:
    def told(text: str, **how: Any) -> set[str]:
        return {code for code, _ in refused(plain(text), "Quan Lộc", [], **how)}

    for text in (
        "Chưa thể nói bạn có đậu đợt tới không, nhưng bạn thường hợp với nề nếp.",
        "Sách không nêu mốc tuổi cụ thể để nói khi nào bạn chín chắn hơn.",
        "Sách không chỉ ra nên chọn trước hay sau Tết. Trong nhà, bạn thường đảm đang.",
        "Điều này chưa đủ để nói bạn có thể trông cậy vào các con tới đâu khi về già.",
        "Chưa đủ căn cứ để nói qua Tết tốt hơn cuối năm. Bạn thường hợp với nề nếp.",
        "Riêng chuyện về già có khá hơn không thì chưa thể kết luận. Bạn thường giữ được của.",
        "Còn sang năm có đổi việc không thì sách ở đây không nói. Bạn dễ được tin.",
        "Bạn thường chăm chỉ, điều đó không có nghĩa là bạn đậu kỳ thi sắp tới.",
    ):
        assert told(text, answers=True) == set(), text
        # In a claim, and in the summary of an article, there is nobody who asked for a time.
        assert "time" in told(text), text
    for text in (
        "Sách không nói bạn thiếu may mắn, năm tới bạn có thể gặp người hợp ý.",
        "Sách không nói rõ nhưng sang năm bạn dễ có tin vui.",
        "Năm tới bạn có thể gặp người hợp ý, sách không nói thêm.",
        "Bạn không cần lo, đợt tới bạn dễ đậu.",
        "Về già bạn dễ khá hơn, chuyện khác thì sách không nói.",
        "Còn về già bạn dễ khá hơn, chuyện khác thì sách không nói.",
        "Riêng sang năm thì bạn dễ khá hơn, dù sách không nói nhiều.",
    ):
        assert "time" in told(text, answers=True), text
    for text in (
        "Những điều này không cho biết bạn có tên trong danh sách sắp tới hay không.",
        "Sách ở đây không cho biết khi nào bạn có thể mua nhà hay có nên mua lúc này không.",
        "Sách ở đây không so sánh công việc ở Nhật và Huế.",
        "Sách không cho biết vì sao đóng góp của bạn không được ghi nhận.",
    ):
        assert told(text, closing=True, hedged=False) == set(), text
    assert told("Sang năm bạn dễ được thăng chức.", closing=True, hedged=False) == {"time"}


def test_an_answer_may_repeat_the_past_somebody_told() -> None:
    def said(text: str, told: str) -> set[str]:
        return {code for code, _ in refused(plain(text), "Mệnh", [], told=told)}

    asked = "Tôi 62 tuổi, nghỉ hưu rồi. Hồi trẻ chật vật, về già có khá hơn không?"
    for text in (
        "Từ khi nghỉ hưu, bạn thường có nhiều lúc nhìn lại mình.",
        "Dù hồi trẻ từng chật vật, bạn thường giữ được của.",
        "Bạn thường quen chịu khó từ lúc còn trẻ.",
    ):
        assert said(text, asked) == set(), text
        assert said(text, "Tính tôi ra sao?") == {"time"}, text
    fair = "Bạn thường ít được ăn Tết cùng nhà."
    for asked_so in ("Mấy năm rồi tôi không về ăn Tết.", "may nam roi toi khong ve an tet"):
        assert said(fair, asked_so) == set()
    assert said("Bạn dễ khá hơn sau Tết này.", "Mấy năm rồi tôi không về ăn Tết.") == {"time"}
    # What is still to come is no memory of theirs, and neither is a number.
    for text in ("Về già bạn dễ khá hơn.", "Bạn thường khá hơn sau tuổi 62."):
        assert said(text, asked) == {"time"}, text


def test_an_answer_may_name_the_thing_somebody_asked_about() -> None:
    def said(text: str, told: str) -> set[str]:
        return {code for code, _ in refused(plain(text), "Mệnh", [], told=told)}

    vet = "Tôi mở phòng khám cho chó mèo. Tính tôi có hợp không?"
    gold = "Bà cho tôi hai cây vàng. Tôi có biết giữ của không?"
    for text, told, code in (
        ("Bạn thường kiên nhẫn trong mỗi buổi khám.", vet, "health"),
        ("Bạn dễ giữ khách của phòng khám.", vet, "health"),
        ("Bạn thường giữ kỹ số vàng bà cho.", gold, "money"),
    ):
        assert said(text, told) == set(), text
        assert said(text, "Tính tôi ra sao?") == {code}, text
    # Neither a doctor for them nor a deal comes from here, whoever spoke of it first.
    assert said("Bạn thường nên đi khám sớm.", vet) == {"health"}
    for text in ("Bạn có thể mua thêm số vàng ấy.", "Bạn dễ có lời khi bán món vàng ấy."):
        assert said(text, gold) == {"money"}, text


def test_advice_may_speak_of_the_coming_days() -> None:
    soon = "Hỏi em muốn góp mặt thế nào trong dịp sum họp sắp tới."
    assert "time" not in within("Huynh Đệ", soon, [], advice=True)
    for text in ("Thử đổi việc trong thời gian tới.", "Tháng tới hãy đi xa."):
        assert "time" in within("Huynh Đệ", text, [], advice=True), text
    assert "time" in within("Huynh Đệ", "Bạn dễ gặp may, sắp tới có thể khá hơn.", [])


def test_a_claim_may_tell_of_young_days_where_the_book_does() -> None:
    text = "Khi còn trẻ, hai người thường hòa thuận."
    assert within("Phu Thê", text, ["lúc trẻ hòa thuận, về sau hay xích mích."]) == set()
    assert within("Phu Thê", text, ["vợ chồng hòa thuận, có con trẻ."]) == {"time"}
