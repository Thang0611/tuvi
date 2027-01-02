"""The year and the four pillars in everyday words: every case has a text, and none says too much."""

import json
import random
import re
from pathlib import Path
from typing import Any

import pytest

from src.domain import tuvi_rules as rules
from src.domain.bat_tu import bat_tu
from src.domain.bat_tu_rules import STEM_ELEMENTS
from src.domain.knowledge.facts import slug
from src.domain.luck import luck
from src.domain.lunar import STEMS
from src.domain.periods import read_year
from src.domain.points import book
from src.domain.points.pillars import group_of
from tests.unit.test_points import CITED, texts

PALACES = [ident for ident, _ in rules.PALACES]
STARS = [slug(name) for name, _ in (*rules.TU_VI_GROUP, *rules.THIEN_PHU_GROUP)]
GODS = ("Tỷ Kiên", "Kiếp Tài", "Thực Thần", "Thương Quan", "Chính Tài", "Thiên Tài", "Chính Quan")
BIRTH: dict[str, Any] = {
    "calendar": "solar",
    "date": "1991-05-17",
    "is_leap_month": False,
    "zone": "Asia/Ho_Chi_Minh",
    "sex": "male",
    "time": {"kind": "exact", "local": "09:20"},
}
ALL = [(name + path, text) for name in ("nam", "tu_tru") for path, text in texts(book(name))]
# Illness, death, courts, mourning, and promises of money have no place in what a year says.
FORBIDDEN = re.compile(
    r"\b(chết|tử vong|qua đời|ung thư|tai nạn|kiện tụng|kiện cáo|tù tội|tang lễ|có tang|phá sản|ly hôn|ngoại tình|"
    r"trúng số|giàu to|phát tài|chắc chắn|tuyệt đối|không bao giờ)\b",
    re.IGNORECASE,
)


def births(count: int) -> list[dict[str, Any]]:
    pick = random.Random(11)
    return [
        {
            **BIRTH,
            "date": f"{pick.randint(1930, 2020)}-{pick.randint(1, 12):02d}-{pick.randint(1, 28):02d}",
            "sex": pick.choice(["male", "female"]),
            "time": {
                "kind": "exact",
                "local": f"{pick.randint(0, 23):02d}:{pick.randint(0, 59):02d}",
            },
        }
        for _ in range(count)
    ]


def test_every_case_of_the_year_has_a_text() -> None:
    told = book("nam")
    for name in ("noi", "muoi_nam", "nam", "thang"):
        assert list(told[name]) == PALACES, name
    for name in ("loc", "quyen", "khoa", "ky"):
        assert list(told["hoa"][name]) == PALACES
    assert len(told["luu"]) == 9 and all(list(one) == PALACES for one in told["luu"].values())
    for name in ("sao", "sao_muoi_nam"):
        assert set(told[name]) == set(STARS)
        assert all(set(one) == {"sang", "toi"} for one in told[name].values())


def test_every_case_of_the_pillars_has_a_text() -> None:
    told = book("tu_tru")
    assert [slug(stem) for stem in STEMS] == list(told["chu"])
    groups = {group_of(me, other) for me in STEM_ELEMENTS for other in STEM_ELEMENTS}
    assert groups == set(told["thang"]) == set(told["nhieu"]) == set(told["thieu"]) - {"du"}
    gods = {slug(name) for name in (*GODS, "Thất Sát", "Chính Ấn", "Thiên Ấn")}
    assert gods == set(told["van"]) == set(told["nam"])
    assert told["quan_he"].keys() == told["quan_he_nam"].keys()


@pytest.mark.parametrize("wrong", [FORBIDDEN, CITED], ids=["forbidden", "cited"])
def test_no_text_says_what_it_may_not(wrong: re.Pattern[str]) -> None:
    assert not [(path, text) for path, text in ALL if wrong.search(text)]
    assert len({text for _, text in ALL}) == len(ALL)


def test_a_year_is_read_from_its_own_layers() -> None:
    found = luck({**BIRTH, "year": 2027})
    told = found["reading"]
    assert told["main"]["palace"] == found["minor"]["id"]
    assert told["decade"]["palace"] == found["major"]["palace"]["id"]
    # Born 1991, viewed in Đinh Mùi: Hóa Kỵ goes with Cự Môn and Hóa Lộc with Thái Âm.
    marks = {line["mark"]: one["id"] for one in told["palaces"] for line in one["lines"]}
    assert len(marks) == 13
    hard = next(one for one in told["palaces"] if one["tone"] == "toi")
    assert marks["Hóa Kỵ (Cự Môn)"] == hard["id"]
    assert [one["palace"] for one in told["months"]] == [
        row["palace"]["id"] for row in found["months"]
    ]
    assert {point["id"].split(".")[1] for point in told["points"][:2]} == {
        slug(star) for star in found["minor"]["stars"]
    }


def test_a_change_of_year_changes_the_reading_and_keeps_the_ground() -> None:
    one, other = (luck({**BIRTH, "year": year})["reading"] for year in (2027, 2028))
    assert one["main"] != other["main"] and one["palaces"] != other["palaces"]
    assert one["decade"] == other["decade"]


def test_every_birth_gets_a_whole_reading_without_its_date() -> None:
    for birth in births(150):
        year = max(int(birth["date"][:4]) + 1, 2027)
        told = luck({**birth, "year": year})["reading"]
        four = bat_tu({**birth, "system": "bat_tu", "target_year": year})["reading"]
        assert told["points"] and len(told["palaces"]) == 12 and len(told["months"]) in {12, 13}
        assert four["year"] and len(four["parts"]) >= 4
        whole = json.dumps([told, four], ensure_ascii=False)
        assert birth["date"] not in whole and "{" not in re.sub(r'[{]"|[{][}]', "", whole)


def test_the_pillars_say_what_they_were_read_from() -> None:
    told = bat_tu({**BIRTH, "system": "bat_tu", "target_year": 2027})["reading"]
    # 17/05/1991 is a day of Đinh in the month of Tỵ, both Fire.
    assert [part["id"] for part in told["parts"]] == [
        "chu.dinh",
        "thang.ty_kiep",
        "nhieu.ty_kiep",
        "thieu.du",
    ]
    assert told["year"]["id"] == "nam.ty_kien" and "Đinh Mùi" in told["year"]["why"]
    without = bat_tu({**BIRTH, "system": "bat_tu"})["reading"]
    assert without["year"] is None and without["decade"] is None
    unknown = bat_tu({**BIRTH, "system": "bat_tu", "time": {"kind": "unknown"}})["reading"]
    assert unknown["parts"][0]["id"] == "chu.dinh"


def test_a_child_and_an_old_person_are_told_how_to_read_it() -> None:
    child = luck({**BIRTH, "date": "2018-05-17", "year": 2027})["reading"]
    old = luck({**BIRTH, "date": "1950-05-17", "year": 2027})["reading"]
    assert "chuyện học" in child["limits"] and "truyền" in old["limits"]
    assert luck({**BIRTH, "year": 2027})["reading"]["limits"] is None


def test_the_example_of_the_contract_is_what_the_code_writes() -> None:
    examples = Path(__file__).parents[2] / "contracts" / "examples"
    chart = json.loads((examples / "chart.json").read_text(encoding="utf-8"))
    told = json.loads((examples / "period.json").read_text(encoding="utf-8"))
    del chart["chart_version_id"], told["chart_version_id"]
    assert read_year(chart, told["year"]) == told
