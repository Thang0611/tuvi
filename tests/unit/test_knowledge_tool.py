"""The command line tool: finding benchmark passages in a pack and scoring, on made-up answers."""

import json
import tomllib
from pathlib import Path
from typing import Any

import pytest

from src.domain.knowledge.build import build
from src.domain.knowledge.evidence import implies
from src.domain.knowledge.pack import verify
from tools.knowledge import Labels, agreement, disputed, judge, locate, main, read_labels, score

FIXTURES = Path(__file__).parents[1] / "fixtures" / "knowledge"
TASK = {
    "charts": [{"id": "A"}, {"id": "B"}],
    "passages": [{"n": 1}, {"n": 2}, {"n": 3}],
}


def labels(*rows: str) -> Labels:
    """One word per passage and chart: d = đúng, s = sai, k = không rõ, x = không điều kiện."""
    words = {"d": "dung", "s": "sai", "k": "khong_ro", "x": "khong_dieu_kien"}
    return {
        (chart, n): words[letter]
        for chart, row in zip("AB", rows, strict=True)
        for n, letter in enumerate(row, 1)
    }


def test_what_a_reader_leaves_out_is_a_no() -> None:
    doc = {
        "khong_co_dieu_kien": [3],
        "la_so": {"A": {"dung": [1], "khong_ro": {"2": "vì sao"}}, "B": {"dung": []}},
    }
    assert read_labels(doc, TASK) == labels("dkx", "ssx")


@pytest.mark.parametrize(
    "doc",
    [
        {"khong_co_dieu_kien": [], "la_so": {"A": {"dung": []}}},  # one chart is missing
        {"khong_co_dieu_kien": [9], "la_so": {"A": {"dung": []}, "B": {"dung": []}}},
        {"khong_co_dieu_kien": [], "la_so": {"A": {"dung": [4]}, "B": {"dung": []}}},
        {
            "khong_co_dieu_kien": [],
            "la_so": {"A": {"dung": [1], "khong_ro": {"1": "hai nhãn"}}, "B": {"dung": []}},
        },
    ],
)
def test_an_incomplete_answer_is_refused(doc: Any) -> None:
    with pytest.raises(ValueError):
        read_labels(doc, TASK)


def test_scores_are_counted_by_hand() -> None:
    truth = labels("dds", "skx")
    judged = {
        ("A", 1): "match", ("A", 2): "not_match", ("A", 3): "match",
        ("B", 1): "not_match", ("B", 2): "match", ("B", 3): "unknown",
    }  # fmt: skip
    result = score(judged, truth)
    # Three matches, one of them on a passage the readers call wrong for the chart.
    assert (result["match"], result["match_sai"]) == (3, 1)
    assert (result["dung"], result["dung_match"], result["dung_not_match"]) == (2, 1, 1)
    assert result["table"]["khong_ro"] == {"match": 1, "not_match": 0, "unknown": 0}
    with pytest.raises(ValueError):
        score(judged, {("A", 1): "dung"})


def test_agreement_corrects_for_chance() -> None:
    first, second = labels("dss", "sss"), labels("dds", "sss")
    result = agreement(first, second)
    assert (result["cells"], result["same"]) == (6, 5)
    # By hand: chance = 1/6 * 2/6 + 5/6 * 4/6 = 22/36, kappa = (30/36 - 22/36) / (14/36).
    assert result["kappa"] == pytest.approx(8 / 14, abs=1e-3)
    assert disputed(first, second) == [("A", 2)]


def pack(tmp_path: Path) -> dict[str, Any]:
    out = tmp_path / "goi.json"
    assert main(["build", str(FIXTURES / "sach-gia.toml"), str(out)]) == 0
    built: dict[str, Any] = json.loads(out.read_text(encoding="utf-8"))
    return built


def test_a_pack_is_built_and_checked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    built = pack(tmp_path)
    source = tomllib.loads((FIXTURES / "sach-gia.toml").read_text(encoding="utf-8"))["source"]
    assert built["source"]["id"] == source["id"]
    path = tmp_path / "goi.json"
    assert main(["check", str(path)]) == 0
    built["units"][0]["quote"] = "câu không có trong sách"
    path.write_text(json.dumps(built, ensure_ascii=False), encoding="utf-8")
    assert main(["check", str(path)]) == 1
    assert "units.0.quote" in capsys.readouterr().out


def test_an_existing_pack_is_not_overwritten(tmp_path: Path) -> None:
    pack(tmp_path)
    with pytest.raises(FileExistsError):
        main(["build", str(FIXTURES / "sach-gia.toml"), str(tmp_path / "goi.json")])


def test_a_passage_finds_its_first_statement(tmp_path: Path) -> None:
    units = pack(tmp_path)["units"]
    head = ["2.2.1. Tử Vi", "☯ Đại cương"]
    text = (
        "- Tử miếu, vượng hay đắc địa, nói được thì làm được. Tuổi Giáp, Kỷ có cách này lại "
        "càng chắc chắn."
    )
    found = locate({"page": 3, "path": head, "text": text}, units)
    assert found and found["quote"] == "Tử miếu, vượng hay đắc địa, nói được thì làm được."
    assert locate({"page": 3, "path": head, "text": "- Câu lạ."}, units) is None
    # The sheet may cut a sentence after "Nếu", or keep the end of a heading in front of it.
    late = locate({"page": 3, "path": head, "text": "một hai ba bốn năm " + text[2:52]}, units)
    assert late is None
    cut = {"page": 4, "path": ["2.2.1. Tử Vi"], "text": "ham đi xa."}
    assert locate(cut, units) is None
    more = {"page": 5, "path": ["3.4. Vô Chính"], "text": "diệu Tuần, Triệt án ngữ: việc đến chậm."}
    assert locate(more, units)["quote"] == "Tuần, Triệt án ngữ: việc đến chậm."
    less = {"page": 5, "path": ["3.4. Vô Chính diệu"], "text": "Triệt án ngữ: việc đến chậm."}
    assert locate(less, units)["quote"] == "Tuần, Triệt án ngữ: việc đến chậm."


def test_the_engine_judges_every_cell(tmp_path: Path) -> None:
    built = pack(tmp_path)
    basis = {"lunar_year": 1984, "month": 1, "day": 4, "hour": 7, "sex": "male"}
    task = {
        "quan_loc": {
            "charts": [{"id": "A", "basis": basis}],
            "passages": [
                {
                    "n": 1,
                    "page": 5,
                    "path": ["3.4. Vô Chính diệu"],
                    "text": "- Tuần, Triệt án ngữ: việc đến chậm.",
                },
                {"n": 2, "page": 5, "path": ["3.4. Vô Chính diệu"], "text": "- Câu lạ."},
            ],
        }
    }
    result = judge(task, built)
    assert result["quan_loc"]["missing"] == [2]
    (cell,) = [item for item in result["quan_loc"]["cells"] if item["n"] == 1]
    assert cell["chart"] == "A" and cell["truth"] in ("match", "not_match")


def test_a_sheet_may_pair_each_passage_with_its_own_charts(tmp_path: Path) -> None:
    built = pack(tmp_path)
    basis = {"lunar_year": 1984, "month": 1, "day": 4, "hour": 7, "sex": "male"}
    path, text = ["2.2.1. Tử Vi"], "- Cung Mệnh có Tử tọa thủ, thích đứng ra lo việc chung."
    sheet = {
        "charts": [{"id": name, "basis": basis} for name in "AB"],
        "passages": [{"n": n, "page": 3, "path": path, "text": text} for n in (1, 2, 3)],
        "sections": [
            {"passages": [1, 2], "charts": ["A"]},
            {"passages": [3], "charts": ["A", "B"]},
        ],
    }
    expected = {("A", 1), ("A", 2), ("A", 3), ("B", 3)}
    cells = judge({"de_1": sheet}, built)["de_1"]["cells"]
    assert {(cell["chart"], cell["n"]) for cell in cells} == expected
    doc: dict[str, Any] = {
        "khong_co_dieu_kien": [2],
        "la_so": {"A": {"dung": [1]}, "B": {"khong_ro": {"3": "mờ nghĩa"}}},
    }
    assert read_labels(doc, sheet) == {
        ("A", 1): "dung",
        ("A", 2): "khong_dieu_kien",
        ("A", 3): "sai",
        ("B", 3): "khong_ro",
    }
    # An answer about a pair that was never asked is an error of the reader.
    doc["la_so"]["B"] = {"dung": [1]}
    with pytest.raises(ValueError):
        read_labels(doc, sheet)


# --- Building from forms the made-up book does not have

PROFILE = tomllib.loads((FIXTURES / "sach-gia.toml").read_text(encoding="utf-8"))


def chapter(body: str) -> dict[str, Any]:
    """A pack of one small chapter that goes line by line."""
    section = {"from": "1. CHƯƠNG", "to": "2. HẾT", "scope": ["quan_loc"], "here": ["quan_loc"]}
    source = {key: value for key, value in PROFILE["source"].items() if key != "relations"}
    text = f"<!-- trang-pdf: 9 -->\n1. CHƯƠNG\n{body}\n2. HẾT"
    return build(text, {"source": source, "section": [section | {"style": "outline"}]})


def test_a_long_heading_above_other_headings_needs_no_help_from_the_profile() -> None:
    built = chapter("1.1. Các sao tọa thủ để luận\nđoán công việc.\n1.1.1. Tử Vi\n- Đơn thủ: vững.")
    assert verify(built) == []
    assert [line["use"] for line in built["lines"]][:4] == [
        "đề mục",
        "đề mục chỉ mở các mục con",
        "đề mục chỉ mở các mục con",
        "đề mục",
    ]
    # A heading that lost its lines is still reported.
    lost = chapter("1.1. Các sao tọa thủ để luận\nđoán công việc.\n1.2. Tử Vi\n- Đơn thủ: vững.")
    assert verify(lost) == ["lines.1.heading", "lines.2.heading"]


def test_a_line_for_every_case_stands_before_the_lines_for_one_case() -> None:
    """It holds wherever they hold, so the two do not claim the same place by mistake."""
    lines = "- Đơn thủ tại Thìn, Tuất: chậm.\n- Phủ đồng cung: vững."
    for first in ("Bất cứ tại vị trí nào cũng hay lo", "Hay lo."):
        built = chapter(f"1.1. Vũ Khúc\n- {first}\n{lines}")
        assert [unit["problems"] for unit in built["units"]] == [[], [], []]
        whole = built["units"][0]["when"]
        assert whole == {"is": "star", "star": "Vũ Khúc", "at": "here"}
        # The narrower line comes first in front of a reader.
        assert all(implies(unit["when"], whole) for unit in built["units"][1:])


def test_a_line_without_its_case_among_the_others_may_have_lost_it() -> None:
    built = chapter("1.1. Vũ Khúc\n- Phủ đồng cung: vững.\n- Hay lo.\n- Sát đồng cung: chậm.")
    assert [unit["problems"] for unit in built["units"]] == [["overlap"]] * 3


def test_a_line_that_claims_the_place_of_two_others_is_still_set_aside() -> None:
    built = chapter(
        "1.1. Cự Môn\n- Hay lo.\n- Đơn thủ tại Ngọ, Tuất: chậm.\n- Tọa thủ tại Dần, Mão, Ngọ:"
        " nhanh.\n- Đồng đồng cung: vừa."
    )
    problems = [unit["problems"] for unit in built["units"]]
    assert problems == [[], ["overlap"], ["overlap"], []]


def test_a_line_of_bare_star_names_does_not_say_where_they_stand() -> None:
    built = chapter("1.1. Thất Sát\n- Đà, Phá, Hình: chậm.\n1.2. Tả Phù\n- Tham, Phá: nhanh.")
    mixed, major = (unit["when"]["all"][1] for unit in built["units"])

    def at(where: str, *names: str) -> list[Any]:
        return [{"is": "star", "star": name, "at": where} for name in names]

    three, two = ("Đà La", "Phá Quân", "Thiên Hình"), ("Tham Lang", "Phá Quân")
    assert mixed["agree"] == [{"any": at("near", *three)}, {"all": at("near", *three)}]
    assert major["agree"] == [{"any": at("near", *two)}, {"all": at("meet", *two)}]
    # Said to be bright, a list of major stars tells kinds of palaces apart: one star is enough.
    built = chapter("1.1. Sát tinh\n- Tham, Phá sáng sủa tốt đẹp: nhanh.")
    assert [part["is"] for part in built["units"][0]["when"]["all"][1]["any"]] == ["light"] * 2


def test_a_branch_the_star_never_takes_may_be_its_look_alike() -> None:
    built = chapter("1.1. Thất Sát\n- Đơn thủ tại Tỵ, Ngọ: chậm.\n- Đơn thủ tại Dần, Thân: nhanh.")
    first, second = built["units"]
    assert [part["in"] for part in first["when"]["all"][2]["agree"]] == [
        ["Tỵ", "Ngọ"],
        ["Tý", "Ngọ"],
    ]
    assert "Tý" in first["notes"][0]
    assert second["notes"] == []
    # Another line already holds the look-alike.
    built = chapter("1.1. Thất Sát\n- Đơn thủ tại Tỵ, Ngọ: chậm.\n- Đơn thủ tại Tý: nhanh.")
    assert built["units"][0]["notes"] == []


def test_lines_name_facing_palaces_in_pairs() -> None:
    """ "Tỵ, Ngọ" beside "Ty, Hợi": the accents may have changed places."""
    built = chapter("1.1. Thiên Lương\n- Đơn thủ tại Tỵ, Ngọ: vui.\n- Đơn thủ tại Ty, Hợi: êm.")
    for unit in built["units"]:
        assert unit["when"]["all"][2]["why"] == "typo"
        assert len(unit["when"]["all"][2]["agree"]) == 2
    # Nothing speaks against the pairs here.
    built = chapter("1.1. Thiên Lương\n- Đơn thủ tại Tỵ, Hợi: vui.\n- Đơn thủ tại Ty, Ngọ: êm.")
    assert built["units"][1]["when"]["all"][2]["in"] == ["Tý", "Ngọ"]
