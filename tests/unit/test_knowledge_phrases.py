"""The sentence reader on made-up sentences. Expected trees are written by hand."""

from typing import Any

import pytest

from src.domain.knowledge.conditions import check
from src.domain.knowledge.facts import BRANCHES
from src.domain.knowledge.phrases import (
    Topic,
    read_case,
    read_heading,
    read_sentence,
    read_whole,
)


def star(name: str, at: str = "here", **more: Any) -> Any:
    return {"is": "star", "star": name, "at": at} | more


def hoa(name: str, at: str = "here") -> Any:
    return {"is": "hoa", "hoa": name, "at": at}


def level(name: str, *levels: Any, at: str = "here") -> Any:
    return {"is": "level", "star": name, "at": at, "in": list(levels)}


def branch(*names: Any) -> Any:
    return {"is": "branch", "in": list(names)}


def every(*nodes: Any) -> Any:
    return {"all": list(nodes)}


def some(*nodes: Any) -> Any:
    return {"any": list(nodes)}


def list_of(*nodes: Any, text: str) -> Any:
    """A comma list at a distance: any or all of it, so a part of it settles nothing."""
    return {"agree": [some(*nodes), every(*nodes)], "why": "partial", "text": text}


def read(text: str, *stars: Any) -> Any:
    return read_sentence(text, Topic(stars)).node


def stem(*names: Any) -> Any:
    return {"is": "stem", "in": list(names)}


MALE, FEMALE = ({"is": "sex", "sex": sex} for sex in ("male", "female"))
YANG, YIN = ("Giáp", "Bính", "Mậu", "Canh", "Nhâm"), ("Ất", "Đinh", "Kỷ", "Tân", "Quý")
SAT = ["Kình Dương", "Đà La", "Hỏa Tinh", "Linh Tinh", "Địa Không", "Địa Kiếp"]
HY = ("Hỷ", "Hỉ")
HY_OPEN = {"agree": [star("Thiên Hỷ"), star("Hỷ Thần")], "why": "star_name"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Cung Mệnh có Tham tọa thủ, là người vui vẻ.", star("Tham Lang")),
        (
            "Cung Mệnh an tại Tý, Ngọ có Cự tọa thủ, nên khá giả.",
            every(branch("Tý", "Ngọ"), star("Cự Môn")),
        ),
        # Seated together means all of them.
        (
            "Cung Mệnh có Tử, Tham tọa thủ đồng cung, nên khá giả.",
            every(star("Tử Vi"), star("Tham Lang")),
        ),
        ("Tham miếu, vượng hay đắc địa, nên khá giả.", level("Tham Lang", "Miếu", "Vượng", "Đắc")),
        ("Tham dù đắc địa hay hãm địa, cũng khá giả.", star("Tham Lang")),
        (
            "Tham tọa thủ, dù đắc địa hay hãm địa, nếu gặp Riêu đồng cung cũng khá giả.",
            every(star("Tham Lang"), star("Thiên Riêu")),
        ),
        (
            "Tham sáng sủa tốt đẹp, nên khá giả.",
            {"is": "light", "stars": ["Tham Lang"], "at": "here", "light": "bright"},
        ),
        # A bare "gặp" leaves the distance to the evaluator.
        ("Tham gặp Hình, nên khá giả.", every(star("Tham Lang"), star("Thiên Hình", "near"))),
        (
            "Tham gặp Hình hoặc đồng cung, hoặc xung chiếu, nên khá giả.",
            every(star("Tham Lang"), some(star("Thiên Hình"), star("Thiên Hình", "opposite"))),
        ),
        (
            "Tham gặp Tả, Hữu hội hợp, nên khá giả.",
            every(
                star("Tham Lang"),
                list_of(star("Tả Phù", "meet"), star("Hữu Bật", "meet"), text="Tả, Hữu"),
            ),
        ),
        (
            "Tham gặp Tả hay Hữu hội hợp, nên khá giả.",
            every(star("Tham Lang"), some(star("Tả Phù", "meet"), star("Hữu Bật", "meet"))),
        ),
        # "cùng với" keeps the relation of the list before it.
        (
            "Tham gặp Hình hội hợp cùng với Riêu, nên khá giả.",
            every(star("Tham Lang"), star("Thiên Hình", "meet"), star("Thiên Riêu", "meet")),
        ),
        (
            "Tham không bị Kình, Đà xâm phạm, nên khá giả.",
            every(
                star("Tham Lang"),
                {"not": some(star("Kình Dương", "near"), star("Đà La", "near"))},
            ),
        ),
        (
            "Tham gặp Tuần, Triệt án ngữ, nên khá giả.",
            every(
                star("Tham Lang"),
                some({"is": "marker", "marker": "Tuần"}, {"is": "marker", "marker": "Triệt"}),
            ),
        ),
        (
            "Tham gặp nhiều Sát tinh hội hợp, nên khá giả.",
            every(
                star("Tham Lang"),
                {"is": "many", "stars": SAT, "at": "meet", "text": "nhiều Sát tinh"},
            ),
        ),
        (
            "Cung Mệnh có Tham tọa thủ, lại giáp Tả, giáp Hữu, nên khá giả.",
            every(star("Tham Lang"), {"is": "flank", "stars": ["Tả Phù", "Hữu Bật"]}),
        ),
        # A star at a named branch elsewhere does not move the palace there.
        (
            "Cung Mệnh an tại Sửu có Nhật, Nguyệt tọa thủ đồng cung tại Mùi xung chiếu, là quý.",
            every(
                branch("Sửu"),
                star("Thái Dương", "opposite"),
                star("Thái Âm", "opposite"),
                {"is": "sits", "star": "Thái Dương", "in": ["Mùi"]},
                {"is": "sits", "star": "Thái Âm", "in": ["Mùi"]},
            ),
        ),
        # "hay có" starts over, and the first half does not leak into the second.
        (
            "Cung Mệnh có Tham tọa thủ gặp Hỏa chiếu, hay có Hỏa tọa thủ gặp Tham chiếu, là quý.",
            some(
                every(star("Tham Lang"), star("Hỏa Tinh", "aspect")),
                every(star("Hỏa Tinh"), star("Tham Lang", "aspect")),
            ),
        ),
        (
            "Cung Mệnh an tại Tý có Tham tọa thủ hay an tại Ngọ có Cự tọa thủ, là quý.",
            some(
                every(branch("Tý"), star("Tham Lang")),
                every(branch("Ngọ"), star("Cự Môn")),
            ),
        ),
        (
            "Đàn bà tuổi Giáp, Quý có Tham tọa thủ, nên khá giả.",
            every(
                {"is": "sex", "sex": "female"},
                {"is": "stem", "in": ["Giáp", "Quý"]},
                star("Tham Lang"),
            ),
        ),
        # The same word is a star inside a list of stars.
        (
            "Tham gặp Quang hay Quý đồng cung, nên khá giả.",
            every(star("Tham Lang"), some(star("Ân Quang"), star("Thiên Quý"))),
        ),
        (
            "Cung Mệnh có Tham tọa thủ (hay có Cự tọa thủ) gặp Hình đồng cung, nên khá giả.",
            every(some(star("Tham Lang"), star("Cự Môn")), star("Thiên Hình")),
        ),
        ("Cung nhị hợp có Tham tọa thủ, nên khá giả.", star("Tham Lang", "pair")),
        ("Cung Mệnh giáp Tả, Hữu, nên khá giả.", {"is": "flank", "stars": ["Tả Phù", "Hữu Bật"]}),
        ("Cung Mệnh và cung Thân đồng nhất, nên khá giả.", {"is": "body", "in": ["menh"]}),
        (
            "Cung Mệnh vô Chính diệu, gặp Hình đồng cung, nên khá giả.",
            every({"is": "marker", "marker": "Vô chính diệu"}, star("Thiên Hình")),
        ),
        # The condition goes on after the colon when another palace is named there.
        (
            "Cung Mệnh có Tham tọa thủ: cung Thân có Cự tọa thủ gặp Hình đồng cung là người khéo.",
            every(
                star("Tham Lang"),
                star("Cự Môn", of="than"),
                star("Thiên Hình", of="than"),
            ),
        ),
        # "cũng" between a star and its level belongs to the star.
        (
            "Tham đắc địa gặp Cự cũng đắc địa đồng cung, tất khá giả.",
            every(level("Tham Lang", "Đắc"), level("Cự Môn", "Đắc")),
        ),
        # One statement about two groups of people speaks to both.
        (
            "Tham đắc địa ứng hợp với tuổi Giáp, Kỷ và khắc tuổi Bính, Dần. Vậy nên xem riêng.",
            every(
                level("Tham Lang", "Đắc"),
                some(
                    {"is": "stem", "in": ["Giáp", "Kỷ"]},
                    {"is": "stem", "in": ["Bính"]},
                    {"is": "year", "in": ["Dần"]},
                ),
            ),
        ),
        # What a star needs or avoids is what the book says about it, not a condition.
        (
            "Cung Mệnh an tại Tý có Tham tọa thủ, kỵ gặp Hình đồng cung.",
            every(branch("Tý"), star("Tham Lang")),
        ),
        (
            "Cung Mệnh có Tham tọa thủ, rất cần gặp Hình đồng cung mới khá giả.",
            star("Tham Lang"),
        ),
        ("Cung Mệnh có Tham tọa thủ, bị thua thiệt nhiều nhất.", star("Tham Lang")),
        # "không có X tọa thủ" is about the palace itself, not about what it meets.
        (
            "Cung Mệnh có Tham tọa thủ, nếu không có Hình tọa thủ thì khá giả.",
            every(star("Tham Lang"), {"not": star("Thiên Hình")}),
        ),
        # A star named again after "hay" starts the second case from that star.
        (
            "Cung Mệnh an tại Tý có Tham tọa thủ, không gặp Hình đồng cung, không gặp Riêu đồng"
            " cung, hay nếu Tham gặp Hỏa đồng cung, tất khá giả.",
            some(
                every(
                    branch("Tý"),
                    star("Tham Lang"),
                    {"not": star("Thiên Hình")},
                    {"not": star("Thiên Riêu")},
                ),
                every(branch("Tý"), star("Tham Lang"), star("Hỏa Tinh")),
            ),
        ),
        # People of different years with a palace each are cases, not one impossible person.
        (
            "Tuổi Giáp mà cung Mệnh an tại Tý có Tham tọa thủ, tuổi Ất, Bính mà cung Mệnh an tại"
            " Ngọ có Tham tọa thủ, và tuổi Dần mà có Cự thủ Mệnh, tất khá giả.",
            some(
                every(stem("Giáp"), branch("Tý"), star("Tham Lang")),
                every(stem("Ất", "Bính"), branch("Ngọ"), star("Tham Lang")),
                every({"is": "year", "in": ["Dần"]}, star("Cự Môn")),
            ),
        ),
        (
            "Đàn bà có Tham tọa thủ, sinh năm Dần, tất khá giả.",
            every(FEMALE, star("Tham Lang"), {"is": "year", "in": ["Dần"]}),
        ),
        (
            "Tham đắc địa ứng hợp với Giáp, Kỷ.",
            every(level("Tham Lang", "Đắc"), stem("Giáp", "Kỷ")),
        ),
        # Dương nam, âm nữ: the sex together with the kind of birth year.
        (
            "Âm nam tuổi Đinh có Tham tọa thủ, nên khá giả.",
            every(MALE, stem(*YIN), stem("Đinh"), star("Tham Lang")),
        ),
        (
            "Tham đắc địa ứng hợp với Dương nam, Dương nữ.",
            every(
                level("Tham Lang", "Đắc"),
                some(every(MALE, stem(*YANG)), every(FEMALE, stem(*YANG))),
            ),
        ),
        ("Đàn bà con gái có Tham tọa thủ, nên khá giả.", every(FEMALE, star("Tham Lang"))),
        (
            "Tuổi Giáp có cung Mệnh an tại Tý, có Tham tọa thủ, nên khá giả.",
            every(stem("Giáp"), branch("Tý"), star("Tham Lang")),
        ),
        ("Tham miếu địa tọa thủ tại cung Mệnh, nên khá giả.", level("Tham Lang", "Miếu")),
        # "gặp A, B, hay gặp C, D": two pairs, not one list.
        (
            "Cung Mệnh có Tham tọa thủ, gặp Hỏa đồng cung, Mã xung chiếu, hay gặp Mã đồng cung,"
            " Hỏa xung chiếu, nên khá giả.",
            some(
                every(star("Tham Lang"), star("Hỏa Tinh"), star("Thiên Mã", "opposite")),
                every(star("Tham Lang"), star("Thiên Mã"), star("Hỏa Tinh", "opposite")),
            ),
        ),
        (
            "Cung Mệnh có Tham tọa thủ, gặp Mã xung chiếu, hay Mã tọa thủ, Tham xung chiếu,"
            " nên khá giả.",
            some(
                every(star("Tham Lang"), star("Thiên Mã", "opposite")),
                every(star("Thiên Mã"), star("Tham Lang", "opposite")),
            ),
        ),
        # The second case is about the same person as the first.
        (
            "Đàn bà có Tham tọa thủ gặp Hỏa chiếu, hay có Hỏa tọa thủ gặp Tham chiếu, là quý.",
            some(
                every(FEMALE, star("Tham Lang"), star("Hỏa Tinh", "aspect")),
                every(FEMALE, star("Hỏa Tinh"), star("Tham Lang", "aspect")),
            ),
        ),
        (
            "Tuổi Giáp mà cung Mệnh an tại Tý có Tham tọa thủ hay an tại Ngọ có Cự tọa thủ,"
            " là quý.",
            some(
                every(stem("Giáp"), branch("Tý"), star("Tham Lang")),
                every(stem("Giáp"), branch("Ngọ"), star("Cự Môn")),
            ),
        ),
        (
            "Cung Mệnh không bị Hình xâm phạm, có Tham tọa thủ, nên khá giả.",
            every({"not": star("Thiên Hình", "near")}, star("Tham Lang")),
        ),
        (
            "Tham xa lánh được Kình, hay Riêu, nên khá giả.",
            every(
                star("Tham Lang"),
                {"not": some(star("Kình Dương", "near"), star("Thiên Riêu", "near"))},
            ),
        ),
        ("Tham gặp Ân đồng cung, nên khá giả.", every(star("Tham Lang"), star("Ân Quang"))),
        (
            "Cung Mệnh an tại cung Tý có Tham tọa thủ, gặp lại Hình đồng cung, nên khá giả.",
            every(branch("Tý"), star("Tham Lang"), star("Thiên Hình")),
        ),
    ],
)
def test_reads_a_sentence(text: str, expected: Any) -> None:
    node = read(text)
    assert node == expected
    assert check(node) == []


def test_the_palace_a_sentence_names_first_is_the_one_under_judgement() -> None:
    both = read_sentence("Cung Thân có Tham tọa thủ, cung Mệnh có Cự tọa thủ, là quý.", Topic())
    assert both.node == every(star("Tham Lang"), star("Cự Môn", of="menh"))
    assert both.named == ("than", "menh")
    assert read_sentence("Tham tọa thủ, là quý.", Topic()).named == ()
    # In a chapter about Mệnh alone, Thân is always another palace.
    other = read_sentence("Cung Thân có Tham tọa thủ, là quý.", Topic(here=("menh",)))
    assert other.node == star("Tham Lang", of="than")
    assert other.named == ()


def test_a_star_that_guards_menh_names_the_palace() -> None:
    assert read_sentence("Tham thủ Mệnh, là quý.", Topic()).named == ("menh",)
    # In a chapter about another palace that star is not in the palace under judgement.
    other = read_sentence("Tham thủ Mệnh, là quý.", Topic(here=("quan_loc",)))
    assert (other.node, other.named) == (star("Tham Lang", of="menh"), ())


def test_a_section_about_a_pair_means_either_of_them_until_it_says_together() -> None:
    pair = ("Tả Phù", "Hữu Bật")
    assert read("Tả, Hữu tọa thủ, nên khá giả.", *pair) == some(star("Tả Phù"), star("Hữu Bật"))
    assert read("Tả, Hữu tọa thủ đồng cung, nên khá giả.", *pair) == every(
        star("Tả Phù"), star("Hữu Bật")
    )


@pytest.mark.parametrize(
    ("text", "stars", "expected"),
    [
        # A fixed companion or the topic settles a short name.
        ("Lộc, Quyền tọa thủ đồng cung", (), every(hoa("Lộc"), hoa("Quyền"))),
        ("Lộc tọa thủ", ("Lộc Tồn",), star("Lộc Tồn")),
        # Nothing settles it here, so both stay open.
        (
            "Lộc tọa thủ",
            (),
            {"agree": [hoa("Lộc"), star("Lộc Tồn")], "why": "star_name", "text": "Lộc"},
        ),
        ("Phủ tọa thủ", ("Tử Vi",), star("Thiên Phủ")),
        # Two stars that never share a palace.
        ("Kình, Đà tọa thủ", (), some(star("Kình Dương"), star("Đà La"))),
        ("Song Hao tọa thủ", (), some(star("Đại Hao"), star("Tiểu Hao"))),
        # The two always face each other, so one of them alone in sight settles nothing.
        (
            "Song Hao hội hợp",
            (),
            list_of(star("Đại Hao", "meet"), star("Tiểu Hao", "meet"), text="Song Hao"),
        ),
        ("Song Lộc hội hợp", (), every(hoa("Lộc", "meet"), star("Lộc Tồn", "meet"))),
        ("Đế Vượng tọa thủ", (), {"is": "stage", "stage": "Đế Vượng", "at": "here"}),
    ],
)
def test_short_names(text: str, stars: Any, expected: Any) -> None:
    assert read_whole(text, Topic(stars)) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Điếu đồng cung", star("Điếu Khách")),
        ("Toái đồng cung", star("Phá Toái")),
        ("Đới đồng cung", {"is": "stage", "stage": "Quan Đới", "at": "here"}),
        ("Cô (hay Qủa) đồng cung", some(star("Cô Thần"), star("Quả Tú"))),
        # Two spellings of one name are settled, or left open, by the same neighbours.
        *((f"Đào, {name} đồng cung", every(star("Đào Hoa"), star("Thiên Hỷ"))) for name in HY),
        *((f"{name} đồng cung", HY_OPEN | {"text": name}) for name in HY),
        # Four stars carry this name, and the book never says which three voids it counts.
        ("Đức đồng cung", {"is": "unread", "text": "Đức đồng cung", "why": "unread"}),
        ("Tam Không hội hợp", {"is": "unread", "text": "Tam Không hội hợp", "why": "unread"}),
    ],
)
def test_a_short_name_is_read_only_when_the_book_ties_it_to_one_star(
    text: str, expected: Any
) -> None:
    assert read_whole(text, Topic()) == expected


@pytest.mark.parametrize(
    ("text", "left"),
    [
        ("Tham gặp Hình ở phía đông cung, nên khá giả.", "ở phía đông cung"),
        ("Tham gập Hình hội hợp, nên khá giả.", "gập Hình hội hợp"),
        ("Tham đắc địa mà sinh ban ngày, nên khá giả.", "sinh ban ngày"),
        ("Tham không gặp Kinh hội hợp, nên khá giả.", "không gặp Kinh hội hợp"),
        ("Người sinh ở phương Đông mà cung Mệnh có Tham tọa thủ, nên khá giả.", None),
        # The words "mà", "là" and "cũng" may still carry the condition on.
        (
            "Tham đắc địa mà không gặp sự cứu giải kể trên, thật đáng lo.",
            "không gặp sự cứu giải kể trên",
        ),
        ("Tham đắc địa là sao rực rỡ hội hợp, tất khá giả.", "là sao rực rỡ hội hợp"),
    ],
)
def test_words_it_does_not_know_block_a_match(text: str, left: Any) -> None:
    node = read(text, "Tham Lang")
    parts = node.get("all", [node])
    unread = [part for part in parts if part["is"] == "unread"]
    assert [part["why"] for part in unread] == ["unread"]
    if left:
        assert unread[0]["text"] == left


def test_a_star_does_not_meet_itself_in_a_group() -> None:
    others = [name for name in SAT if name != "Kình Dương"]
    met = read("Kình tọa thủ gặp Sát tinh hội hợp, nên khó.", "Kình Dương")
    assert met == every(star("Kình Dương"), some(*(star(name, "meet") for name in others)))
    far = read(
        "Cung Mệnh có Tham, Kình tọa thủ đồng cung, không bị Sát tinh xâm phạm, nên khá giả."
    )
    assert far["all"][-1] == {"not": some(*(star(name, "near") for name in others))}
    many = read("Kình gặp nhiều Sát tinh hội hợp, nên khó.", "Kình Dương")
    assert many["all"][-1]["stars"] == others


def test_an_unread_choice_decides_nothing() -> None:
    """The words nobody read may open a second way, so the part that was read is not enough."""
    node = read("Tham gặp Hình đồng cung, hay gặp hinh đồng cung, nên khá giả.")
    known, left = node["agree"]
    assert known == every(star("Tham Lang"), star("Thiên Hình"))
    assert (left["is"], left["text"]) == ("unread", "hay gặp hinh đồng cung")
    assert check(node) == []


def test_a_star_followed_by_unknown_words_is_not_seated() -> None:
    node = read("Cung Mệnh an tại Tý, Tham chung vai với Cự, nên khá giả.")
    place, left = node["all"]
    assert place == branch("Tý")
    assert (left["is"], left["text"]) == ("unread", "Tham chung vai với Cự")


def test_a_lifetime_is_not_a_birth_year() -> None:
    assert read("Tuổi thọ cũng dài.") is None


def test_a_vague_quantity_is_never_counted() -> None:
    node = read("Tham gặp nhiều sao sáng sủa tốt đẹp hội hợp, nhất là Tả, Hữu, nên khá giả.")
    assert node["all"][0] == star("Tham Lang")
    assert node["all"][1]["why"] == "threshold"


@pytest.mark.parametrize(
    "examples", ["Sát tinh hãm địa hay Song Hao, Hổ, Kỵ, Hình", "Không, Kiếp, Hao, Kỵ, Tuế"]
)
def test_examples_of_a_vague_quantity_are_no_condition(examples: str) -> None:
    """ "many dark stars, above all A, B": a chart without A and B may still have many of them."""
    node = read(f"Tham gặp nhiều sao mờ ám xấu xa hội hợp, nhất là {examples}, là người lo.")
    assert node["all"][0] == star("Tham Lang")
    (left,) = node["all"][1:]
    assert (left["is"], left["why"]) == ("unread", "threshold")
    assert left["text"].endswith(examples)


def test_a_choice_may_name_a_pair() -> None:
    node = read("Tham gặp Hình đồng cung, hay Song Hao đồng cung, nên lo.")
    hao = some(star("Đại Hao"), star("Tiểu Hao"))
    assert node == every(star("Tham Lang"), some(star("Thiên Hình"), hao))


def test_the_person_of_a_palace_may_open_a_sentence() -> None:
    reading = read_sentence("Người có Mệnh vô Chính diệu rất khôn ngoan.", Topic())
    assert reading.node == {"is": "marker", "marker": "Vô chính diệu"}
    assert reading.rest == "rất khôn ngoan."
    # "Mệnh Không, Thân Kiếp" names two palaces in a short form the reader does not know.
    short = read_sentence("Người có Mệnh Không, Thân Kiếp rất khôn ngoan.", Topic()).node
    assert short and "unread" in str(short)


def test_what_the_meaning_waits_for_is_part_of_the_condition() -> None:
    both = list_of(star("Hỏa Tinh", "meet"), star("Linh Tinh", "meet"), text="Hỏa, Linh")
    for need in ("cần phải gặp", "cần phải", "cần gặp", "phải có", "phải gặp"):
        text = f"Cung Mệnh có Tham tọa thủ, {need} Hỏa, Linh hội hợp mới nên việc lớn."
        assert read(text) == every(star("Tham Lang"), both), need
    # Advice without "mới", and a need that is not about the chart, change nothing.
    for text in (
        "Cung Mệnh có Tham tọa thủ, rất cần gặp Hỏa, Linh hội hợp.",
        "Cung Mệnh có Tham tọa thủ, cần phải chăm chỉ mới nên việc lớn.",
        "Cung Mệnh có Tham tọa thủ, nên vui. Cần phải gặp Hỏa đồng cung mới giàu.",
    ):
        assert read(text) == star("Tham Lang"), text


def test_a_place_or_stars_is_not_the_place_alone() -> None:
    text = "Cung Mệnh an tại Sửu hoặc có Tham tọa thủ tại Mùi xung chiếu, nên vui."
    away = (star("Tham Lang", "opposite"), {"is": "sits", "star": "Tham Lang", "in": ["Mùi"]})
    assert read(text) == {
        "agree": [some(branch("Sửu"), every(*away)), every(branch("Sửu"), *away)],
        "why": "ambiguous",
        "text": "hoặc",
    }


def test_a_misspelled_branch_keeps_both_readings() -> None:
    node = read("Cung Mệnh an tại Ty, Hợi có Tham tọa thủ, nên khá giả.")
    assert node["all"][0] == {
        "agree": [branch("Tý", "Hợi"), branch("Tỵ", "Hợi")],
        "why": "typo",
        "text": "vị trí in thiếu dấu",
    }


def test_a_shared_ending_after_two_halves_stays_open() -> None:
    node = read(
        "Cung Mệnh có Tham tọa thủ gặp Hỏa chiếu, hay có Hỏa tọa thủ gặp Tham chiếu,"
        " nếu lại gặp thêm Kình đồng cung, tất khá giả."
    )
    plain, shared = node["agree"]
    assert plain["any"][0] == every(star("Tham Lang"), star("Hỏa Tinh", "aspect"))
    assert shared["any"][0]["all"][-1] == star("Kình Dương")
    assert plain["any"][1] == shared["any"][1]


@pytest.mark.parametrize(
    "meaning", ["nên khá giả, gặp may.", "có uy quyền.", "hay giúp người.", "không có con."]
)
def test_the_meaning_starts_after_the_condition(meaning: str) -> None:
    reading = read_sentence(f"Tham đắc địa, {meaning}", Topic())
    assert reading.node == level("Tham Lang", "Đắc")
    assert reading.rest == meaning


def test_a_sentence_without_a_chart_condition_has_no_node() -> None:
    assert read("Người có phúc thường biết giữ mình.") is None


@pytest.mark.parametrize(
    ("text", "expected", "stars"),
    [
        ("Tham Lang", star("Tham Lang"), ("Tham Lang",)),
        ("Tử, Tham đồng cung", every(star("Tử Vi"), star("Tham Lang")), ("Tử Vi", "Tham Lang")),
        ("Kình, Đà", some(star("Kình Dương"), star("Đà La")), ("Kình Dương", "Đà La")),
        ("Vô Chính diệu", {"is": "marker", "marker": "Vô chính diệu"}, ()),
        (
            "Tả, Hữu",
            {
                "agree": [
                    some(star("Tả Phù"), star("Hữu Bật")),
                    every(star("Tả Phù", "meet"), star("Hữu Bật", "meet")),
                ],
                "why": "partial",
                "text": "Tả, Hữu",
            },
            ("Tả Phù", "Hữu Bật"),
        ),
    ],
)
def test_reads_a_heading(text: str, expected: Any, stars: Any) -> None:
    assert read_heading(text) == (expected, stars)


def test_a_heading_that_names_one_entry_of_the_book_means_either_star() -> None:
    pairs = frozenset({frozenset({"Tả Phù", "Hữu Bật"})})
    seated = some(star("Tả Phù"), star("Hữu Bật"))
    # Both in sight but neither seated: the heading does not say whether that counts.
    met = every(star("Tả Phù", "meet"), star("Hữu Bật", "meet"))
    far = {"agree": [met, seated], "why": "distance", "text": "Tả, Hữu"}
    assert read_heading("Tả, Hữu", pairs) == (some(seated, far), ("Tả Phù", "Hữu Bật"))
    # Said to be together, or part of a longer list, it is not that entry.
    together, _ = read_heading("Tả, Hữu đồng cung", pairs)
    assert together == every(star("Tả Phù"), star("Hữu Bật"))
    longer, _ = read_heading("Tả, Hữu, Hình", pairs)
    assert longer["why"] == "partial"


def test_the_light_of_a_pair_is_the_light_of_the_star_in_the_palace() -> None:
    pair = ("Tả Phù", "Hữu Bật")
    light = {"is": "light", "stars": list(pair), "light": "bright"}
    assert read_whole("Sáng sủa tốt đẹp", Topic(pair)) == light | {"at": "meet"}
    assert read_whole("Sáng sủa tốt đẹp", Topic(pair, either=True)) == light | {"at": "here"}


def test_an_unknown_heading_never_matches() -> None:
    node, stars = read_heading("Bàn về phúc phận")
    assert node["is"] == "unread"
    assert stars == ()


# --- Lines that list several cases


def cases(text: str, star_of_heading: str = "Thiên Đồng") -> Any:
    return read_whole(text, Topic((star_of_heading,), ("tu_tuc",), outline=True))


ALONE = {"is": "alone"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Lương đồng cung, Cự đồng cung", some(star("Thiên Lương"), star("Cự Môn"))),
        # Each case keeps its own place.
        (
            "Nguyệt đồng cung tại Tý, Lương đồng cung",
            some(every(star("Thái Âm"), branch("Tý")), star("Thiên Lương")),
        ),
        (
            "Đơn thủ tại Dậu hoặc Nguyệt đồng cung tại Ngọ",
            some(every(ALONE, branch("Dậu")), every(star("Thái Âm"), branch("Ngọ"))),
        ),
        (
            "Đơn thủ tại Mão, Lương đồng cung, Cự đồng cung",
            some(every(ALONE, branch("Mão")), star("Thiên Lương"), star("Cự Môn")),
        ),
        (
            "Đơn thủ tại Mão, đơn thủ tại Dậu",
            some(every(ALONE, branch("Mão")), every(ALONE, branch("Dậu"))),
        ),
        # What stands before the first case is about the person and holds for every case.
        (
            "Đàn bà, Lương đồng cung, Cự đồng cung",
            some(every(FEMALE, star("Thiên Lương")), every(FEMALE, star("Cự Môn"))),
        ),
        # Stars that do meet on some chart are all asked for, as printed.
        ("Lương đồng cung, Kình đồng cung", every(star("Thiên Lương"), star("Kình Dương"))),
    ],
)
def test_cases_no_chart_can_hold_together_are_a_choice(text: str, expected: Any) -> None:
    assert cases(text) == expected


def test_a_star_that_is_never_there_does_not_take_its_neighbour_along() -> None:
    """Thiên Tướng never sits beside Thiên Phủ, and the line is printed under Thiên Phủ too."""
    two = some(star("Tử Vi"), star("Thiên Tướng"))
    assert cases("Tử đồng cung, Tướng đồng cung", "Thiên Phủ") == two
    turned = some(star("Thiên Tướng"), star("Tử Vi"))
    assert cases("Tướng đồng cung, Tử đồng cung", "Thiên Phủ") == turned
    placed = some(every(star("Thiên Đồng"), branch("Tý")), star("Thiên Lương"))
    assert cases("Đồng đồng cung tại Tý, Lương đồng cung", "Thái Âm") == placed
    # Only seats beside the star are cases of a list. What the star meets narrows the case before.
    both = every(star("Tử Vi"), star("Thiên Tướng", "opposite"))
    assert cases("Tử đồng cung, Tướng xung chiếu", "Thiên Phủ") == both


def test_a_place_no_chart_can_have_does_not_turn_the_rest_into_a_choice() -> None:
    """Đồng stands alone at Mão, never at Tý. The slip must not make the last clause enough."""
    both = every(ALONE, branch("Tý"), star("Kình Dương"))
    assert cases("Đơn thủ tại Tý, Kình đồng cung") == both
    # Alone or beside another star are two cases wherever the palace is.
    slip = some(every(ALONE, branch("Tý")), star("Thiên Lương"))
    assert cases("Đơn thủ tại Tý, Lương đồng cung") == slip


def test_what_follows_the_last_case_may_belong_to_all_of_them() -> None:
    tree = cases("Lương đồng cung, Cự đồng cung, gặp Kình đồng cung")
    late = star("Kình Dương")
    assert tree["why"] == "ambiguous"
    assert tree["agree"] == [
        some(star("Thiên Lương"), every(star("Cự Môn"), late)),
        some(every(star("Thiên Lương"), late), every(star("Cự Môn"), late)),
    ]


# --- Lines that name stars and nothing else


def bare(text: str, *stars: str) -> Any:
    return read_case(text, Topic(stars or ("Bạch Hổ",), ("tat_ach",), outline=True))


def afar(*names: str, at: str = "near") -> list[Any]:
    return [star(name, at) for name in names]


def test_a_bare_star_that_only_faces_the_palace_is_neither_a_match_nor_ruled_out() -> None:
    assert bare("Hình") == star("Thiên Hình", "near")
    # Two stars that never share a palace, and a plain choice, ask for one of them.
    assert bare("Kình, Đà") == some(*afar("Kình Dương", "Đà La"))
    assert bare("Hình hay Riêu") == some(*afar("Thiên Hình", "Thiên Riêu"))
    open_name = {"why": "star_name", "text": "Hỷ"}
    assert bare("Hỷ") == {"agree": afar("Thiên Hỷ", "Hỷ Thần")} | open_name


def test_a_bare_list_is_met_only_by_all_of_it_in_the_palace() -> None:
    """The book says neither whether one is enough nor whether they sit there or only meet it."""
    assert bare("Hình, Riêu") == list_of(*afar("Thiên Hình", "Thiên Riêu"), text="Hình, Riêu")
    # No chart seats Thiên Lương beside Tham Lang, which leaves the list open at best.
    mixed = bare("Lương, Riêu", "Tham Lang")
    assert mixed == list_of(*afar("Thiên Lương", "Thiên Riêu"), text="Lương, Riêu")
    # The light of the star of the heading may come first.
    lit = bare("Sáng sủa, Hình, Riêu", "Thái Dương")
    light = {"is": "light", "stars": ["Thái Dương"], "at": "here", "light": "bright"}
    assert lit == every(light, bare("Hình, Riêu"))


def test_major_stars_that_never_share_a_palace_can_only_meet() -> None:
    whole, met = ("Thất Sát", "Thái Dương"), {"why": "partial", "text": "Sát, Nhật"}
    tree = {"agree": [some(*afar(*whole)), every(*afar(*whole, at="meet"))]} | met
    assert bare("Sát, Nhật") == tree
    # These two do share one, so that is what the list asks for.
    assert bare("Cơ, Lương") == list_of(*afar("Thiên Cơ", "Thiên Lương"), text="Cơ, Lương")


@pytest.mark.parametrize(
    "text",
    ["Hình đồng cung", "Hình, Riêu hội hợp", "Tử, Phủ sáng sủa tốt đẹp", "gặp Hình", "Hình ấy"],
)
def test_a_line_that_says_where_its_stars_stand_is_read_as_said(text: str) -> None:
    topic = Topic(("Bạch Hổ",), ("tat_ach",), outline=True)
    assert read_case(text, topic) == read_whole(text, topic)


# --- What a palace or a birth is, where the book says how to tell


def test_a_palace_of_yang_or_yin_is_told_by_its_branch() -> None:
    yang, yin = BRANCHES[::2], BRANCHES[1::2]
    assert cases("Cung Tử Tức là Dương cung") == branch(*yang)
    assert cases("Cung Tử Tức là Âm cung") == branch(*yin)
    reading = read_sentence("Cung Tử Tức là Âm cung thì đông vui.", Topic((), ("tu_tuc",)))
    assert (reading.node, reading.rest) == (branch(*yin), "thì đông vui.")


SOUTH = ("Thiên Phủ|Thiên Tướng|Thiên Lương|Thất Sát|Thiên Đồng|Thái Dương|Thiên Cơ").split("|")
NORTH = ("Thái Âm|Tham Lang|Cự Môn|Liêm Trinh|Vũ Khúc|Phá Quân").split("|")


def test_the_two_dippers_are_groups_of_major_stars() -> None:
    south, north = some(*map(star, SOUTH)), some(*map(star, NORTH))
    # Another line of the book weighs a palace that holds one of each, or Tử Vi, who is of both.
    text = "Cung Tử Tức có Chính diệu {} Đẩu tinh tọa thủ như Thiên Phủ, Thiên Tướng thì đông vui."
    topic = Topic((), ("tu_tuc",))
    only_south = read_sentence(text.format("Nam"), topic)
    assert only_south.node == every(south, {"not": some(*map(star, [*NORTH, "Tử Vi"]))})
    assert only_south.rest == "thì đông vui."
    only_north = read_sentence(text.format("Bắc"), topic)
    assert only_north.node == every(north, {"not": some(*map(star, [*SOUTH, "Tử Vi"]))})
    assert cases("Chính diệu Nam Đẩu tinh đồng cung", "Tử Vi") == south
    for comma, joint in (("", ""), (",", " và")):
        pair = f"hai Chính diệu{comma} một là Nam Đẩu tinh{joint} một là Bắc Đẩu tinh"
        assert cases(f"Cung Tử Tức có {pair} tọa thủ đồng cung") == every(south, north)


@pytest.mark.parametrize("opening", ["Sinh ban ngày", "Sinh ban đêm", "Người sinh ban đêm"])
def test_day_or_night_stays_open_because_the_book_sets_no_hour(opening: str) -> None:
    """ "Sinh" alone is a star, so half of the phrase would rule out every other chart."""
    known = star("Thiên Hình")
    node = cases(f"{opening}, có Thiên Hình tọa thủ")
    assert node == every({"is": "unread", "text": opening, "why": "unread"}, known)


def test_a_line_that_only_announces_its_cases_reads_as_their_condition() -> None:
    text = "Cung Tử Tức có Tử tọa thủ (Tử là Nam Bắc Đẩu tinh){} phải phân định như sau"
    for joint in ("", ", vậy"):
        assert cases(text.format(joint), "Tử Vi") == star("Tử Vi")


def test_a_minor_star_that_sits_alone_has_no_major_star_beside_it() -> None:
    empty = {"is": "marker", "marker": "Vô chính diệu"}
    topic = Topic(("Thiên Khôi",), outline=True)
    assert read_whole("Đơn thủ tại Mão, Dậu", topic) == every(empty, branch("Mão", "Dậu"))
    topic = Topic(("Tử Vi",), outline=True)
    assert read_whole("Đơn thủ tại Ngọ", topic) == every({"is": "alone"}, branch("Ngọ"))


def test_the_rest_of_a_name_may_stand_in_brackets() -> None:
    topic = Topic(("Lưu Hà",), outline=True)
    assert read_whole("Kiếp (Sát) đồng cung", topic) == star("Kiếp Sát")
    # A bracket that makes no name with the word before it is a gloss.
    assert read_whole("Kiếp (Hình) đồng cung", topic) == star("Địa Kiếp")
