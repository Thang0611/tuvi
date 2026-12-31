"""Building and refusing knowledge packs, on a made-up book."""

import copy
import json
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from src.domain.knowledge.build import build
from src.domain.knowledge.pack import CHECKER, unit_id, verify

FIXTURES = Path(__file__).parents[1] / "fixtures" / "knowledge"
TEXT = (FIXTURES / "sach-gia.md").read_text(encoding="utf-8")
Pack = dict[str, Any]
Change = Callable[[Pack], str]
PROFILE = tomllib.loads((FIXTURES / "sach-gia.toml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def built() -> Any:
    return build(TEXT, PROFILE)


@pytest.fixture
def pack(built: Pack) -> Any:
    return copy.deepcopy(built)


def small(
    body: Any, *, style: str = "outline", heading: str = "1.1. Thái Dương", **profile: Any
) -> Any:
    palaces = ["quan_loc"] if style == "outline" else ["menh", "than"]
    section = {"from": "1. CHƯƠNG", "to": "2. HẾT", "scope": palaces, "here": palaces}
    text = f"<!-- trang-pdf: 9 -->\n1. CHƯƠNG\n{heading}\n{body}\n2. HẾT"
    source = {key: value for key, value in PROFILE["source"].items() if key != "relations"}
    base = PROFILE | {"source": source, "section": [section | {"style": style}]}
    return build(text, base | profile)


def by_start(pack: Pack, start: str) -> Any:
    (unit,) = [unit for unit in pack["units"] if unit["quote"].startswith(start)]
    return unit


def test_a_built_pack_passes_its_own_check(built: Pack) -> None:
    assert verify(built) == []
    assert built["checker"] == CHECKER
    # The pack survives the trip through a file.
    assert verify(json.loads(json.dumps(built, ensure_ascii=False))) == []


def test_palaces_are_joined_only_where_the_book_says_so(pack: Pack) -> None:
    (relation,) = pack["source"]["relations"]
    assert relation["palace"] == "quan_loc" and relation["with"] == ["menh"]
    for change in (
        {"quote": "Muốn nói về công việc phải xem cả cung Thân"},
        {"page": 3},
    ):
        pack["source"]["relations"] = [relation | change]
        assert verify(pack) == ["source.relations.0"]
    wrong: tuple[dict[str, Any], ...] = (
        {"with": []},
        {"with": ["quan_loc"]},
        {"with": ["cung la"]},
        {"palace": "cung la"},
        {"quote": " "},
        {"page": "5"},
        {"why": "thêm"},
    )
    for change in wrong:
        pack["source"]["relations"] = [relation | change]
        assert verify(pack) == ["source.relations"]


def test_every_printed_line_is_accounted_for(built: Pack) -> None:
    uses = [line["use"] for line in built["lines"]]
    assert set(uses) == {"unit", "đề mục", "đầu trang in lặp"}
    covered = {i for unit in built["units"] for i in range(*unit["lines"])}
    assert {i for i, use in enumerate(uses) if use == "unit"} == covered - {
        i for i, use in enumerate(uses) if use == "đầu trang in lặp"
    }


def test_units_say_where_they_were_printed(built: Pack) -> None:
    unit = by_start(built, "Tử thủ Mệnh tại Tỵ")
    assert unit["pages"] == [4, 4]
    assert unit["verse"] == "Tử, Sát đồng hành, chí tại viễn phương"
    assert unit["path"] == [
        "2.2. Các sao tọa thủ tại cung Mệnh và cung Thân",
        "2.2.1. Tử Vi",
        "☯ Phú giải",
    ]


def test_the_three_kinds_of_knowledge_share_one_shape(built: Pack) -> None:
    kinds = {unit["kind"] for unit in built["units"]}
    assert kinds <= {"luat", "ban_cau_truc", "doan_van"}
    background = by_start(built, "Đọc quan hệ này")
    assert (background["kind"], background["layer"], background["when"]) == (
        "doan_van",
        "nen",
        None,
    )
    half = small("- Đơn thủ tại Tý mà sinh ban đêm: rất tốt.")["units"][0]
    assert half["kind"] == "ban_cau_truc"
    assert by_start(built, "Phủ đồng cung")["layer"] == "khung"
    assert by_start(built, "Tuổi Giáp, Kỷ có cách này")["layer"] == "rieng"


def test_heavy_words_are_marked(built: Pack) -> None:
    assert "cai_chet" in by_start(built, "Cự hãm địa")["care"]
    assert by_start(built, "Phủ đồng cung")["care"] == []


def test_a_sentence_printed_twice_is_kept_once() -> None:
    pack = small("- Đơn thủ tại Ngọ: nhanh.\n- Cự đồng cung: vừa.\n- Đơn thủ tại Ngọ: nhanh.")
    assert [unit["quote"] for unit in pack["units"]] == [
        "Đơn thủ tại Ngọ: nhanh.",
        "Cự đồng cung: vừa.",
    ]
    assert [line["use"] for line in pack["lines"]] == [
        "đề mục",
        "đề mục",
        "unit",
        "unit",
        "lặp lại câu đã có",
    ]
    assert verify(pack) == []


def test_the_content_decides_the_id(built: Pack) -> None:
    assert build(TEXT, PROFILE) == built
    changed = build(TEXT.replace("hay hỏi cho ra lẽ", "hay hỏi cho rõ"), PROFILE)
    before, after = ({unit["id"] for unit in pack["units"]} for pack in (built, changed))
    assert len(before - after) == len(after - before) == 1


def test_a_place_claimed_twice_stays_open_when_its_look_alike_is_free(built: Pack) -> None:
    for start in ("Đơn thủ tại Tý: việc về đêm", "Đơn thủ tại Tý, Tuất, Hợi"):
        unit = by_start(built, start)
        (place,) = [part for part in unit["when"]["all"] if "agree" in part]
        assert place["why"] == "typo"
        assert unit["problems"] == []
        assert any("Tý" in note and "Tỵ" in note for note in unit["notes"])


def test_two_cases_that_overlap_for_no_known_reason_are_set_aside() -> None:
    pack = small("- Đơn thủ tại Ngọ: nhanh.\n- Đơn thủ tại Ngọ, Hợi: chậm.\n- Cự đồng cung: vừa.")
    assert [unit["problems"] for unit in pack["units"]] == [["overlap"], ["overlap"], []]


def test_running_text_may_repeat_a_general_case() -> None:
    pack = small(
        "- Cung Mệnh có Nhật tọa thủ, là người cởi mở.\n- Nhật miếu địa, rất tốt.",
        style="prose",
    )
    assert [unit["problems"] for unit in pack["units"]] == [[], []]


def test_a_misspelled_branch_is_settled_by_the_lines_next_to_it() -> None:
    body = "- Đơn thủ tại Thìn: chậm.\n- Đơn thủ tại Dần, Thần: nhanh."
    pack = small(body, heading="1.1. Tham Lang")
    places = [part for part in pack["units"][1]["when"]["all"] if part["is"] == "branch"]
    assert [part["in"] for part in places] == [["Dần", "Thân"]]
    assert any("Dần, Thân" in note for note in pack["units"][1]["notes"])


def test_a_condition_no_chart_can_meet_is_set_aside() -> None:
    pack = small(
        "- Cung Mệnh an tại Dần, có Cự, Cơ tọa thủ đồng cung, là người khéo.",
        style="prose",
        heading="1.1. Cự Môn",
    )
    assert pack["units"][0]["problems"] == ["impossible"]


def test_a_list_no_chart_can_hold_whole_means_any_of_its_stars() -> None:
    body = "- Cự, Lương, Tham sáng sủa tốt đẹp: khéo.\n- Xương, Khúc tọa thủ: êm."
    impossible, possible = small(body, heading="1.1. Kình Dương")["units"]
    (_, stars) = impossible["when"]["all"]
    assert [leaf["stars"] for leaf in stars["any"]] == [["Cự Môn"], ["Thiên Lương"], ["Tham Lang"]]
    assert ["Cự, Lương, Tham" in note for note in impossible["notes"]] == [True]
    # A list that fits in one palace keeps both readings.
    assert possible["when"]["all"][1]["why"] == "partial"
    assert possible["notes"] == []


def test_a_rule_for_placing_stars_is_not_a_reading() -> None:
    pack = small("- Bắt đầu từ cung Dần, kể là tháng giêng, đếm theo chiều thuận đến tháng sinh.")
    assert pack["units"][0]["problems"] == ["casting"]


def test_a_sentence_that_only_names_a_pattern_is_not_a_reading() -> None:
    pack = small(
        "- Cung Mệnh có Phá tọa thủ gọi là Mệnh của Phá.\n"
        "- Cung Mệnh có Tử tọa thủ, Tử là Đế tinh nên gọi tắt là Đế.\n"
        "- Cung Mệnh có Tham tọa thủ: kiếm tiền nhanh nhưng hao tán chóng, gọi là hoạnh phát.\n"
        "- Cung Mệnh có Nhật tọa thủ gọi là Lôi môn. Có cách này là người vinh hiển.",
        style="prose",
        heading="1.1. Kình Dương",
    )
    # What such a pattern does to anybody stands in the last two alone.
    assert [unit["problems"] for unit in pack["units"]] == [["naming"], ["naming"], [], []]


def test_a_correction_that_matches_nothing_is_an_error() -> None:
    fix = {"under": "1.1.", "starts": "Không có câu này", "read": "x", "why": "y"}
    with pytest.raises(ValueError, match="Không có câu này"):
        small("- Đơn thủ tại Ngọ: nhanh.", fix=[fix])


def broken(change: Change) -> Any:
    """Applies one change to a pack and to nothing else."""
    return pytest.param(change, id=change.__name__)


def wrong_format(pack: Pack) -> str:
    pack["format"] = 99
    return "format"


def an_unknown_part(pack: Pack) -> str:
    pack["extra"] = 1
    return "shape"


def a_missing_line(pack: Pack) -> str:
    del pack["lines"][by_start(pack, "Phủ đồng cung")["lines"][0]]
    return "units."


def a_line_without_a_place(pack: Pack) -> str:
    pack["lines"][-1]["use"] = ""
    return "lines."


def a_forgotten_statement(pack: Pack) -> str:
    pack["units"].remove(by_start(pack, "Phủ đồng cung"))
    return "use"


def a_dropped_sentence(pack: Pack) -> str:
    # Its line still belongs to the sentence printed next to it.
    pack["units"].remove(by_start(pack, "Tuổi Giáp, Kỷ có cách này"))
    return "words"


def a_statement_filed_as_a_heading(pack: Pack) -> str:
    unit = by_start(pack, "Phủ đồng cung")
    pack["units"].remove(unit)
    for line in pack["lines"][slice(*unit["lines"])]:
        line["use"] = "đề mục"
    return "heading"


def a_changed_word(pack: Pack) -> str:
    unit = by_start(pack, "Phủ đồng cung")
    unit["quote"] = unit["quote"].replace("bền", "nhàn")
    unit["id"] = unit_id(pack["source"]["id"], unit)
    return "quote"


def a_wrong_page(pack: Pack) -> str:
    by_start(pack, "Phủ đồng cung")["pages"] = [4, 4]
    return "pages"


def an_unknown_star(pack: Pack) -> str:
    unit = by_start(pack, "Phủ đồng cung")
    unit["when"]["all"][1]["star"] = "Sao Lạ"
    unit["id"] = unit_id(pack["source"]["id"], unit)
    return "when"


def an_unknown_palace(pack: Pack) -> str:
    by_start(pack, "Phủ đồng cung")["scope"] = ["cung_la"]
    return "scope"


def the_same_statement_twice(pack: Pack) -> str:
    pack["units"].append(copy.deepcopy(pack["units"][0]))
    return "duplicate"


def an_id_that_does_not_fit(pack: Pack) -> str:
    pack["units"][0]["id"] = "0" * 20
    return "id"


def a_hidden_problem(pack: Pack) -> str:
    unit = by_start(pack, "Phủ đồng cung")
    # Tử Vi and Thiên Phủ share a palace only at Dần and Thân.
    unit["when"]["all"].append({"is": "branch", "in": ["Tý"]})
    unit["id"] = unit_id(pack["source"]["id"], unit)
    return "problems"


def a_softer_kind(pack: Pack) -> str:
    pack["units"][0]["kind"] = "luat"
    return "kind"


def no_rights(pack: Pack) -> str:
    pack["source"]["rights"] = " "
    return "source.rights"


def an_unknown_option(pack: Pack) -> str:
    pack["source"]["options"]["tu_hoa"] = ["khac"]
    return "source.options"


def an_option_left_out(pack: Pack) -> str:
    del pack["source"]["options"]["hoa_linh"]
    return "source.options"


def a_difference_without_a_reason(pack: Pack) -> str:
    del pack["source"]["differences"][0]["why"]
    return "source.differences"


def an_expert_label(pack: Pack) -> str:
    # Only the owner's command on the server may write that status.
    pack["units"][0]["expert"] = "da_xac_minh"
    return "shape"


@pytest.mark.parametrize(
    "change",
    [
        broken(item)
        for item in (
            wrong_format,
            an_unknown_part,
            a_missing_line,
            a_line_without_a_place,
            a_forgotten_statement,
            a_dropped_sentence,
            a_statement_filed_as_a_heading,
            a_changed_word,
            a_wrong_page,
            an_unknown_star,
            an_unknown_palace,
            the_same_statement_twice,
            an_id_that_does_not_fit,
            a_hidden_problem,
            a_softer_kind,
            no_rights,
            an_unknown_option,
            an_option_left_out,
            a_difference_without_a_reason,
            an_expert_label,
        )
    ],
)
def test_a_pack_with_a_fault_is_refused(pack: Pack, change: Change) -> None:
    expected = change(pack)
    problems = verify(pack)
    assert any(expected in problem for problem in problems), problems


@pytest.mark.parametrize("junk", [None, [], "x", {}, {"format": 1}, {"format": 1, "units": 5}])
def test_junk_is_refused_without_an_exception(junk: Any) -> None:
    assert verify(junk)
