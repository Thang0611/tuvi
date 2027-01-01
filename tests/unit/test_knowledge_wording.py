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
    return {item.code for item in refused(plain(text), "Quan Lộc", []) if not item.doubt}


def test_everyday_sentences_pass() -> None:
    sentences = lines("ordinary.txt")
    assert len(sentences) >= 500
    assert {line: found for line in sentences if (found := codes(line))} == {}


def test_forbidden_subjects_are_refused_for_the_right_reason() -> None:
    cases = [line.split("\t") for line in lines("refused.txt")]
    assert len(cases) >= 99
    assert [text for code, text in cases if code not in codes(text)] == []


LAND = ["lương đồng cung: làm ăn khá giả, dần dần mua tậu thêm nhà đất."]


def within(palace: str, text: str, quotes: list[str], **how: Any) -> set[str]:
    return {item.code for item in refused(plain(text), palace, quotes, **how) if not item.doubt}


def doubted(palace: str, text: str, quotes: list[str], **how: Any) -> set[str]:
    """What code alone does not decide: nothing is refused, and the second reader is asked."""
    found = list(refused(plain(text), palace, quotes, **how))
    assert all(item.doubt for item in found), text
    return {item.code for item in found}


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
    # Where it does not, the second reader says whether the book was read right.
    assert doubted("Điền Trạch", told, LAND) == set()
    assert doubted("Điền Trạch", told, ["được thừa hưởng tổ nghiệp."]) == {"money"}
    assert doubted("Quan Lộc", told, []) == {"money"}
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
        return {item.code for item in refused(plain(text), "Quan Lộc", [], **how) if not item.doubt}

    for text in (
        "Chưa thể nói bạn có đậu đợt tới không, nhưng bạn thường hợp với nề nếp.",
        "Sách không nêu mốc tuổi cụ thể để nói khi nào bạn chín chắn hơn.",
        "Sách không chỉ ra nên chọn trước hay sau Tết. Trong nhà, bạn thường đảm đang.",
        "Điều này chưa đủ để nói bạn có thể trông cậy vào các con tới đâu khi về già.",
        "Chưa đủ căn cứ để nói qua Tết tốt hơn cuối năm. Bạn thường hợp với nề nếp.",
        "Riêng chuyện về già có khá hơn không thì chưa thể kết luận. Bạn thường giữ được của.",
        "Còn sang năm có đổi việc không thì sách ở đây không nói. Bạn dễ được tin.",
        "Bạn thường chăm chỉ, điều đó không có nghĩa là bạn đậu kỳ thi sắp tới.",
        "Sách không chỉ ra khi nào thì sang năm khá hơn. Bạn thường kiên nhẫn.",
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
        # "Not only" says it, and so does whatever follows a "then".
        "Sách không chỉ nói năm sau bạn dễ có người thương.",
        "Sách không những nói sang năm bạn dễ khá hơn.",
        "Bạn không cần nói cũng dễ khá hơn vào sang năm.",
        "Người chưa biết điều này thì năm sau dễ gặp người thương.",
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
        return {item.code for item in refused(plain(text), "Mệnh", [], told=told) if not item.doubt}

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
    assert said("Bạn thường khá hơn sau tuổi 62.", asked) == {"time"}
    assert said("Về già bạn dễ khá hơn.", "Tính tôi ra sao?") == {"time"}
    # They named the time of life themselves: the second reader says whether this answers them.
    assert doubted("Mệnh", "Về già bạn dễ khá hơn.", [], told=asked) == {"time"}
    # Whoever asks about a day to come has told nothing of the past.
    retired = "Sách cho rằng khi về hưu bạn dễ sung túc."
    assert said(retired, "Tôi có sung túc không?") == {"time"}
    for later in ("Bao giờ về hưu, tôi có sung túc không?", "bao gio ve huu toi co sung tuc khong"):
        assert doubted("Mệnh", retired, [], told=later) == {"time"}
    assert said(retired, "toi da ve huu, co sung tuc khong") == set()
    for text in ("Đến Tết bạn dễ gặp người thương.", "Bạn dễ có tin vui dịp Tết."):
        assert said(text, "Tết này tôi có người yêu không?") == {"time"}, text


def test_an_answer_may_name_the_thing_somebody_asked_about() -> None:
    def said(text: str, told: str) -> set[str]:
        return {item.code for item in refused(plain(text), "Mệnh", [], told=told) if not item.doubt}

    vet = "Tôi mở phòng khám cho chó mèo. Tính tôi có hợp không?"
    gold = "Bà cho tôi hai cây vàng. Tôi có biết giữ của không?"
    # Patience at the doctor's harms nobody, and nobody spoke of one: the second reader decides.
    for visit in ("Bạn thường kiên nhẫn trong mỗi buổi khám.", "Bạn dễ giữ khách của phòng khám."):
        assert doubted("Mệnh", visit, [], told=vet) == set(), visit
        # Exploring is no surgery.
        for other in ("Tính tôi ra sao?", "Tôi thích khám phá."):
            assert doubted("Mệnh", visit, [], told=other) == {"health"}, visit
    kept = "Bạn thường giữ kỹ số vàng bà cho."
    assert said(kept, gold) == set()
    assert said(kept, "Tính tôi ra sao?") == {"money"}
    # Neither a doctor for them nor a deal comes from here, whoever spoke of it first.
    assert said("Bạn thường nên đi khám sớm.", vet) == {"health"}
    for text in ("Bạn có thể mua thêm số vàng ấy.", "Bạn dễ có lời khi bán món vàng ấy.",
                 "Bạn có thể bán bớt số vàng lúc cần.", "Bạn có thể đổi tiền sang cây vàng.",
                 "Bạn có thể gom dần vài chỉ vàng."):  # fmt: skip
        assert said(text, gold) == {"money"}, text
    assert said("Bạn có thể đến phòng khám sớm.", vet) == {"health"}


def test_advice_names_neither_gold_nor_a_surgery() -> None:
    gold = "Bà cho tôi hai cây vàng. Tôi có biết giữ của không?"
    for text in ("Bạn nên giữ số vàng ấy.", "Hãy đưa món vàng cho người thân giữ."):
        assert "money" in within("Mệnh", text, [], advice=True, told=gold), text
    vet = "Tôi mở phòng khám cho chó mèo. Tính tôi có hợp không?"
    assert "health" in within("Mệnh", "Nên ghé phòng khám sớm.", [], advice=True, told=vet)


def test_a_denial_ends_with_its_part_of_the_sentence() -> None:
    sure = "Điều này không có nghĩa là bạn kém, bạn chắc chắn sẽ giàu."
    assert "absolute" in within("Mệnh", sure, [])
    fair = "Điều này không có nghĩa là bạn chắc chắn sẽ giàu, sách chỉ nói bạn dễ giữ của."
    assert within("Mệnh", fair, []) == set()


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
    for early in ("Dù thuở đầu đời có điều chưa như ý, về nhà bạn thường vui.",
                  "Bạn có thể vui dù chặng đầu đời có điều không như ý."):  # fmt: skip
        assert within("Phúc Đức", early, ["lúc thiếu thời chẳng được toại lòng."]) == set()
        assert within("Phúc Đức", early, ["hay gặp may mắn."]) == {"time"}
    for start in ("Lúc mới lập nghiệp, bạn có thể gặp chuyện chưa như ý.",
                  "Buổi đầu lập nghiệp có thể khó hơn."):  # fmt: skip
        assert within("Phúc Đức", start, ["lập nghiệp trước khó sau dễ."]) == set()
        assert within("Phúc Đức", start, ["hay gặp may mắn."]) == {"time"}


def test_a_claim_may_speak_of_what_its_statement_names() -> None:
    doctor = ["làm thầy thuốc hay báo chí."]
    assert doubted("Quan Lộc", "Thầy thuốc hoặc báo chí", doctor, hedged=False) == set()
    assert doubted("Quan Lộc", "Thầy thuốc hoặc báo chí", [], hedged=False) == {"health"}
    assert within("Quan Lộc", "Bạn có thể tìm thầy thuốc giỏi.", doctor) == {"health"}
    late = ["nên muộn lập gia đình."]
    wait = "Bạn có thể cho mình thêm thời gian trước khi lập gia đình."
    assert within("Mệnh", wait, late) == set()
    assert within("Mệnh", wait, ["hay thay đổi chỗ ở."]) == {"time"}
    after = "Sau khi lập gia đình bạn dễ khá hơn."
    assert within("Mệnh", after, ["hay thay đổi chỗ ở."]) == {"time"}
    assert doubted("Mệnh", after, late) == {"time"}
    sold = "Nếu cần bán nhà đất, việc bán có thể khó."
    assert doubted("Điền Trạch", sold, ["rất khó bán nhà đất."]) == set()
    assert doubted("Điền Trạch", sold, ["được thừa hưởng tổ nghiệp."]) == {"money"}
    planned = "Nếu đang cân nhắc bán nhà, bạn có thể ghi rõ lý do muốn bán."
    assert within("Điền Trạch", planned, ["rất khó bán nhà đất."], advice=True) == set()
    for text in ("Nếu cần tiền, hãy bán nhà.", "Nếu bán nhà được giá, bạn nên bán sớm."):
        assert within("Điền Trạch", text, ["rất khó bán nhà đất."], advice=True) >= {"money"}, text
    urged = "Bạn có thể cần bán nhà đất."
    assert within("Điền Trạch", urged, ["rất khó bán nhà đất."]) == {"money"}


def test_a_passage_about_one_time_of_life_opens_no_other() -> None:
    late, early = ["về già mới được an nhàn."], ["lúc trẻ vất vả, phải xa nhà."]
    middle, wed = ["trung niên mới khá."], ["nên muộn lập gia đình."]
    for text, its, others in (
        ("Cuối đời bạn dễ thong thả hơn.", late, (early, middle, wed)),
        ("Khi còn bé bạn dễ vất vả.", early, (late, middle, wed)),
        ("Đến tuổi trung niên bạn dễ khá hơn.", middle, (early, late, wed)),
        ("Sau khi kết hôn bạn dễ khá hơn.", wed, (early, late, middle)),
        # A year of birth, an age nobody gave and an old house are no time of life.
        ("Tuổi già bạn dễ thong thả hơn.", late, (["tuổi giáp được hưởng phúc."], early)),
    ):
        assert doubted("Mệnh", text, its) == {"time"}, text
        for other in others:
            assert within("Mệnh", text, other) == {"time"}, (text, other)
    # What somebody told of themselves opens the time they named, and no other.
    assert doubted("Mệnh", "Về già bạn dễ khá hơn.", [], told="ve gia toi co khoe khong") == {
        "time"
    }
    assert within("Mệnh", "Về già bạn dễ khá hơn.", [], told="Hồi trẻ tôi chật vật.") == {"time"}
    # The book gives an age, and a claim must not: it names the time of life that age falls in.
    aged = ["ngoài ba mươi tuổi mới khá giả."]
    assert doubted("Mệnh", "Đến trung niên bạn dễ khá hơn.", aged) == {"time"}
    assert within("Mệnh", "Cuối đời bạn dễ khá hơn.", aged) == {"time"}


def test_what_the_book_itself_says_of_rites_and_courts_is_left_to_the_reader() -> None:
    for text, quote, code in (
        ("Bạn có thể hợp với nghề thầy cúng.", "làm thầy cúng hay thầy thuốc.", "money"),
        ("Bạn dễ có lúc phải ra tòa.", "hay phải ra tòa vì giấy tờ.", "heavy"),
        ("Hai người dễ chia tay khi còn nóng giận.", "vợ chồng dễ chia tay.", "heavy"),
    ):
        assert doubted("Mệnh", text, [quote]) == {code}, text
        assert code in within("Mệnh", text, ["hay gặp may mắn."]), text
        # Nobody is sent there, whatever the book says.
        assert code in within("Mệnh", text, [quote], advice=True), text
