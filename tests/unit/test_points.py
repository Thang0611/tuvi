"""The layer of points: texts, conditions and the free map put together from them."""

import json
import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator

from src.application.chart_map import chart_map
from src.domain import points
from src.domain import tuvi_rules as rules
from src.domain.knowledge.facts import MAJORS, Facts, frame, slug
from src.domain.knowledge.mentions import find, plain
from src.domain.knowledge.wording import unfit
from tests.unit.test_knowledge_evidence import charts

CONTRACTS = Path(__file__).parents[2] / "contracts"
SPEC = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
CHECK = Draft202012Validator(
    {"$ref": "#/components/schemas/ChartMap", "components": SPEC["components"]}
)
PALACES = [ident for ident, _ in rules.PALACES]
FILES = ("cung", "chinh_tinh", *points.DEEP, "ghep", "lien", "noi")
SAMPLE = list(charts(120, 5))

# A disease, a cure, a life span or a death has no place in any point.
BODY = re.compile(
    r"(?<!\w)(?:bệnh|thuốc(?! (?:lá|lòng))|viêm|ung thư|đột quỵ|huyết áp|tiểu đường|dạ dày|phổi|(?<!cẩn )thận(?! trọng)|"
    r"tuổi thọ|sống lâu|chết|qua đời|tự sát|tai nạn|mổ|phẫu thuật|khám(?! phá)|điều trị|triệu chứng|"
    r"trầm cảm|mất ngủ|suy nhược)(?!\w)",
    re.IGNORECASE,
)
# The reader is told what follows from the chart, never which book says so.
CITED = re.compile(
    r"(?<!\w)(?:(?:các )?sách (?:nói|viết|dạy|ghi|khuyên|nhắc|đều)|theo sách|cổ thư|cổ nhân|người xưa|tác giả|trang \d+|"
    r"Tân Biên|Thái Thứ Lang|Hàm Số|Khảo Luận)(?!\w)",
    re.IGNORECASE,
)
MAGIC = re.compile(
    r"(?<!\w)(?:chắc chắn sẽ|nhất định sẽ|cúng|giải hạn|bùa|số phận|định mệnh|trúng số|phá sản|"
    r"ly hôn|ngoại tình)(?!\w)",
    re.IGNORECASE,
)


def texts(told: Mapping[str, Any], path: str = "") -> Iterator[tuple[str, str]]:
    for key, value in told.items():
        if isinstance(value, Mapping):
            yield from texts(value, f"{path}.{key}")
        elif key != "can_cu":
            yield f"{path}.{key}", value


ALL = [(f"{name}{path}", text) for name in FILES for path, text in texts(points.book(name))]


def test_every_star_speaks_in_every_palace() -> None:
    told = points.book("chinh_tinh")
    assert {slug(star) for star in MAJORS} == set(told)
    for star, rows in told.items():
        assert set(rows) == {"net", *PALACES} - set(points.DEEP), star
        assert all(
            set(row) == {"ten", "sang", "toi"} for name, row in rows.items() if name != "net"
        )
    for here in points.DEEP:
        for star in told:
            assert set(points.book(here)[star]) == {"sang", "toi"}, (here, star)


@pytest.mark.parametrize("here", points.DEEP)
def test_a_deep_point_has_all_its_parts(here: str) -> None:
    for key, tones in points.book(here).items():
        assert set(tones) <= {"sang", "toi"}
        for row in tones.values():
            assert set(row) == {"ten", "nhan", "vi", "khi", "canh", "meo", "can_cu"}, key
            assert row["can_cu"] in {points.BOOK, points.GENERAL}


def test_two_stars_together_are_told_for_every_pair_that_occurs() -> None:
    pairs = set()
    for menh in range(12):
        for tu_vi in range(12):
            for palace in frame(menh, tu_vi).palaces:
                if len(palace.majors) == 2:
                    pairs.add("-".join(slug(star) for star in points.majors(palace)))
    for here in points.DEEP:
        assert set(points.book("ghep")[here]) == pairs


def test_overlays_and_links_are_complete() -> None:
    rest = set(PALACES) - set(points.DEEP)
    for key, row in points.book("lien").items():
        assert set(row) == {"ten", *rest}, key
    for here in points.DEEP:
        table = points.book("noi")[here]
        assert set(table) == {"tru", "dong", "tinh", "sang"}
        assert all(set(row) == set(table) for row in table.values())


@pytest.mark.parametrize("wrong", [BODY, CITED, MAGIC], ids=["body", "cited", "magic"])
def test_no_point_says_what_it_may_not(wrong: re.Pattern[str]) -> None:
    # Healing is a trade for Quan Lộc.
    trades = re.compile("thầy thuốc|nghề y|y dược")
    found = [(path, text) for path, text in ALL if wrong.search(trades.sub("", text))]
    assert found == []


def test_no_judgment_would_be_refused_in_an_essay() -> None:
    """The writer leans on these words, so they must not break the rules it is checked by."""
    found = []
    for here in points.DEEP:
        for path, text in texts(points.book(here)):
            if path.endswith((".nhan", ".vi", ".khi")):
                names = given_in(text)
                found += [
                    (here + path, item.words)
                    for item in unfit(plain(text), names, {})
                    if not item.doubt and item.code not in {"misread", "stranger"}
                ]
    assert found == []


def given_in(text: str) -> frozenset[str]:
    return frozenset(name for item in find(plain(text)) for name in item.names) | {"Tử Vi"}


def test_no_two_points_say_the_same() -> None:
    seen: dict[str, str] = {}
    for path, text in ALL:
        if len(text) > 40:
            assert seen.setdefault(text, path) == path


def test_every_palace_of_every_chart_can_be_read() -> None:
    for facts in SAMPLE:
        for here in PALACES:
            reading = points.read(facts, here)
            assert reading.points, here
            assert reading.coverage in {"ready", "partial"}
            keys = [point.key for point in reading.points]
            assert len(keys) == len(set(keys))
            for point in reading.points:
                assert point.facts and all(ident in facts for ident in point.facts)
        for here in points.DEEP:
            assert len(points.read(facts, here).points) >= 3, here


def test_a_star_is_read_by_its_light() -> None:
    for facts in SAMPLE:
        for palace in facts.palaces:
            for star in palace.majors:
                light = palace.stars[star].level in {"Miếu", "Vượng", "Đắc"}
                keys = [point.key for point in points.read(facts, palace.id).points]
                assert f"{palace.id}.{slug(star)}.{'sang' if light else 'toi'}" in keys


def test_an_empty_palace_reads_the_star_across_and_says_so() -> None:
    facts, palace = next(
        (facts, palace)
        for facts in SAMPLE
        for palace in facts.palaces
        if not palace.majors and palace.id == "quan_loc"
    )
    across = facts.opposite(palace.id)
    reading = points.read(facts, palace.id)
    assert reading.points[0].key == "quan_loc.vo_chinh_dieu.toi"
    lead = next(point for point in reading.points if point.role == "lead")
    assert lead.facts[0].startswith(f"{across.id}.sao.")
    assert f"cung {across.name}" in lead.why


def test_a_palace_without_ground_keeps_its_facts_and_says_what_is_missing() -> None:
    shown = [
        palace
        for facts in SAMPLE
        for palace in chart_map(whole(facts))["palaces"]
        if palace["id"] == "tat_ach"
    ]
    assert {palace["coverage"] for palace in shown} == {"ready", "partial"}
    for palace in shown:
        assert palace["facts"] and palace["points"]
        assert "không thay cho khám chữa bệnh" in palace["limits"]
        assert ("chưa có căn cứ riêng" in palace["limits"]) == (palace["coverage"] == "partial")


def test_menh_tells_where_the_person_leans_and_what_its_palaces_make() -> None:
    seen = set()
    for facts in SAMPLE:
        reading = points.read(facts, "menh")
        keys = {point.key.split(".")[1]: point for point in reading.points}
        assert facts.body and keys[f"than_{facts.body.id}"].facts == ("than_cu",)
        around = {"menh", "tai_bach", "quan_loc", "thien_di"}
        near = {star for palace in facts.palaces if palace.id in around for star in palace.majors}
        for key, stars in (
            ("the_sat_pha_tham", {"Thất Sát", "Phá Quân", "Tham Lang"}),
            ("the_cu_nhat", {"Cự Môn", "Thái Dương"}),
            ("the_co_nguyet_dong_luong", {"Thiên Cơ", "Thái Âm", "Thiên Đồng", "Thiên Lương"}),
        ):
            assert (key in keys) == (stars <= near), key
        seen |= {key for key in keys if key.startswith(("the_", "than_"))}
        empty = not facts.palace("menh").majors or not facts.palace("thien_di").majors
        assert ("noi" in keys) != empty
    assert len(seen) == 10


def whole(facts: Facts) -> dict[str, Any]:
    return {"chart_version_id": "0f8fad5b-d9cb-469f-a165-70867728950e", **facts.chart}


def test_the_map_keeps_its_contract() -> None:
    for facts in SAMPLE[:40]:
        result = chart_map(whole(facts))
        CHECK.validate(result)
        assert [palace["id"] for palace in result["palaces"]] == PALACES
        assert result["highlights"][0]["palace"] == "menh"
        assert len({(row["palace"], row["title"]) for row in result["highlights"]}) == 3


def test_the_map_gives_away_nothing_about_birth() -> None:
    for facts in SAMPLE[:20]:
        told = json.dumps(chart_map(whole(facts)), ensure_ascii=False)
        assert not re.search(r"birth|solar|lunar|giờ sinh|ngày sinh|(?<!\w)(?:Nam|Nữ)(?!\w)", told)


def test_the_example_of_the_contract_is_what_the_code_writes() -> None:
    chart = json.loads((CONTRACTS / "examples/chart.json").read_text(encoding="utf-8"))
    example = json.loads((CONTRACTS / "examples/map.json").read_text(encoding="utf-8"))
    assert chart_map(chart) == example
