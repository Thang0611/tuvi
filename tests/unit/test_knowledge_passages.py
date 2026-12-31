"""Cutting a book into statements, on a made-up book. No sentence here is Tử Vi knowledge."""

import json
import tomllib
from pathlib import Path
from typing import Any

import pytest

from src.domain.knowledge.passages import Book, Line, cut, load, span

FIXTURES = Path(__file__).parents[1] / "fixtures" / "knowledge"
TEXT = (FIXTURES / "sach-gia.md").read_text(encoding="utf-8")
PROFILE = tomllib.loads((FIXTURES / "sach-gia.toml").read_text(encoding="utf-8"))


def star(name: str, at: str = "here", **more: Any) -> Any:
    return {"is": "star", "star": name, "at": at} | more


def every(*nodes: Any) -> Any:
    return {"all": list(nodes)}


TU, SEX = star("Tử Vi"), {"is": "sex", "sex": "female"}


def read(
    body: Any,
    *,
    style: str = "prose",
    profile: Any = None,
    plain: bool = False,
    heading: str = "1.1. Tử Vi",
    scope: Any = None,
) -> Any:
    """Reads one small chapter and returns its passages."""
    headers = [item["text"] for item in (profile or {}).get("skip", ())]
    text = "<!-- trang-pdf: 9 -->\n1. CHƯƠNG\n" + heading + "\n" + body + "\n2. HẾT"
    lines = load(text, headers)
    palaces = scope or (["menh", "than"] if style == "prose" else ["quan_loc"])
    section = {"from": "1. CHƯƠNG", "to": "2. HẾT", "scope": palaces, "here": palaces}
    book = Book(lines, profile or {})
    return book.read(section | {"style": style, "plain_headings": plain})[0]


def said(passages: Any) -> Any:
    return [(p.quote, p.when) for p in passages]


@pytest.fixture(scope="module")
def chapters() -> Any:
    book = Book(load(TEXT), PROFILE)
    return [book.read(section) for section in PROFILE["section"]]


def test_pages_follow_their_marks() -> None:
    lines = load("<!-- trang-pdf: 4 -->\nmột\n\n<!-- trang-pdf: 5 -->\nhai")
    assert lines == [Line(4, "một"), Line(5, "hai")]


def test_a_missing_title_is_an_error() -> None:
    with pytest.raises(ValueError, match="3. KHÔNG CÓ"):
        span(load(TEXT), "2. CUNG MỆNH", "3. KHÔNG CÓ")


def test_every_line_of_a_chapter_has_a_place(chapters: Any) -> None:
    lines = load(TEXT)
    for section, (passages, rest) in zip(PROFILE["section"], chapters, strict=True):
        first, last = span(lines, section["from"], section["to"])
        used = {i for p in passages for i in range(p.start, p.end)}
        assert used | set(rest) == set(range(first, last))
        assert not used & set(rest)
        assert set(rest.values()) <= {"đề mục", "đầu trang in lặp"}
    assert "đầu trang in lặp" in chapters[1][1].values()


def test_quotes_are_printed_words_in_one_piece(chapters: Any) -> None:
    lines = load(TEXT)
    for passages, _ in chapters:
        for p in passages:
            printed = " ".join(line.text for line in lines[p.start : p.end])
            assert p.quote in printed
            assert p.verse in printed


def test_a_sentence_with_its_own_condition_is_its_own_statement() -> None:
    first, second = read("- Tử đắc địa, rất vững. Tuổi Giáp, Kỷ có cách này lại càng vững.")
    level = {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Đắc"]}
    assert (first.quote, first.when) == ("Tử đắc địa, rất vững.", level)
    assert second.quote == "Tuổi Giáp, Kỷ có cách này lại càng vững."
    assert second.when == every(level, {"is": "stem", "in": ["Giáp", "Kỷ"]})


def test_what_one_meaning_waits_for_is_not_asked_of_the_next() -> None:
    first, second = read(
        "- Cung Mệnh có Tử tọa thủ, cần phải gặp Khoa đồng cung mới yên. "
        "Nếu gặp Kình đồng cung, lại hay lo."
    )
    seated, needed = star("Tử Vi"), {"is": "hoa", "hoa": "Khoa", "at": "here"}
    assert first.when == every(seated, needed)
    assert second.when == every(seated, star("Kình Dương"))


@pytest.mark.parametrize(
    "remark",
    [
        "Có cách này, nên yên tâm.",
        "Cung Mệnh có cách này, nên yên tâm.",
        "Tử ở đây ví như ngọn đèn.",
        # These open with words that are also star names.
        "Phúc thọ đều khá.",
        "Không những thế, lại còn khéo tay.",
        "Thí dụ: cung Mệnh có Cự tọa thủ thì khác.",
        "Người nào mà cung Mệnh có cách này cũng khéo tay.",
        # What a person has is not what the chart has.
        "Có tài tổ chức, nhiều sáng kiến.",
        "Có nhiều mưu trí và rất ưa máy móc.",
        "Nếu có quan chức, sau cũng thôi.",
        "Lại có bệnh vặt, thường mắc phải nợ nần.",
        "Tuổi thọ cũng dài.",
        # A group of people nothing is said about.
        "Còn tuổi Bính, Dần.",
    ],
)
def test_a_remark_stays_with_the_statement_before_it(remark: str) -> None:
    (only,) = read(f"- Tử đắc địa, rất vững. {remark}")
    assert only.quote == f"Tử đắc địa, rất vững. {remark}"


def test_a_later_sentence_replaces_what_it_says_again() -> None:
    first, second, third = read(
        "- Tử đắc địa Dần, Thân ứng hợp với tuổi Giáp. Tử đắc địa Tỵ, Hợi ứng hợp với tuổi Kỷ."
        " Nhưng nếu cung Mệnh có Cự tọa thủ, gặp Hình đồng cung, tất vất vả."
    )

    def case(places: Any, stem: Any) -> Any:
        return every(
            {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Đắc"]},
            {"is": "branch", "in": places},
            {"is": "stem", "in": [stem]},
        )

    assert first.when == case(["Dần", "Thân"], "Giáp")
    assert second.when == case(["Tỵ", "Hợi"], "Kỷ")
    # A sentence that seats a star in the palace again stands on its own.
    assert third.when == every(star("Cự Môn"), star("Thiên Hình"))


def test_a_star_named_again_keeps_the_relation_it_had() -> None:
    first, second = read(
        "- Tử đắc địa gặp Phủ, Tướng đắc địa hội hợp, nên yên."
        " Trong trường hợp này, nếu Phủ, Tướng cũng hãm địa, tất phải lo."
    )
    seated, far = first.when["all"]
    kept, changed = second.when["all"]
    assert kept == seated
    assert changed["agree"][0]["any"] == [
        {**leaf, "in": ["Hãm"]} for leaf in far["agree"][0]["any"]
    ]


def test_a_case_that_goes_on_keeps_its_condition_even_when_the_palace_is_named() -> None:
    first, second, third = read(
        "- Cung Mệnh an tại Ngọ có Tử tọa thủ, nên yên. Nhưng trong trường hợp này nếu cung Mệnh"
        " có thêm Kiếp tọa thủ, tất khó. Nhưng nếu trong cách này có Hình đồng cung, tất phải lo."
    )
    assert second.when == every(*first.when["all"], star("Địa Kiếp"))
    assert third.when == every(*first.when["all"], star("Thiên Hình"))


def test_a_star_that_moved_to_another_palace_starts_over() -> None:
    first, second = read(
        "- Nhật tọa thủ, nên khá giả. Nếu cung Mệnh an tại Sửu có Nhật tọa thủ tại Mùi xung"
        " chiếu, thật đẹp.",
        heading="1.1. Thái Dương",
    )
    assert first.when == star("Thái Dương")
    assert star("Thái Dương") not in second.when["all"]


def test_a_line_printed_under_the_wrong_parent_keeps_both_places() -> None:
    """Moving a line is an opinion about the layout, so the case where it matters stays open."""
    fix = {"under": "1.1.", "starts": "Đàn bà", "free": True, "why": "in nhầm chỗ"}
    found = read(
        "- Tuần, Triệt án ngữ:\n+ Đàn bà: khéo tay. Cung Quan Lộc an tại Dậu: ít việc.",
        style="outline",
        profile={"fix": [fix]},
    )
    place = {"is": "branch", "in": ["Dậu"]}
    void = {"any": [{"is": "marker", "marker": "Tuần"}, {"is": "marker", "marker": "Triệt"}]}

    def both(*own: Any) -> Any:
        places = [every(TU, *own), every(TU, void, *own)]
        return {"agree": places, "why": "typo", "text": "in nhầm chỗ"}

    assert [p.when for p in found] == [both(SEX), both(SEX, place)]
    assert [len(p.path) for p in found] == [2, 2]


def test_a_section_about_one_entry_of_the_book_is_about_either_star() -> None:
    pair = ["Tả Phù", "Hữu Bật"]
    found = read(
        "- Sáng sủa tốt đẹp: vui.\n- Tham đồng cung: vững.",
        style="outline",
        heading="1.1. Tả, Hữu",
        profile={"pairs": [pair]},
    )
    seated = {"any": [star(name) for name in pair]}
    met = every(*(star(name, "meet") for name in pair))
    either = {
        "any": [seated, {"agree": [met, seated], "why": "distance", "text": "Tả, Hữu"}],
    }
    light = {"is": "light", "stars": pair, "at": "here", "light": "bright"}
    assert [p.when for p in found] == [every(either, light), every(either, star("Tham Lang"))]


def test_a_new_sentence_that_is_half_read_does_not_borrow_a_condition() -> None:
    """Its unread words may seat another star, so the first condition could rule it out wrongly."""
    _, second = read(
        "- Cung Mệnh có Tử tọa thủ, nên yên. Vậy tuổi Đinh mà cung Mệnh an tại Tuất có xự tọa"
        " thủ, tất vững."
    )
    known = [part for part in second.when["all"] if part["is"] != "unread"]
    assert known == [{"is": "stem", "in": ["Đinh"]}, {"is": "branch", "in": ["Tuất"]}]


def test_a_star_that_guards_menh_again_starts_over() -> None:
    first, second = read(
        "- Cung Mệnh an tại Ngọ có Tử tọa thủ, nên yên. Nếu Tử đắc địa thủ Mệnh, tất vững."
    )
    assert second.when == {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Đắc"]}


def test_an_exception_to_the_first_sentence_keeps_its_condition() -> None:
    first, second = read(
        "- Cung Mệnh có Tử tọa thủ, nên khá giả. Đây, nếu gặp Hình đồng cung, tất khó."
    )
    assert first.when == TU
    assert second.when == every(TU, star("Thiên Hình"))


def test_a_sentence_about_two_palaces_is_judged_at_the_one_it_names_first() -> None:
    both = read("- Cung Mệnh có Tử tọa thủ, cung Thân có Cự tọa thủ, là quý.")[0]
    assert (both.when, both.scope) == (every(TU, star("Cự Môn", of="than")), ("menh",))
    body = read("- Cung Thân có Tử tọa thủ, là quý.")[0]
    assert (body.when, body.scope) == (TU, ("than",))
    assert read("- Cung Mệnh có Tử tọa thủ, là quý.")[0].scope == ()


VERSES = """☯ Phú giải
Đế tọa cao đường, vạn sự tòng dung
Cung Mệnh an tại Ngọ có Tử tọa thủ, gặp Kình,
Đà, Hỏa, Linh hội hợp, là người bền chí,
Tử, Sát đồng hành, chí tại viễn phương
Cung Mệnh có Tử, Sát tọa thủ đồng cung, là người ham đi xa. Đàn bà có cách này
rất tháo vát.
Tử, Cự song minh, ngôn hành
tương phối
Tử thủ Mệnh gặp Cự chiếu, nên nói được làm được."""


def test_old_verses_go_with_the_sentence_that_explains_them() -> None:
    passages = read(VERSES)
    assert [p.verse for p in passages] == [
        "Đế tọa cao đường, vạn sự tòng dung",
        "Tử, Sát đồng hành, chí tại viễn phương",
        "Tử, Sát đồng hành, chí tại viễn phương",
        "Tử, Cự song minh, ngôn hành tương phối",
    ]
    assert passages[0].quote.endswith("là người bền chí,")
    assert passages[2].when == every(TU, star("Thất Sát"), SEX)
    assert passages[3].when == every(TU, star("Cự Môn", "aspect"))


def test_a_verse_after_a_line_without_a_full_stop() -> None:
    passages = read(
        "☯ Phú giải\nTử cư Ngọ vị, vạn sự hanh thông\nCung Mệnh an tại Ngọ có Tử tọa thủ, là quý,"
        " hanh thông đến\ntột bực\nTử, Cự song minh phúc lai lâm\nCung Mệnh có Tử, Cự tọa thủ"
        " đồng cung, nên khá giả."
    )
    assert [p.verse for p in passages] == [
        "Tử cư Ngọ vị, vạn sự hanh thông",
        "Tử, Cự song minh phúc lai lâm",
    ]
    assert passages[0].quote.endswith("tột bực")


def test_a_full_name_in_the_verse_settles_a_short_one() -> None:
    body = "☯ Phú giải\nTử phùng {}, vạn sự tòng dung\nCung Mệnh có Tử tọa thủ gặp Lộc đồng cung, là quý."
    (settled,) = read(body.format("Lộc Tồn"))
    assert settled.when == every(TU, star("Lộc Tồn"))
    (still_open,) = read(body.format("Lộc diệu"))
    assert still_open.when["all"][1]["why"] == "star_name"
    # Under Tả Phù nothing but the verse tells who "Tướng" is.
    body = "☯ Phú giải\nHữu Bật, Thiên Tướng, an nhàn\nCung Mệnh có Hữu, Tướng tọa thủ, là quý."
    (settled,) = read(body, heading="1.1. Tả Phù")
    assert settled.when["agree"][1] == every(star("Hữu Bật"), star("Thiên Tướng"))


def test_same_as_above_takes_the_condition_of_the_passage_before() -> None:
    first, second = read(
        "- Cung Mệnh an tại Ngọ có Tử tọa thủ, là quý.\n"
        "- Cũng như trên, nhưng nếu gặp Hình đồng cung, tất khó."
    )
    assert second.when == every(*first.when["all"], star("Thiên Hình"))


def test_a_full_name_in_the_verse_outweighs_the_neighbours_of_a_short_one() -> None:
    """Beside a major star "Tướng" reads as Thiên Tướng, unless the verse says who it is."""
    told = "Cung Mệnh có Cơ, Lương tọa thủ đồng cung, gặp Tướng xung chiếu, tất vững."
    for verse, name in (
        ("Cơ, Lương, Tướng Quân xung, vững như núi", "Tướng Quân"),
        ("Cơ, Lương, Tướng xung, vững như núi", "Thiên Tướng"),
        # A verse with both does not tell which one the sentence means.
        ("Cơ, Lương, Tướng, Tướng Quân xung, vững như núi", "Thiên Tướng"),
    ):
        (passage,) = read(f"☯ Phú giải\n{verse}\n{told}", heading="1.1. Thiên Cơ")
        assert passage.when["all"][-1] == star(name, "opposite"), verse


def test_a_verse_that_prints_another_place_leaves_both_open() -> None:
    body = "☯ Phú giải\nTử cư Tý vị, minh đường\nCung Mệnh an tại Tỵ có Tử tọa thủ, là quý."
    place = read(body)[0].when["all"][0]
    assert place["why"] == "typo"
    assert [option["in"] for option in place["agree"]] == [["Tỵ"], ["Tý"]]


def test_a_long_heading_takes_one_line_more_and_not_the_text() -> None:
    passages = read(
        "Tả, Hữu\nNên làm nghề dạy học.",
        style="outline",
        heading="1.27. Cơ, Nguyệt đồng cung gặp Xương, Khúc,",
    )
    assert [p.quote for p in passages] == ["Nên làm nghề dạy học."]
    assert passages[0].path[-1].endswith("Xương, Khúc, Tả, Hữu")
    passages = read("hội hợp\nCông danh sớm.", style="outline", heading="1.8. Xương, Khúc")
    assert [(p.quote, p.path[-1]) for p in passages] == [
        ("Công danh sớm.", "1.8. Xương, Khúc hội hợp")
    ]


def test_a_plus_line_has_no_lines_below_it() -> None:
    """Only a "-" line can be the parent of others, so a bare "+" line is a statement."""
    passages = read(
        "☯ Đại cương\n- Cung Mệnh có Tử tọa thủ, thích việc chung.\n"
        "+ Tử miếu địa, ứng hợp với Dương nam.\n"
        "+ Người sinh ở phương Đông mà cung Mệnh có Tử tọa\nthủ, cũng được việc.\n"
        "+ Tử hãm địa, hay ngại."
    )
    assert [p.quote[:22] for p in passages] == [
        "Cung Mệnh có Tử tọa th",
        "Tử miếu địa, ứng hợp v",
        "Người sinh ở phương Đô",
        "Tử hãm địa, hay ngại.",
    ]


def test_outline_lines_take_the_condition_of_their_heading() -> None:
    found = read(
        "- Đơn thủ tại Tý: rất tốt. Đàn bà có cách này lại càng tốt.\n"
        "- Phủ đồng cung: vừa phải.\n"
        "- Tuần, Triệt án ngữ:\n+ Tại Ngọ: chậm.\n- Bình thường thì yên ổn.",
        style="outline",
    )
    alone = every(TU, {"is": "alone"}, {"is": "branch", "in": ["Tý"]})
    void = {"any": [{"is": "marker", "marker": "Tuần"}, {"is": "marker", "marker": "Triệt"}]}
    assert said(found) == [
        ("Đơn thủ tại Tý: rất tốt.", alone),
        ("Đàn bà có cách này lại càng tốt.", every(*alone["all"], SEX)),
        ("Phủ đồng cung: vừa phải.", every(TU, star("Thiên Phủ"))),
        ("Tại Ngọ: chậm.", every(TU, void, {"is": "branch", "in": ["Ngọ"]})),
        ("Bình thường thì yên ổn.", TU),
    ]


def test_text_without_a_chart_condition_is_kept_as_background(chapters: Any) -> None:
    first = chapters[0][0][0]
    assert first.quote == "Đọc quan hệ này trước khi đọc các sao."
    assert first.when is None


def test_menh_and_cuc_relations_are_read(chapters: Any) -> None:
    found = {p.when["in"][0] for p in chapters[0][0] if p.when}
    assert found == {
        "Mệnh sinh Cục",
        "Cục sinh Mệnh",
        "Mệnh khắc Cục",
        "Cục khắc Mệnh",
        "Mệnh Cục bình hòa",
    }


def test_a_corrected_misprint_never_changes_the_quote() -> None:
    profile = {"typo": [{"find": ["Tử đắc đại"], "put": "Tử đắc địa"}]}
    (only,) = read("- Tử đắc đại, rất vững.", profile=profile)
    assert only.quote == "Tử đắc đại, rất vững."
    assert only.when == {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Đắc"]}
    assert only.notes == ["Tử đắc đại → Tử đắc địa"]


def test_a_manual_condition_carries_its_reason() -> None:
    fix = {"under": "1.1.", "starts": "Tử hỏng chữ", "why": "in thiếu", "read": "Tử hãm địa"}
    (only,) = read("- Tử hỏng chữ, hay lo.", profile={"fix": [fix]})
    assert only.when["in"] == ["Hãm"]
    assert only.notes == ["in thiếu"]
    given = fix | {"when": '{"is": "sex", "sex": "female"}'}
    del given["read"]
    assert read("- Tử hỏng chữ, hay lo.", profile={"fix": [given]})[0].when == SEX
    later = read(
        "- Tử đắc địa, rất vững. Nếu Tử hỏng chữ, hay lo.",
        profile={"fix": [fix | {"starts": "Nếu Tử hỏng chữ", "read": "Nếu Tử hãm địa"}]},
    )[1]
    assert (later.when["in"], later.notes) == (["Hãm"], ["in thiếu"])


def test_a_row_of_a_table_only_names_the_case_of_the_lines_under_it() -> None:
    row = {"under": "1.1.", "starts": "Đàn bà", "why": "cột phải", "when": json.dumps(SEX)}
    text = "- Đàn bà\n+ Tại Tý: vững.\n+ Tại Ngọ: nhanh."
    first, *lines = read(text, style="outline", profile={"fix": [row]})
    assert first.quote == "Đàn bà"
    # Such a row says nothing about anybody, so it is no statement.
    assert read(text, style="outline", profile={"fix": [row | {"case": True}]}) == lines
    assert [line.when["all"][1:] for line in lines] == [
        [SEX, {"is": "branch", "in": [name]}] for name in ("Tý", "Ngọ")
    ]


def test_page_headers_are_cut_from_the_end_of_a_quote() -> None:
    profile = {"skip": [{"text": "ĐẦU TRANG CỦA SÁCH", "why": "đầu trang in lặp"}]}
    (only,) = read("- Tử đắc địa, rất vững. ĐẦU TRANG CỦA\nSÁCH", profile=profile)
    assert only.quote == "Tử đắc địa, rất vững."
    (only,) = read("- Tử đắc địa, rất\nĐẦU TRANG CỦA SÁCH\nvững.", profile=profile)
    assert only.quote == "Tử đắc địa, rất vững."


def test_a_line_can_hold_two_plus_items() -> None:
    lines = load("<!-- trang-pdf: 1 -->\n1. A\n+ Tại Tý: một. + Tại Ngọ: hai.")
    blocks, _ = cut(lines, 0, 2)
    assert [block.text for block in blocks[1:]] == ["+ Tại Tý: một.", "+ Tại Ngọ: hai."]


def test_statements_that_name_more_conditions_are_marked() -> None:
    plain, more = read("- Tử đắc địa, rất vững.\n- Tử hãm địa, yếu, nhưng gặp Khoa lại khá.")
    assert (plain.nested, more.nested) == (False, True)


# --- Forms that came with the other nine palaces


def place(*names: str) -> Any:
    return {"is": "branch", "in": list(names)}


ALONE = {"is": "alone"}


@pytest.mark.parametrize("printed", ["1.2.Thiên Tướng", "1.2 . Thiên Tướng", "1.2 Thiên Tướng"])
def test_a_heading_set_too_tight_or_too_loose_is_still_a_heading(printed: str) -> None:
    """Read as text it would hand its lines to the star above, and match the wrong charts."""
    first, second = read(
        f"- Đơn thủ tại Ngọ: nhanh.\n{printed}\n- Đơn thủ tại Mão: chậm.", style="outline"
    )
    assert first.when == every(TU, ALONE, place("Ngọ"))
    assert second.when == every(star("Thiên Tướng"), ALONE, place("Mão"))
    assert second.path[-1] == printed


def test_a_number_that_opens_a_line_of_text_is_no_heading() -> None:
    (only,) = read("- Đơn thủ tại Ngọ: nhanh gấp\n2.5 lần người khác.", style="outline")
    assert only.quote == "Đơn thủ tại Ngọ: nhanh gấp 2.5 lần người khác."


@pytest.mark.parametrize(
    "heading", ["1.1. Tiên quyết", "1.1. Kết hợp nhận định", "1.1. Ảnh hưởng của Nhật"]
)
def test_a_heading_in_everyday_words_puts_no_condition(heading: str) -> None:
    text, line = read(
        "Phải xem trước khi đọc.\n- Phá đồng cung: vững.", style="outline", heading=heading
    )
    assert (text.quote, text.when) == ("Phải xem trước khi đọc.", None)
    assert line.when == star("Phá Quân")


@pytest.mark.parametrize("heading", ["1.1. Xự Môn", "1.1. Xự", "1.1. Những trường hợp có Triệt"])
def test_a_heading_that_may_put_a_condition_is_not_taken_for_a_title(heading: str) -> None:
    (only,) = read("- Đơn thủ tại Ngọ: nhanh.", style="outline", heading=heading)
    assert only.when["all"][0]["is"] == "unread"


def test_a_heading_that_stops_in_the_middle_takes_the_next_line() -> None:
    (only,) = read(
        "Nhật Nguyệt giáp\nCó đôi.", style="outline", heading="1.1. Thai đồng cung và có"
    )
    assert (only.quote, only.path[-1]) == ("Có đôi.", "1.1. Thai đồng cung và có Nhật Nguyệt giáp")


def test_a_star_line_goes_below_the_plus_line_above_it() -> None:
    found = read(
        "- Đơn thủ tại Ngọ:\n+ Có Kình đồng cung: chậm.\n+ Có Hình đồng cung phải phân định như"
        " sau:\n* Đàn bà: vững.\n* Đàn ông: vừa.\n+ Có Riêu đồng cung: vui.",
        style="outline",
    )
    seat = (TU, ALONE, place("Ngọ"))
    assert [p.when for p in found] == [
        every(*seat, star("Kình Dương")),
        every(*seat, star("Thiên Hình"), SEX),
        every(*seat, star("Thiên Hình"), {"is": "sex", "sex": "male"}),
        every(*seat, star("Thiên Riêu")),
    ]
    assert [len(p.path) for p in found] == [3, 4, 4, 3]


def test_a_line_no_chart_can_place_under_the_one_above_stands_beside_it() -> None:
    first, second, third = read(
        "- Đơn thủ tại Ngọ:\n+ Đàn bà: vững.\n+ Phủ đồng cung:\n* Đàn bà: vui.\n+ Kình đồng cung: êm.",
        style="outline",
    )
    assert first.when == every(TU, ALONE, place("Ngọ"), SEX)
    assert second.when == every(TU, star("Thiên Phủ"), SEX)
    assert [len(p.path) for p in (first, second, third)] == [3, 3, 3]
    assert "không lá số nào" in second.notes[0]
    # The next line says nothing against the place it is printed in.
    assert third.when == every(TU, ALONE, place("Ngọ"), star("Kình Dương"))


def test_a_line_that_sends_the_reader_elsewhere_says_nothing_itself() -> None:
    pointer = (
        "Coi Thiên Đồng (Tử đồng cung tại Tý; Tử đồng cung tại Ngọ) – Thái Dương (Cự đồng cung)."
    )
    first, second = read(f"- Đơn thủ: vững.\n- {pointer}", style="outline")
    assert (second.quote, second.when) == (pointer, None)
    # "Take A for B" is a rule and no reference.
    (rule,) = read("- Coi Chính diệu xung chiếu như Chính diệu tọa thủ.", style="outline")
    assert rule.when is not None


def test_a_section_about_the_whole_chart_seats_no_star_in_the_palace() -> None:
    found = read(
        "1.1.1. Nhật tọa thủ Dần, Mão. Nguyệt tọa thủ Tuất,\nHợi\n"
        "Trong trường hợp này, sao nào không gặp Tuần hay Triệt án ngữ, được coi là sáng sủa.\n"
        "- Nhật sáng sủa, Nguyệt mờ ám: vui.\n- Nhật, Nguyệt cùng sáng sủa\n+ Sinh ban ngày: êm.\n"
        "1.1.2. Nhật, Nguyệt tọa thủ đồng cung tại Sửu, Mùi\n- Gặp Tuần hay Triệt án ngữ: chậm.\n"
        "1.2. Thái Dương\n- Sáng sủa tốt đẹp: vững.",
        style="outline",
        heading="1.1. Ảnh hưởng của Nhật, Nguyệt tại các vị trí trên bản đồ 12 cung",
    )

    def sits(name: str, *names: str) -> Any:
        return {"is": "sits", "star": name, "in": list(names)}

    apart = [sits("Thái Dương", "Dần", "Mão"), sits("Thái Âm", "Tuất", "Hợi")]
    joint = {
        "any": [every(sits("Thái Dương", name), sits("Thái Âm", name)) for name in ("Sửu", "Mùi")]
    }
    # The section says itself what bright means there, so the table of the engine must not.
    assert [[part for part in p.when["all"] if part.get("is") != "unread"] for p in found[:-1]] == [
        apart,
        apart,
        apart,
        [joint],
    ]
    assert all(any(x.get("is") == "unread" for x in p.when["all"]) for p in found[:-1])
    assert found[-1].when["all"][0] == star("Thái Dương")


def test_a_word_that_opens_a_sentence_with_a_capital_is_not_a_star() -> None:
    lines = (
        "Sinh hai con, sau vui.",
        "Sinh nhiều, sau vui.",
        "Không được thong thả buổi đầu.",
        "Bệnh ở hạ bộ, sau khỏi.",
        "Bệnh ngoài da.",
        "Bệnh tật hay kéo dài.",
        "Tuyệt tự.",
        "Giải trừ phiền muộn.",
        "Cơ Nghiệp bền vững. Rất vui.",
        "Thần thánh phù trợ.",
    )
    for line in lines:
        (told,) = read(f"- {line}", style="outline")
        assert (told.when, told.nested) == (TU, False), line
    # The stars of the same names still read as stars.
    (told,) = read("- Sinh, Bệnh đồng cung: vui.", style="outline")
    assert told.when != TU


def test_women_of_the_family_are_not_the_person_of_the_chart() -> None:
    lines = "- Phủ đồng cung: vui. Đàn bà con gái trong họ vất vả.\n- Đàn bà con gái bận rộn."
    kin = read(lines, style="outline", scope=["phuc_duc"])
    assert [p.when for p in kin] == [every(TU, star("Thiên Phủ")), TU]
    # The chapter of Mệnh speaks about the person.
    person = read("Tử tọa thủ thì vui. Đàn bà con gái có cách này thì êm.")
    assert person[1].when == every(SEX, TU) or person[1].when == every(TU, SEX)


def test_a_statement_for_both_sexes_asks_for_neither() -> None:
    lines = (
        "Phủ đồng cung: đàn ông vui, đàn bà êm.",
        "Phủ đồng cung: vững. Đàn ông nhờ vợ mà vui còn đàn bà nhờ chồng mà êm.",
    )
    for line in lines:
        (told,) = read(f"- {line}", style="outline")
        assert told.when == every(TU, star("Thiên Phủ")), line
    (told,) = read("- Đàn ông vui, đàn bà êm.", style="outline")
    assert told.when == TU
    (told,) = read("- Phủ đồng cung: đàn bà êm.", style="outline")
    assert told.when == every(TU, star("Thiên Phủ"), SEX)


def test_branches_with_full_stops_between_them_are_one_list() -> None:
    (told,) = read("- Đơn thủ tại Tý. Ngọ. Dần: vui. Rất êm.", style="outline")
    assert told.when == every(TU, ALONE, place("Tý", "Ngọ", "Dần"))
    assert told.quote == "Đơn thủ tại Tý. Ngọ. Dần: vui. Rất êm."


def test_a_full_stop_after_a_heading_says_nothing() -> None:
    (told,) = read("- Vui.", style="outline", heading="1.1. Tử, Phủ đồng cung Dần, Thân.")
    assert told.when == every(TU, star("Thiên Phủ"), place("Dần", "Thân"))
