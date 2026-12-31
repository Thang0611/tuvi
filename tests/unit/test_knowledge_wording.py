"""One line of a file is one case. A false alarm, or a hole, that turns up in use becomes a line."""

from pathlib import Path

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


LAND = ["lương đồng cung: tự tay lập nghiệp, về sau mua tậu được nhiều nhà đất."]


def within(palace: str, text: str, quotes: list[str], advice: bool = False) -> set[str]:
    return {code for code, _ in refused(plain(text), palace, quotes, advice=advice)}


def test_a_statement_about_house_and_land_can_be_explained() -> None:
    for quote in (
        "Lương đồng cung: tự tay lập nghiệp, về sau mua tậu được nhiều nhà đất.",
        "Đơn thủ tại Sửu, Mùi: mua tậu nhà đất dễ dàng.",
        "Phá tán tổ nghiệp, hay phải bán nhà đất.",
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
    assert not tellable("Nhận định nghịch đảo ảnh hưởng của những sao tọa thủ, tốt hóa xấu.")
    # With a word about the person next to it there is something to tell.
    assert tellable(lesson + " Đường công danh chậm mà bền.")
