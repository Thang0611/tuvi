"""FR-30, FR-31. Choosing the statements that hold for one palace of one chart."""

import random
import tomllib
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pytest

from src.domain import rulesets
from src.domain import tuvi_rules as rules
from src.domain.knowledge import conditions
from src.domain.knowledge.build import build
from src.domain.knowledge.conditions import Context, Leaf, Result, Truth, evaluate
from src.domain.knowledge.evidence import Ask, ByKey, Evidence, Library, implies, moved
from src.domain.knowledge.facts import BRANCHES, Facts
from src.domain.knowledge.names import SAT_TINH
from src.domain.knowledge.phrases import read_heading
from src.domain.knowledge.tone import polarity
from src.domain.tuvi_engine import Basis, cast
from tests.unit.test_knowledge_conditions import tree

FIXTURES = Path(__file__).parents[1] / "fixtures" / "knowledge"
PACK = build(
    (FIXTURES / "sach-gia.md").read_text(encoding="utf-8"),
    tomllib.loads((FIXTURES / "sach-gia.toml").read_text(encoding="utf-8")),
)
SOURCE: dict[str, Any] = PACK["source"]
# Quan Lộc at Hợi without a major star, Liêm Trinh and Tham Lang opposite in Phu Thê.
EMPTY_CAREER = Basis(1984, 1, 4, 7, True)
SCHOOL = {"tu_hoa": "trung_chau", "hoa_linh": "forward"}


def facts_of(basis: Basis, options: dict[str, str] | None = None) -> Facts:
    return Facts(cast(basis, basis.lunar_year, calendar_version="test", options=options))


def charts(count: int, seed: int = 3) -> list[Facts]:
    rnd = random.Random(seed)
    return [
        facts_of(
            Basis(
                rnd.randint(1930, 2030),
                rnd.randint(1, 12),
                rnd.randint(1, 30),
                rnd.randint(0, 11),
                rnd.random() < 0.5,
            )
        )
        for _ in range(count)
    ]


def unit(ident: str, when: Any, source: str = "sach-gia", **more: Any) -> dict[str, Any]:
    base = {
        "id": ident,
        "source": source,
        "scope": ["menh"],
        "path": ["Chương", "Mục"],
        "pages": [1, 1],
        "quote": f"Câu {ident}.",
        "verse": "",
        "when": when,
        "borrow": False,
        "kind": "luat" if when else "doan_van",
        "layer": conditions.layer(when) if when else "nen",
        "polarity": "khong_ro",
        "care": [],
        "nested": False,
        "notes": [],
    }
    return base | more


def star(name: str, at: str = "here") -> dict[str, Any]:
    return {"is": "star", "star": name, "at": at}


def branch(*names: str) -> dict[str, Any]:
    return {"is": "branch", "in": list(names)}


def book(ident: str, **more: Any) -> dict[str, Any]:
    return SOURCE | {"id": ident, "lineage": ident, "differences": []} | more


def pack_units(pack: Mapping[str, Any] = PACK) -> list[dict[str, Any]]:
    return [item | {"source": pack["source"]["id"]} for item in pack["units"]]


@pytest.fixture(scope="module")
def library() -> Library:
    return Library([SOURCE], pack_units())


def ids(evidence: Evidence, part: str = "matched") -> list[str]:
    return [finding.unit["id"] for finding in getattr(evidence, part)]


def quotes(evidence: Evidence, part: str = "matched") -> list[str]:
    return [finding.unit["quote"] for finding in getattr(evidence, part)]


@pytest.mark.parametrize(
    ("quote", "when", "partial"),
    [
        ("Tử tọa thủ: hay lo.", star("Tử Vi"), False),
        # Another star, year or place may turn the sentence around, and nobody looked at it.
        ("Tử tọa thủ: hay lo, nhưng tuổi Đinh lại thong thả.", star("Tử Vi"), True),
        ("Ba con, gặp Tuần, Triệt thì hai con.", star("Tử Vi"), True),
        ("Đơn thủ tại Dần, Thân: hay lo.", {"all": [star("Tử Vi"), branch("Tỵ", "Hợi")]}, True),
        # The heading, the condition or the group it stands for has them all.
        ("Lương đồng cung: hay lo.", {"all": [star("Tử Vi"), star("Thiên Lương")]}, False),
        ("Gặp Cự đồng cung: hay lo.", star("Tử Vi"), False),
        ("Gặp Khoa hội hợp: hay lo.", {"is": "hoa", "hoa": "Khoa", "at": "meet"}, False),
        ("Gặp Sát tinh hội hợp: hay lo.",
         {"any": [star(name, "meet") for name in SAT_TINH]}, False),
        ("Tử rất kỵ Sát tinh, tính hay lo.", star("Tử Vi"), True),
        ("Cung Mệnh, Thân có Tử tọa thủ: hay lo.", star("Tử Vi"), False),
        ("Tọa thủ tại Âm cung: hay lo.", star("Tử Vi"), False),
        ("Chính diệu Bắc Đẩu tinh tọa thủ: hay lo.", star("Tử Vi"), False),
        # Ordinary words.
        ("Không chịu ngồi yên, hay lo.", star("Tử Vi"), False),
        # Without a condition it is told of nobody.
        ("Tử hay lo.", None, False),
    ],
)  # fmt: skip
def test_a_statement_that_names_more_than_its_condition_says_so(
    quote: str, when: Any, partial: bool
) -> None:
    library = Library([SOURCE], [unit("a", when, quote=quote, path=["Mục Cự Môn"])])
    assert library.units["a"]["partial"] is partial


def test_what_is_left_of_a_statement_is_judged_by_itself() -> None:
    def left(quote: str) -> str:
        library = Library([SOURCE], [unit("a", star("Tử Vi"), quote=quote, care=["cai_chet"])])
        return str(library.units["a"]["polarity"])

    # The word after the gap opens a sentence, it is no name of a star.
    assert left("Phủ đồng cung: giảm thọ. Hay mắc tai họa.") == "xau"
    assert left("Phủ đồng cung: giảm thọ. Giàu có và được kính nể.") == "tot"
    # Nor do the words of the condition praise or warn.
    assert left("Tử sáng sủa tốt đẹp đồng cung: giảm thọ. Hay gặp trắc trở.") == "xau"


def test_each_sex_gets_its_half_of_a_statement() -> None:
    both = "Trai lấy vợ khéo tay, gái lấy chồng nghiện rượu."
    units = [
        unit("hai", star("Tử Vi"), quote=both, scope=["phu_the"], care=["suc_khoe"]),
        unit("mot", star("Tử Vi"), quote="Gái lấy chồng xa.", scope=["phu_the"]),
        # In this palace "gái" are the relatives.
        unit("ho", star("Tử Vi"), quote="Gái lấy chồng xa.", scope=["phuc_duc"]),
        # The reason of this label is no word of the text, so it stays with both.
        unit("che", star("Tử Vi"), quote=both, scope=["phu_the"], care=["suc_khoe", "khac"]),
    ]
    library = Library([SOURCE], units)
    seen = {}
    for sex, here in (("male", "phu_the"), ("female", "phu_the"), ("male", "phuc_duc")):
        facts = next(
            item for item in charts(400) if item.sex == sex and "Tử Vi" in item.palace(here).stars
        )
        found = library.palace(facts, here).matched
        seen[sex, here] = {
            item.unit["id"]: (item.unit["quote"], item.unit["care"]) for item in found
        }
    assert seen["male", "phu_the"] == {
        "hai": ("Trai lấy vợ khéo tay, (…).", []),
        "che": ("Trai lấy vợ khéo tay, (…).", ["khac"]),
    }
    assert seen["female", "phu_the"] == {
        "hai": ("(…), gái lấy chồng nghiện rượu.", ["suc_khoe"]),
        "mot": ("Gái lấy chồng xa.", []),
        "che": ("(…), gái lấy chồng nghiện rượu.", ["suc_khoe", "khac"]),
    }
    assert seen["male", "phuc_duc"] == {"ho": ("Gái lấy chồng xa.", [])}


def test_a_statement_about_everybody_is_read_once() -> None:
    """A book has thousands. Read again for each sex, the first visitor waited longer than allowed."""
    library = Library(
        [SOURCE],
        [
            unit("chung", star("Tử Vi"), quote="Tính hiền hòa.", scope=["menh"]),
            unit("ho", star("Tử Vi"), quote="Gái lấy chồng xa.", scope=["phuc_duc"]),
            unit("rieng", star("Tử Vi"), quote="Trai khéo tay, gái đảm đang.", scope=["menh"]),
        ],
    )
    for sex in ("male", "female"):
        told = library.told_to(sex)
        assert told["chung"] is library.units["chung"] and told["ho"] is library.units["ho"]
        assert told["rieng"] is not library.units["rieng"]


def test_a_palace_without_a_major_star_borrows_and_says_so(library: Library) -> None:
    facts = facts_of(EMPTY_CAREER)
    evidence = library.palace(facts, "quan_loc")
    text = "Coi Chính diệu xung chiếu như Chính diệu tọa thủ."
    assert any(text in quote for quote in quotes(evidence))
    assert not any(item.borrowed for item in evidence.matched if "Coi" in item.unit["quote"])
    for finding in (*evidence.matched, *evidence.unknown):
        assert all(fact in facts for fact in finding.facts)
    assert all(finding.facts for finding in evidence.matched)
    assert all(finding.reasons for finding in evidence.unknown)


def test_only_statements_about_the_palace_are_used(library: Library) -> None:
    facts = charts(1)[0]
    for here in ("menh", "than", "quan_loc", "tat_ach"):
        evidence = library.palace(facts, here)
        for item in (*evidence.matched, *evidence.unknown):
            assert here in item.unit["scope"]
        assert all(here in item["scope"] for item in evidence.background)
    assert library.palace(facts, "tat_ach").matched == ()


def everything(units: Iterable[Mapping[str, Any]]) -> Any:
    """A retriever that knows nothing and proposes every statement."""

    class All:
        def propose(self, ask: Ask) -> Iterable[str]:
            return [item["id"] for item in units]

    return All()


def test_the_index_finds_what_a_full_search_finds() -> None:
    rnd = random.Random(23)
    made_up = [
        unit(f"u{i}", tree(rnd), scope=[rnd.choice(["menh", "than", "quan_loc"])], borrow=i % 2 > 0)
        for i in range(300)
    ]
    units = [*pack_units(), *made_up]
    source = SOURCE | {
        "differences": [
            {"stems": ["Canh", "Tân", "Nhâm"], "stars": ["Hóa Kỵ", "Lưu Hà"], "why": "thử"},
            {"years": ["Hợi", "Mão", "Mùi"], "stars": ["Hỏa Tinh", "Tử Vi"], "why": "thử"},
        ]
    }
    quick, slow = Library([source], units), Library([source], units, [everything])
    matched = proposed = 0
    for facts in charts(30):
        for here in ("menh", "than", "quan_loc"):
            evidence = quick.palace(facts, here)
            assert evidence == slow.palace(facts, here)
            matched += len(evidence.matched)
            ask = Ask(facts, here, frozenset())
            proposed += len(set(ByKey(units).propose(ask)))
    assert matched > 1000
    # The index is there to skip work.
    assert proposed < 90 * len(units) * 0.8


def test_the_index_looks_at_transformations_of_lent_stars() -> None:
    when = {"is": "hoa", "hoa": "Lộc", "at": "here"}
    lent = Library([SOURCE], [unit("u", when, scope=["quan_loc"], borrow=True)])
    assert ids(lent.palace(facts_of(EMPTY_CAREER), "quan_loc"), "unknown") == ["u"]


def test_two_stars_in_sight_of_a_section_about_either_stay_open() -> None:
    when, _ = read_heading("Tả, Hữu", [frozenset({"Tả Phù", "Hữu Bật"})])
    library = Library([SOURCE], [unit("u", when)])
    seen = set()
    for facts in charts(200):
        menh = facts.palace("menh").branch
        gaps = {(facts.where[name].branch - menh) % 12 for name in ("Tả Phù", "Hữu Bật")}
        evidence = library.palace(facts, "menh")
        verdict = (len(evidence.matched), len(evidence.unknown))
        if 0 in gaps:
            assert verdict == (1, 0)
        elif gaps <= {4, 6, 8}:
            assert verdict == (0, 1)
            assert [reason.code for reason in evidence.unknown[0].reasons] == ["distance"]
        elif not gaps & {4, 6, 8}:
            assert verdict[0] == 0
        seen.add(verdict)
    assert seen == {(1, 0), (0, 1), (0, 0)}


def test_a_retriever_only_proposes() -> None:
    facts = facts_of(EMPTY_CAREER)
    units = pack_units()

    class Wrong:
        """Proposes statements of other palaces, false ones and ones that do not exist."""

        def __init__(self, items: Iterable[Mapping[str, Any]]) -> None:
            self.ids = [*(item["id"] for item in items), "khong-co"]

        def propose(self, ask: Ask) -> Iterable[str]:
            return self.ids

    plain = Library([SOURCE], units)
    both = Library([SOURCE], units, [ByKey, Wrong])
    for here in ("menh", "quan_loc"):
        assert both.palace(facts, here) == plain.palace(facts, here)
    assert Library([SOURCE], units, []).palace(facts, "menh").matched == ()


def test_a_new_book_needs_no_code() -> None:
    facts = facts_of(EMPTY_CAREER)
    seat = next(iter(facts.palace("menh").stars))
    first, second = unit("a", star(seat)), unit("b", star(seat), "sach-hai")
    alone = Library([SOURCE], [first]).palace(facts, "menh")
    group = "chinh_tinh" if seat in facts.palace("menh").majors else "phu_tinh"
    assert alone.coverage[group].label == "mot_nguon"
    other = Library([SOURCE, book("sach-hai")], [first, second]).palace(facts, "menh")
    assert ids(other) == ["a", "b"]
    assert other.coverage[group].label == "nhieu_nguon"
    # A copy of the same book is not a second voice.
    copied = book("sach-hai", lineage=SOURCE["lineage"])
    same = Library([SOURCE, copied], [first, second]).palace(facts, "menh")
    assert same.coverage[group].label == "mot_nguon"


def test_a_new_school_needs_no_code() -> None:
    here, there = facts_of(EMPTY_CAREER), facts_of(EMPTY_CAREER, SCHOOL)
    seat = next(iter(here.palace("menh").stars))
    school = book("phai-khac", options={"tu_hoa": ["trung_chau"], "hoa_linh": ["forward"]})
    library = Library([SOURCE, school], [unit("a", star(seat)), unit("b", star(seat), "phai-khac")])
    assert ids(library.palace(here, "menh")) == ["a"]
    assert ids(library.palace(there, "menh")) == ["b"]
    # An option the source does not mention is not a match.
    silent = book("sach-im", options={"tu_hoa": ["vn"]})
    assert ids(Library([silent], [unit("a", star(seat), "sach-im")]).palace(here, "menh")) == []


def test_a_new_kind_of_condition_needs_no_code(monkeypatch: pytest.MonkeyPatch) -> None:
    facts = facts_of(EMPTY_CAREER)
    when = {"is": "life_stage_known"}
    library = Library([SOURCE], [unit("a", when)])
    (finding,) = library.palace(facts, "menh").unknown
    assert finding.reasons[0].code == "unsupported"

    def run(ctx: Context, node: Any) -> Result:
        return Result(Truth.MATCH, (f"{ctx.here}.trang_sinh",))

    monkeypatch.setitem(conditions.LEAVES, "life_stage_known", Leaf({}, run, lambda _: set()))
    assert ids(Library([SOURCE], [unit("a", when)]).palace(facts, "menh")) == ["a"]


def test_a_difference_of_the_source_opens_only_its_cell() -> None:
    source = SOURCE | {
        "differences": [{"stems": ["Canh"], "stars": ["Hóa Kỵ"], "why": "Trang 1"}],
    }
    where = {"is": "hoa", "hoa": "Kỵ", "at": "here"}
    units = [unit("ky", where), unit("chinh", {"is": "stem", "in": ["Canh", "Giáp"]})]
    for facts in charts(60):
        evidence = Library([source], units).palace(facts, "menh")
        if facts.stem == "Canh":
            assert ids(evidence, "unknown") == ["ky"]
            assert evidence.unknown[0].reasons[0].code == "source_table"
            assert ids(evidence) == ["chinh"]
        else:
            assert ids(evidence, "unknown") == []


def test_a_rule_release_that_moves_a_star_opens_its_statements() -> None:
    row = list(rules.TU_HOA["vn"][8])
    changed = rulesets.build(
        "TEST-2026.12",
        {
            "options": dict(rules.DEFAULT_OPTIONS),
            "tables": {
                "tu_hoa": {"Nhâm": [*row[:2], "Hữu Bật", row[3]]},
                "luu_ha": {"Nhâm": ["Tý"]},
                "brightness": {"Tử Vi": "HHHHHHHHHHHH"},
            },
        },
    )
    for year, expected in ((1992, {"Hóa Khoa", "Lưu Hà", "độ sáng của Tử Vi"}), (1994, set())):
        facts = facts_of(Basis(year, 1, 4, 7, True))
        names = moved(changed, facts)
        assert names - {"độ sáng của Tử Vi"} == expected - {"độ sáng của Tử Vi"}
        assert moved(rulesets.BUILTIN, facts) == frozenset()
    facts = facts_of(Basis(1992, 1, 4, 7, True))
    khoa = {"is": "hoa", "hoa": "Khoa", "at": "here"}
    bright = {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Miếu", "Vượng", "Đắc"]}
    here = facts.where["Tử Vi"].id
    library = Library([SOURCE], [unit("k", khoa), unit("s", bright, scope=[here])])
    assert ids(library.palace(facts, "menh", changed), "unknown") == ["k"]
    (level,) = library.palace(facts, here, changed).unknown
    assert level.reasons[0].code == "source_table"


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (star("Tử Vi"), star("Tử Vi"), True),
        ({"all": [star("Tử Vi"), branch("Ngọ")]}, star("Tử Vi"), True),
        (star("Tử Vi"), {"all": [star("Tử Vi"), branch("Ngọ")]}, False),
        (branch("Ngọ"), branch("Tý", "Ngọ"), True),
        (branch("Tý", "Ngọ"), branch("Ngọ"), False),
        (star("Tử Vi"), star("Tử Vi", "meet"), True),
        (star("Tử Vi", "meet"), star("Tử Vi"), False),
        (star("Tử Vi"), {"any": [star("Tử Vi"), star("Phá Quân")]}, True),
        ({"any": [star("Tử Vi"), star("Phá Quân")]}, star("Tử Vi"), False),
        (
            {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Miếu"]},
            {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Miếu", "Vượng"]},
            True,
        ),
        ({"is": "level", "star": "Tử Vi", "at": "here", "in": ["Miếu"]}, star("Tử Vi"), True),
        (star("Tử Vi") | {"of": "than"}, star("Tử Vi"), False),
        ({"not": {"any": [star("Tử Vi"), star("Phá Quân")]}}, {"not": star("Tử Vi")}, True),
        ({"is": "alone"}, star("Tử Vi"), False),
    ],
)
def test_one_condition_can_contain_another(first: Any, second: Any, expected: bool) -> None:
    assert implies(first, second) is expected


def test_containment_is_true_on_charts() -> None:
    """Whatever implies() claims must hold for every chart that settles both."""
    rnd = random.Random(5)
    some = [(facts, here) for facts in charts(8) for here in ("menh", "quan_loc")]
    claimed = 0
    for _ in range(2500):
        first, second = tree(rnd, 2), tree(rnd, 1)
        if rnd.random() < 0.6:
            first = {"all": [first, second]}
        if not implies(first, second):
            continue
        claimed += 1
        for facts, here in some:
            ctx = Context(facts, here)
            if evaluate(first, ctx).truth is Truth.MATCH:
                assert evaluate(second, ctx).truth is Truth.MATCH, (first, second)
    assert claimed > 700


def seated() -> tuple[Facts, str, str]:
    """A chart with one major star in Mệnh, the star and the branch."""
    for facts in charts(50):
        if len(facts.palace("menh").majors) == 1:
            name = facts.palace("menh").majors[0]
            return facts, name, rules_branch(facts)
    raise AssertionError


def rules_branch(facts: Facts) -> str:
    return BRANCHES[facts.palace("menh").branch]


def test_the_general_statement_stands_behind_the_specific_one() -> None:
    facts, name, where = seated()
    units = [
        unit("chung", star(name), polarity="tot"),
        unit("rieng", {"all": [star(name), branch(where)]}, polarity="xau"),
        unit("khac", {"is": "sex", "sex": facts.sex}),
    ]
    found = {
        item.unit["id"]: item for item in Library([SOURCE], units).palace(facts, "menh").matched
    }
    assert found["chung"].general and not found["rieng"].general and not found["khac"].general
    # A narrower statement is no contradiction.
    assert not any(item.opposed for item in found.values())


def test_equal_statements_that_disagree_are_both_shown() -> None:
    facts, name, _ = seated()
    first, second = (
        unit("a", star(name), polarity="tot"),
        unit("b", star(name), "hai", polarity="xau"),
    )
    evidence = Library([SOURCE, book("hai")], [first, second]).palace(facts, "menh")
    assert [item.opposed for item in evidence.matched] == [("b",), ("a",)]
    assert evidence.coverage["chinh_tinh"].label == "trai_nhau"
    # One book against itself is shown the same way, but it is still one voice.
    within = [first, unit("b", star(name), polarity="xau")]
    evidence = Library([SOURCE], within).palace(facts, "menh")
    assert [item.opposed for item in evidence.matched] == [("b",), ("a",)]
    assert evidence.coverage["chinh_tinh"].label == "mot_nguon"
    # Without a clear verdict nothing is called a disagreement.
    vague = [first, unit("b", star(name), "hai", polarity="lan")]
    evidence = Library([SOURCE, book("hai")], vague).palace(facts, "menh")
    assert not any(item.opposed for item in evidence.matched)
    assert evidence.coverage["chinh_tinh"].label == "nhieu_nguon"


def test_coverage_counts_facts_and_open_questions() -> None:
    facts, name, _ = seated()
    units = [
        unit("a", star(name)),
        unit("b", {"all": [star(name), {"is": "unread", "text": "chữ lạ", "why": "unread"}]}),
    ]
    coverage = Library([SOURCE], units).palace(facts, "menh").coverage
    assert set(coverage) == {"chinh_tinh", "tu_hoa", "sat_tinh", "tuan_triet", "phu_tinh"}
    major = coverage["chinh_tinh"]
    assert len(major.facts) == 1 and major.cited == major.facts
    assert major.open == {"unread": 1}
    others = coverage["phu_tinh"]
    assert others.facts and others.cited == () and others.label == "chua_co"


def test_a_borrowed_star_covers_the_empty_palace() -> None:
    facts = facts_of(EMPTY_CAREER)
    lent = unit("a", star("Liêm Trinh"), scope=["quan_loc"], borrow=True)
    evidence = Library([SOURCE], [lent]).palace(facts, "quan_loc")
    assert evidence.matched[0].borrowed
    assert evidence.coverage["chinh_tinh"].facts == ("quan_loc.chinh_tinh",)
    assert evidence.coverage["chinh_tinh"].cited == ("quan_loc.chinh_tinh",)


def test_text_without_a_condition_is_background_only() -> None:
    facts = facts_of(EMPTY_CAREER)
    evidence = Library([SOURCE], [unit("nen", None)]).palace(facts, "menh")
    assert (evidence.matched, evidence.unknown) == ((), ())
    assert [item["id"] for item in evidence.background] == ["nen"]
    assert all(item.label == "chua_co" for item in evidence.coverage.values())


def test_an_unknown_source_is_refused() -> None:
    with pytest.raises(ValueError):
        Library([SOURCE], [unit("a", star("Tử Vi"), "nguon-la")])


def test_a_reader_gets_the_sentences_of_a_statement_that_are_not_heavy() -> None:
    said = {
        "nhe": "Hay được giúp đỡ khi ra ngoài.",
        "mot_phan": "Hay được giúp đỡ khi ra ngoài. Sau này chết ở xa nhà.",
        "ca_cau": "Sau này chết ở xa nhà.",
        # Labelled by hand, for a reason the lists do not know.
        "tay": "Hay được giúp đỡ khi ra ngoài.",
    }
    units = [
        unit(ident, star("Tử Vi"))
        | {"quote": quote, "care": [] if ident == "nhe" else ["cai_chet"]}
        for ident, quote in said.items()
    ]
    found = Library([SOURCE], units).units
    assert {ident: (item["quote"], bool(item["care"])) for ident, item in found.items()} == {
        "nhe": (said["nhe"], False),
        "mot_phan": ("Hay được giúp đỡ khi ra ngoài. (…)", False),
        "ca_cau": (said["ca_cau"], True),
        "tay": (said["tay"], True),
    }
    assert found["mot_phan"]["polarity"] == polarity(said["nhe"])
