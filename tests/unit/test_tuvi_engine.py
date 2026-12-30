"""Base chart placement. Expected values are worked by hand from the published rules or are
classical layouts every school agrees on. They are not copied from the engine's output and
are not expert-signed samples (QA-01 remains open)."""

import hashlib
import json
from itertools import product
from typing import Any

import pytest

from src.domain import tuvi_rules as rules
from src.domain.lunar import BRANCHES
from src.domain.tuvi_engine import Basis, cast, nap_am, palace_stem, period, tu_vi_branch

B = {name: index for index, name in enumerate(BRANCHES)}
MAJOR = {name for name, _ in rules.TU_VI_GROUP + rules.THIEN_PHU_GROUP}


def chart(year: int, month: int, day: int, hour: str, male: bool, target: int | None = None):  # type: ignore[no-untyped-def]
    return cast(Basis(year, month, day, B[hour], male), target or year + 30, calendar_version="t")


def positions(facts: dict) -> dict[str, str]:  # type: ignore[type-arg]
    return {star["name"]: p["branch"] for p in facts["palaces"] for star in p["stars"]}


def test_tu_vi_table_rows() -> None:
    # First days of each element's row in the printed table.
    rows = {
        2: "Sửu Dần Dần Mão Mão Thìn",
        3: "Thìn Sửu Dần Tỵ Dần Mão Ngọ Mão Thìn",
        4: "Hợi Thìn Sửu Dần Tý Tỵ Dần Mão Sửu Ngọ",
        5: "Ngọ Hợi Thìn Sửu Dần Mùi Tý Tỵ Dần Mão",
        6: "Dậu Ngọ Hợi Thìn Sửu Dần Tuất Mùi Tý Tỵ Dần Mão",
    }
    for cuc, row in rows.items():
        assert [
            BRANCHES[tu_vi_branch(cuc, d)] for d in range(1, len(row.split()) + 1)
        ] == row.split()


def test_nap_am_and_palace_stems() -> None:
    assert nap_am(0, 0) == ("Hải Trung Kim", "Kim")  # Giáp Tý
    assert nap_am(9, 3) == ("Kim Bạch Kim", "Kim")  # Quý Mão
    assert nap_am(6, 6) == ("Lộ Bàng Thổ", "Thổ")  # Canh Ngọ
    assert nap_am(3, 3) == ("Lư Trung Hỏa", "Hỏa")  # Đinh Mão
    assert nap_am(9, 11) == ("Đại Hải Thủy", "Thủy")  # Quý Hợi
    with pytest.raises(ValueError):
        nap_am(0, 1)
    # A Giáp or Kỷ year starts at Bính Dần and ends at Đinh Sửu.
    assert [palace_stem(0, b) for b in (2, 3, 11, 0, 1)] == [2, 3, 1, 2, 3]
    assert palace_stem(5, 2) == 2 and palace_stem(1, 2) == 4 and palace_stem(9, 2) == 0


def test_hand_worked_chart() -> None:
    """Male, Giáp Tý year, 15th of month 8, Ngọ hour."""
    facts = chart(1984, 8, 15, "Ngọ", True, 2026)
    assert facts["heaven"] == {
        "can_chi": "Giáp Tý",
        "polarity": "Dương nam",
        "nap_am": "Hải Trung Kim",
        "cuc": "Hỏa lục cục",
        "menh_lord": "Tham Lang",
        "than_lord": "Linh Tinh",
        "menh_cuc": "Cục khắc Mệnh",
        "direction": "forward",
        "age": 43,
    }
    by_id = {p["id"]: p for p in facts["palaces"]}
    assert by_id["menh"]["branch"] == "Mão" and by_id["menh"]["stem"] == "Đinh"
    assert by_id["menh"]["body"] and sum(p["body"] for p in facts["palaces"]) == 1
    expected = {
        "Tử Vi": "Sửu", "Thiên Cơ": "Tý", "Thái Dương": "Tuất", "Vũ Khúc": "Dậu",
        "Thiên Đồng": "Thân", "Liêm Trinh": "Tỵ", "Thiên Phủ": "Mão", "Thái Âm": "Thìn",
        "Tham Lang": "Tỵ", "Cự Môn": "Ngọ", "Thiên Tướng": "Mùi", "Thiên Lương": "Thân",
        "Thất Sát": "Dậu", "Phá Quân": "Sửu",
        "Lộc Tồn": "Dần", "Kình Dương": "Mão", "Đà La": "Sửu", "Thiên Khôi": "Sửu",
        "Thiên Việt": "Mùi", "Văn Xương": "Thìn", "Văn Khúc": "Tuất", "Tả Phù": "Hợi",
        "Hữu Bật": "Mão", "Địa Không": "Tỵ", "Địa Kiếp": "Tỵ", "Thái Tuế": "Tý",
        "Thiên Mã": "Dần", "Đào Hoa": "Dậu", "Hoa Cái": "Thìn", "Kiếp Sát": "Tỵ",
        "Hồng Loan": "Mão", "Thiên Hỷ": "Dậu", "Long Trì": "Thìn", "Phượng Các": "Tuất",
        "Thiên Khốc": "Ngọ", "Thiên Hư": "Ngọ", "Cô Thần": "Dần", "Quả Tú": "Tuất",
        "Hỏa Tinh": "Thân", "Linh Tinh": "Thìn", "Bác Sĩ": "Dần", "Lực Sĩ": "Mão",
        "Thiên Không": "Sửu", "Tang Môn": "Dần", "Bạch Hổ": "Thân",
    }  # fmt: skip
    found = positions(facts)
    assert {name: found[name] for name in expected} == expected
    assert facts["tu_hoa"]["natal"] == [
        {"type": "Lộc", "star": "Liêm Trinh", "palace_id": "phuc_duc"},
        {"type": "Quyền", "star": "Phá Quân", "palace_id": "phu_the"},
        {"type": "Khoa", "star": "Vũ Khúc", "palace_id": "thien_di"},
        {"type": "Kỵ", "star": "Thái Dương", "palace_id": "tat_ach"},
    ]
    assert facts["tu_hoa"]["origin"] == "tat_ach"  # the Giáp Tuất palace
    markers = {p["branch"]: p["markers"] for p in facts["palaces"]}
    assert [b for b in BRANCHES if "Tuần" in markers[b]] == ["Tuất", "Hợi"]
    assert [b for b in BRANCHES if "Triệt" in markers[b]] == ["Thân", "Dậu"]
    assert [b for b in BRANCHES if "Vô chính diệu" in markers[b]] == ["Dần", "Hợi"]
    stages = {p["branch"]: p["life_stage"] for p in facts["palaces"]}
    assert (stages["Dần"], stages["Mão"], stages["Sửu"]) == ("Tràng Sinh", "Mộc Dục", "Dưỡng")
    ages = {p["id"]: p["major_period"] for p in facts["palaces"]}
    assert ages["menh"] == {"start_age": 6, "end_age": 15}
    assert ages["phu_mau"] == {"start_age": 16, "end_age": 25}
    brightness = {s["name"]: s["brightness"] for p in facts["palaces"] for s in p["stars"]}
    assert (brightness["Tử Vi"], brightness["Phá Quân"], brightness["Thái Dương"]) == (
        "Đắc",
        "Vượng",
        "Hãm",
    )
    assert brightness["Văn Xương"] is None

    layer = period(facts, 2026)  # Bính Ngọ
    assert (layer["age"], layer["can_chi"], layer["direction"]) == (43, "Bính Ngọ", "forward")
    assert layer["major"] == {"palace_id": "dien_trach", "start_age": 36, "end_age": 45}
    assert layer["minor"] == {"palace_id": "phu_mau"}  # from Tuất, forward six palaces to Thìn
    moved = {s["name"]: s["palace_id"] for s in layer["stars"]}
    assert moved["Lưu Thái Tuế"] == "dien_trach" and moved["Lưu Lộc Tồn"] == "phuc_duc"
    assert layer["hoa"][0] == {"type": "Lộc", "star": "Thiên Đồng", "palace_id": "no_boc"}
    assert period(facts, 1986)["major"] == {"palace_id": "menh", "start_age": 1, "end_age": 5}


def test_reverse_direction_for_yin_male() -> None:
    """Male, Ất Sửu year, 1st of month 1, Tý hour: Mệnh and Thân both at Dần."""
    facts = chart(1985, 1, 1, "Tý", True)
    by_id = {p["id"]: p for p in facts["palaces"]}
    assert facts["heaven"]["polarity"] == "Âm nam" and facts["heaven"]["direction"] == "reverse"
    assert by_id["menh"]["branch"] == "Dần" and by_id["menh"]["body"]
    assert by_id["menh"]["stem"] == "Mậu"  # Ất year starts at Mậu Dần: Thành Đầu Thổ
    assert facts["heaven"]["cuc"] == "Thổ ngũ cục"
    found = positions(facts)
    assert found["Tử Vi"] == "Ngọ" and found["Thiên Phủ"] == "Tuất"
    assert (found["Lộc Tồn"], found["Kình Dương"], found["Đà La"]) == ("Mão", "Thìn", "Dần")
    assert found["Lực Sĩ"] == "Dần"  # the Bác Sĩ ring runs backward
    stages = {p["branch"]: p["life_stage"] for p in facts["palaces"]}
    assert (stages["Thân"], stages["Mùi"]) == ("Tràng Sinh", "Mộc Dục")
    ages = {p["id"]: p["major_period"]["start_age"] for p in facts["palaces"]}
    assert (ages["menh"], ages["huynh_de"], ages["phu_mau"]) == (5, 15, 115)
    # A woman of the same birth counts forward, and her minor period runs backward.
    woman = chart(1985, 1, 1, "Tý", False)
    assert woman["heaven"]["direction"] == "forward"
    assert period(facts, 1987)["minor"] == {"palace_id": by_id_at(facts, "Dậu")}
    assert period(woman, 1987)["minor"] == {"palace_id": by_id_at(woman, "Tỵ")}


def by_id_at(facts: dict[str, Any], branch: str) -> str:
    return str(next(p["id"] for p in facts["palaces"] if p["branch"] == branch))


def test_every_chart_keeps_the_classical_structure() -> None:
    pairs = {
        0: None,
        1: "Phá Quân",
        2: "Thiên Phủ",
        3: "Tham Lang",
        4: "Thiên Tướng",
        5: "Thất Sát",
    }
    seen = 0
    for year, month, day, hour, male in product(
        range(1984, 1996), (1, 4, 7, 12), (1, 9, 16, 23, 30), range(12), (True, False)
    ):
        facts = cast(Basis(year, month, day, hour, male), year + 20, calendar_version="t")
        palaces = facts["palaces"]
        assert [p["branch"] for p in palaces] == list(BRANCHES)
        assert {p["id"] for p in palaces} == {ident for ident, _ in rules.PALACES}
        majors = [s["name"] for p in palaces for s in p["stars"] if s["kind"] == "major"]
        assert sorted(majors) == sorted(MAJOR)
        found = positions(facts)
        tu_vi = B[found["Tử Vi"]]
        assert (tu_vi + B[found["Thiên Phủ"]]) % 12 == 4
        partner = pairs[tu_vi % 6]
        together = {s["name"] for s in palaces[tu_vi]["stars"] if s["kind"] == "major"} - {"Tử Vi"}
        assert together == ({partner} if partner else set())
        assert (B[found["Thất Sát"]] - B[found["Thiên Phủ"]]) % 12 == 6
        body = next(p for p in palaces if p["body"])
        assert body["id"] in {"menh", "phuc_duc", "quan_loc", "thien_di", "tai_bach", "phu_the"}
        for p in palaces:
            index = B[p["branch"]]
            assert p["trine"] == [palaces[(index + 4) % 12]["id"], palaces[(index + 8) % 12]["id"]]
            assert p["opposite"] == palaces[(index + 6) % 12]["id"]
            assert len(p["flights"]) == 4
            assert ("Vô chính diệu" in p["markers"]) == (
                not any(s["kind"] == "major" for s in p["stars"])
            )
        assert sum("Tuần" in p["markers"] for p in palaces) == 2
        assert sum("Triệt" in p["markers"] for p in palaces) == 2
        assert sorted(p["life_stage"] for p in palaces) == sorted(rules.TRANG_SINH_RING)
        assert (
            sorted(p["major_period"]["start_age"] % 10 for p in palaces)
            == [palaces[0]["major_period"]["start_age"] % 10] * 12
        )
        assert len({s["hoa"] for p in palaces for s in p["stars"]} - {None}) == 4
        assert facts["tu_hoa"]["origin"] not in (palaces[0]["id"], palaces[1]["id"])
        # 14 major stars, 55 minor stars and the two twelve-star rings, each placed once.
        names = [s["name"] for p in palaces for s in p["stars"]]
        assert len(names) == len(set(names)) == 14 + 55 + 24
        rings = [s["ring"] for p in palaces for s in p["stars"]]
        assert rings.count("thai_tue") == rings.count("bac_si") == 12
        seen += 1
    assert seen == 12 * 4 * 5 * 12 * 2


def test_options_and_input_limits() -> None:
    basis = Basis(1990, 5, 10, 3, True)  # Canh Ngọ
    base = cast(basis, 2026, calendar_version="t")
    other = cast(basis, 2026, calendar_version="t", options={"tu_hoa": "trung_chau"})
    assert [h["star"] for h in base["tu_hoa"]["natal"]] == [
        "Thái Dương",
        "Vũ Khúc",
        "Thiên Đồng",
        "Thái Âm",
    ]
    assert [h["star"] for h in other["tu_hoa"]["natal"]][2:] == ["Thái Âm", "Thiên Đồng"]
    assert other["options"] == {"tu_hoa": "trung_chau", "hoa_linh": "vn"}
    forward = cast(basis, 2026, calendar_version="t", options={"hoa_linh": "forward"})
    assert positions(forward)["Hỏa Tinh"] == "Thìn" and positions(forward)["Linh Tinh"] == "Ngọ"
    assert positions(base)["Linh Tinh"] == "Tý"  # Dương nam counts Linh Tinh backward
    for bad in ({"tu_hoa": "x"}, {"unknown": "vn"}):
        with pytest.raises(ValueError):
            cast(basis, 2026, calendar_version="t", options=bad)
    for args in ((1990, 0, 1, 0, True), (1990, 13, 1, 0, True), (1990, 1, 31, 0, True),
                 (1990, 1, 1, 12, True), (1990, 1, 1, 0, 1), (1990.0, 1, 1, 0, True)):  # fmt: skip
        with pytest.raises(ValueError):
            Basis(*args)
    for year in (1989, 2110, 2026.0):
        with pytest.raises(ValueError):
            cast(basis, year, calendar_version="t")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        period(base, 1989)


def test_rules_version_changes_with_the_output() -> None:
    # Change detector, not an answer key. Stored snapshots carry RULES_VERSION, so any change
    # in what the engine returns needs a new version. When this fails, bump RULES_VERSION in
    # tuvi_rules.py and record the new digest next to it here.
    digest = hashlib.sha256()
    for i in range(120):
        year = 1984 + i % 60
        basis = Basis(year, i * 5 % 12 + 1, i * 7 % 30 + 1, i % 12, i % 2 == 0)
        options = {"tu_hoa": ("vn", "trung_chau")[i // 60], "hoa_linh": ("vn", "forward")[i % 2]}
        facts = cast(basis, year + 30, calendar_version="t", options=options)
        for item in (facts, period(facts, year + 30)):
            digest.update(json.dumps(item, sort_keys=True, ensure_ascii=False).encode())
    assert (rules.RULES_VERSION, digest.hexdigest()) == (
        "tamhop-vn-0.1-dev",
        "a7e8627e31e8eec52c0b66efcd7bebff8347f7c84d9b59b9e81346bbde3ffe7c",
    )
