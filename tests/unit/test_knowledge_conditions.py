"""FR-31. Named chart facts and conditions with three outcomes."""

import random
from itertools import product
from typing import Any

import pytest

from src.domain import tuvi_rules as rules
from src.domain.knowledge import conditions as c
from src.domain.knowledge.conditions import Context, Result, Truth, evaluate
from src.domain.knowledge.facts import Facts, frame, related, slug
from src.domain.knowledge.names import STARS
from src.domain.tuvi_engine import Basis, cast

MATCH, NOT, UNKNOWN = Truth.MATCH, Truth.NOT_MATCH, Truth.UNKNOWN
BRANCHES = "Tý Sửu Dần Mão Thìn Tỵ Ngọ Mùi Thân Dậu Tuất Hợi".split()
# Quan Lộc at Hợi without a major star, Liêm Trinh and Tham Lang opposite in Phu Thê.
EMPTY_CAREER = Basis(1984, 1, 4, 7, True)


def chart(basis: Basis) -> dict[str, Any]:
    return cast(basis, basis.lunar_year, calendar_version="test")


def star(name: str, at: str = "here", **more: Any) -> dict[str, Any]:
    return {"is": "star", "star": name, "at": at, **more}


def fixed(value: Truth) -> dict[str, Any]:
    """A leaf with a known outcome, for testing the operators alone."""
    return {"is": "test_fixed", "value": value.value}


@pytest.fixture
def fixed_leaf(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(_: Context, node: dict[str, Any]) -> Result:
        truth = Truth(node["value"])
        reasons = (c.Reason("no_data", "x"),) if truth is UNKNOWN else ()
        return Result(truth, ("f",) if truth is not UNKNOWN else (), reasons)

    monkeypatch.setitem(c.LEAVES, "test_fixed", c.Leaf({}, run, lambda _: {"phu_tinh"}))


@pytest.fixture(scope="module")
def some() -> list[Facts]:
    rnd = random.Random(7)
    return [
        Facts(
            chart(
                Basis(
                    rnd.randint(1930, 2030),
                    rnd.randint(1, 12),
                    rnd.randint(1, 30),
                    rnd.randint(0, 11),
                    rnd.random() < 0.5,
                )
            )
        )
        for _ in range(40)
    ]


@pytest.mark.usefixtures("fixed_leaf")
def test_truth_tables() -> None:
    ctx = Context(Facts(chart(EMPTY_CAREER)), "quan_loc")

    def run(op: str, *values: Truth) -> Truth:
        inner = [fixed(value) for value in values]
        return evaluate({op: inner[0] if op == "not" else inner}, ctx).truth

    order = {NOT: 0, UNKNOWN: 1, MATCH: 2}
    back = {rank: truth for truth, rank in order.items()}
    for a, b in product((MATCH, NOT, UNKNOWN), repeat=2):
        assert run("all", a, b) is back[min(order[a], order[b])]
        assert run("any", a, b) is back[max(order[a], order[b])]
        assert run("agree", a, b) is (a if a is b else UNKNOWN)
    assert [run("not", value) for value in (MATCH, NOT, UNKNOWN)] == [NOT, MATCH, UNKNOWN]


@pytest.mark.usefixtures("fixed_leaf")
def test_every_outcome_can_be_explained() -> None:
    ctx = Context(Facts(chart(EMPTY_CAREER)), "quan_loc")
    for a, b in product((MATCH, NOT, UNKNOWN), repeat=2):
        for op in ("all", "any", "agree"):
            result = evaluate({op: [fixed(a), fixed(b)]}, ctx)
            assert bool(result.reasons) is (result.truth is UNKNOWN)
            assert result.facts or result.truth is UNKNOWN
    disagree = evaluate({"agree": [fixed(MATCH), fixed(NOT)], "why": "partial"}, ctx)
    assert [reason.code for reason in disagree.reasons] == ["partial"]


@pytest.mark.parametrize("here", range(12))
def test_relations_on_every_branch(here: int) -> None:
    # Written out by hand from pages 18 to 20 of the book, not from the code.
    trines = ({"Tý", "Thìn", "Thân"}, {"Sửu", "Tỵ", "Dậu"}, {"Dần", "Ngọ", "Tuất"}, {"Mão", "Mùi", "Hợi"})  # fmt: skip
    opposites = ("Tý Ngọ", "Sửu Mùi", "Dần Thân", "Mão Dậu", "Thìn Tuất", "Tỵ Hợi")
    pairs = ("Tý Sửu", "Dần Hợi", "Mão Tuất", "Thìn Dậu", "Tỵ Thân", "Ngọ Mùi")
    name = BRANCHES[here]

    def other(rows: tuple[str, ...]) -> set[str]:
        return next(set(row.split()) - {name} for row in rows if name in row.split())

    expected = {
        "here": {name},
        "trine": next(row for row in trines if name in row) - {name},
        "opposite": other(opposites),
        "pair": other(pairs),
        "flank": {BRANCHES[here - 1], BRANCHES[(here + 1) % 12]},
    }
    for relation, names in expected.items():
        assert {BRANCHES[there] for there in range(12) if related(here, there, relation)} == names


def test_distance_words() -> None:
    facts = Facts(chart(EMPTY_CAREER))
    palace = facts.palace("quan_loc")
    seen = {}
    for name, there in facts.where.items():
        seen[(there.branch - palace.branch) % 12, (there.branch + palace.branch) % 12 == 1] = name
    ctx = Context(facts, "quan_loc")

    def run(offset: int, at: str) -> Truth:
        name = next(name for (gap, _), name in seen.items() if gap == offset)
        return evaluate(star(name, at), ctx).truth

    pair = (1 - 2 * palace.branch) % 12
    for offset in range(12):
        same, aspect = offset == 0, offset in (4, 6, 8)
        loose = UNKNOWN if offset == pair else NOT
        assert run(offset, "here") is (MATCH if same else NOT)
        assert run(offset, "aspect") is (MATCH if aspect else loose)
        assert run(offset, "meet") is (MATCH if same or aspect else loose)
        assert run(offset, "near") is (MATCH if same else UNKNOWN if aspect else loose)


def test_empty_palace_borrows_only_when_the_book_says_so() -> None:
    facts = Facts(chart(EMPTY_CAREER))
    palace = facts.palace("quan_loc")
    assert (palace.majors, facts.opposite("quan_loc").majors) == ([], ["Liêm Trinh", "Tham Lang"])
    plain, borrow = Context(facts, "quan_loc"), Context(facts, "quan_loc", borrow=True)
    seated = star("Liêm Trinh")
    assert evaluate(seated, plain).truth is NOT
    lent = evaluate(seated, borrow)
    assert (lent.truth, lent.borrowed) == (MATCH, True)
    # The evidence names the palace the star really sits in, never the empty one.
    assert lent.facts == ("phu_the.sao.liem_trinh", "quan_loc.xung_chieu.phu_the")
    # Position and brightness are not defined for a borrowed star.
    for extra in (
        {"is": "branch", "in": BRANCHES},
        {"is": "light", "stars": ["Liêm Trinh"], "at": "here", "light": "bright"},
        {"is": "level", "star": "Liêm Trinh", "at": "here", "in": list(c.LEVELS)},
    ):
        result = evaluate({"all": [seated, extra]}, borrow)
        assert (result.truth, result.reasons[0].code) == (UNKNOWN, "borrowed")
    # Two major stars always sit opposite an empty palace, so none of them is alone there.
    assert evaluate({"is": "alone"}, borrow).truth is NOT
    # A condition without a major star keeps its own palace.
    own = {"all": [star(next(iter(palace.stars))), {"is": "branch", "in": ["Hợi"]}]}
    assert evaluate(own, borrow).truth is MATCH


def test_a_transformation_on_a_borrowed_star_stays_open() -> None:
    """The book lends the opposite major stars and does not say whether their Hóa comes along."""
    facts = Facts(chart(EMPTY_CAREER))
    loc, quyen = ({"is": "hoa", "hoa": name, "at": "here"} for name in ("Lộc", "Quyền"))
    # Born in a Giáp year: Lộc is on Liêm Trinh, opposite the empty palace.
    assert facts.carrier["Lộc"] == "Liêm Trinh"
    lent = evaluate(loc, Context(facts, "quan_loc", borrow=True))
    assert (lent.truth, [reason.code for reason in lent.reasons]) == (UNKNOWN, ["borrowed"])
    assert evaluate(loc, Context(facts, "quan_loc")).truth is NOT
    # Quyền is on Phá Quân, which nobody lends.
    assert evaluate(quyen, Context(facts, "quan_loc", borrow=True)).truth is NOT
    # A palace position in the same condition is still that of the palace itself.
    place = {"is": "branch", "in": ["Hợi"]}
    result = evaluate({"all": [loc, place]}, Context(facts, "quan_loc", borrow=True))
    assert [reason.code for reason in result.reasons] == ["borrowed"]
    assert "quan_loc.chi" in result.facts


def test_brightness_has_a_middle() -> None:
    def light(name: str, ident: str, facts: Facts, side: str) -> tuple[Truth, str]:
        node = {"is": "light", "stars": [name], "at": "here", "light": side}
        result = evaluate(node, Context(facts, ident))
        return result.truth, result.reasons[0].code if result.reasons else ""

    seen = set()
    for menh, tu_vi in product(range(12), repeat=2):
        facts = frame(menh, tu_vi)
        for name, palace in facts.where.items():
            level = palace.stars[name].level
            got = (light(name, palace.id, facts, "bright"), light(name, palace.id, facts, "dark"))
            if level == "Bình":
                assert got == ((UNKNOWN, "brightness"),) * 2
            elif name in ("Thái Dương", "Thái Âm"):
                # Tuần and Triệt are not part of a frame, and the book lets them flip these two.
                assert got == ((UNKNOWN, "no_data"),) * 2
            else:
                good = level in ("Miếu", "Vượng", "Đắc")
                assert [item[0] for item in got] == ([MATCH, NOT] if good else [NOT, MATCH])
            seen.add(level)
    assert seen == set(c.LEVELS)


def test_a_good_place_without_its_step_stays_open_for_the_better_ones() -> None:
    # Miếu, vượng and đắc are three steps. Alone, "đắc địa" may be the third or any of them.
    seen: dict[str, Truth] = {}
    for menh, tu_vi in product(range(12), repeat=2):
        facts = frame(menh, tu_vi)
        for name in facts.palace("menh").majors:
            node = {"is": "level", "star": name, "at": "here"}
            level = facts.palace("menh").stars[name].level or ""
            alone = evaluate(node | {"in": ["Đắc"]}, Context(facts, "menh"))
            seen.setdefault(level, alone.truth)
            assert seen[level] is alone.truth
            named = evaluate(node | {"in": ["Miếu", "Vượng", "Đắc"]}, Context(facts, "menh"))
            assert named.truth is (MATCH if level in ("Miếu", "Vượng", "Đắc") else NOT)
    assert seen == {
        "Miếu": UNKNOWN,
        "Vượng": UNKNOWN,
        "Đắc": MATCH,
        "Bình": NOT,
        "Hãm": NOT,
    }


def test_sun_and_moon_flip_under_void_markers(some: list[Facts]) -> None:
    checked = set()
    for facts in some:
        for name in ("Thái Dương", "Thái Âm"):
            palace = facts.where[name]
            covered = bool({"Tuần", "Triệt"} & set(palace.markers or ()))
            node = {"is": "light", "stars": [name], "at": "here", "light": "bright"}
            result = evaluate(node, Context(facts, palace.id))
            if covered:
                assert (result.truth, result.reasons[0].code) == (UNKNOWN, "flip")
            else:
                assert result.truth is not UNKNOWN or palace.stars[name].level == "Bình"
            checked.add(covered)
            exact = {"is": "level", "star": name, "at": "here", "in": [palace.stars[name].level]}
            assert evaluate(exact, Context(facts, palace.id)).truth is MATCH
    assert checked == {True, False}


def test_group_light_needs_every_present_star_to_agree(some: list[Facts]) -> None:
    six = ["Kình Dương", "Đà La", "Hỏa Tinh", "Linh Tinh", "Địa Không", "Địa Kiếp"]
    seen = set()
    for facts in some:
        for palace in facts.palaces:
            levels = [palace.stars[name].level for name in six if name in palace.stars]
            node = {"is": "light", "stars": six, "at": "here", "light": "dark"}
            truth = evaluate(node, Context(facts, palace.id)).truth
            dark = [level == "Hãm" for level in levels]
            expected = NOT if not any(dark) else MATCH if all(dark) else UNKNOWN
            assert truth is expected
            seen.add((bool(levels), truth))
    assert seen >= {(False, NOT), (True, NOT), (True, MATCH), (True, UNKNOWN)}


def test_many_is_never_a_match(some: list[Facts]) -> None:
    six = ["Kình Dương", "Đà La", "Hỏa Tinh", "Linh Tinh", "Địa Không", "Địa Kiếp"]
    seen = set()
    for facts in some:
        for palace in facts.palaces:
            result = evaluate({"is": "many", "stars": six, "at": "meet"}, Context(facts, palace.id))
            near = sum(
                (facts.where[name].branch - palace.branch) % 12 in (0, 4, 6, 8) for name in six
            )
            if near >= 2:
                assert (result.truth, result.reasons[0].code) == (UNKNOWN, "threshold")
            elif result.truth is UNKNOWN:
                assert near < 2  # Only a star in the paired palace leaves it open.
            else:
                assert result.truth is NOT
            seen.add(result.truth)
    assert seen == {NOT, UNKNOWN}


def test_flank_needs_one_star_on_each_side() -> None:
    hits = 0
    for year, month, hour in product(range(1984, 1996), range(1, 13), range(12)):
        facts = Facts(chart(Basis(year, month, 1, hour, True)))
        for palace in facts.palaces:
            node = {"is": "flank", "stars": ["Địa Không", "Địa Kiếp"]}
            truth = evaluate(node, Context(facts, palace.id)).truth
            sides = {facts.where[name].branch for name in ("Địa Không", "Địa Kiếp")}
            beside = {(palace.branch + 1) % 12, (palace.branch - 1) % 12}
            assert truth is (MATCH if sides == beside else NOT)
            hits += truth is MATCH
    assert hits


def test_person_and_chart_leaves() -> None:
    facts = Facts(chart(EMPTY_CAREER))
    ctx = Context(facts, "menh")
    assert facts.body
    yes: list[dict[str, Any]] = [
        {"is": "stem", "in": ["Giáp"]},
        {"is": "year", "in": ["Tý", "Ngọ"]},
        {"is": "sex", "sex": "male"},
        {"is": "element", "in": ["Kim"]},
        {"is": "menh_cuc", "in": [facts.menh_cuc]},
        {"is": "body", "in": [facts.body.id]},
        {"is": "stage", "stage": facts.palace("menh").stage, "at": "here"},
        {"is": "stage", "stage": facts.opposite("menh").stage, "at": "meet"},
        {"is": "sits", "star": "Tử Vi", "in": [BRANCHES[facts.where["Tử Vi"].branch]]},
        {"is": "branch", "in": [BRANCHES[facts.palace("menh").branch]]},
        {"is": "hoa", "hoa": "Lộc", "at": "here", "of": facts.where["Liêm Trinh"].id},
    ]
    for node in yes:
        result = evaluate(node, ctx)
        assert result.truth is MATCH and result.facts, node
        assert all(fact in facts for fact in result.facts)
        assert evaluate({"not": node}, ctx).truth is NOT
    assert evaluate({"is": "sex", "sex": "female"}, ctx).truth is NOT


def test_doubtful_cells_of_a_source_stay_open() -> None:
    facts = Facts(chart(Basis(1990, 3, 8, 4, True)))  # Canh Ngọ
    where = {kind: item.id for kind, item in facts.hoa.items()}
    clean = Context(facts, "menh")
    doubt = Context(facts, "menh", doubts=frozenset({"Hóa Kỵ", "Lưu Hà"}))
    for name, ident, node in (
        ("Kỵ", where["Kỵ"], {"is": "hoa", "hoa": "Kỵ", "at": "here", "of": where["Kỵ"]}),
        ("Hà", facts.where["Lưu Hà"].id, star("Lưu Hà", of=facts.where["Lưu Hà"].id)),
    ):
        assert evaluate(node, clean).truth is MATCH, (name, ident)
        held = evaluate(node, doubt)
        assert (held.truth, held.reasons[0].code) == (UNKNOWN, "source_table")
    free = {"is": "hoa", "hoa": "Lộc", "at": "here", "of": where["Lộc"]}
    assert evaluate(free, doubt).truth is MATCH


def test_text_the_program_cannot_read_is_never_guessed() -> None:
    ctx = Context(Facts(chart(EMPTY_CAREER)), "menh")
    unread = evaluate({"is": "unread", "text": "nhiều sao sáng sủa", "why": "threshold"}, ctx)
    assert (unread.truth, unread.reasons) == (
        UNKNOWN,
        (c.Reason("threshold", "nhiều sao sáng sủa"),),
    )
    # A pack written for a newer program must not crash an older one.
    newer = evaluate({"is": "moon_phase", "in": ["full"]}, ctx)
    assert (newer.truth, newer.reasons[0].code) == (UNKNOWN, "unsupported")
    # A star the engine never places is a gap, not an absence.
    ghost = evaluate(star("Thiên Lộc"), ctx)
    assert (ghost.truth, ghost.reasons[0].code) == (UNKNOWN, "no_data")


@pytest.mark.parametrize(
    "node",
    [
        star("Tử Vi", of="than"),
        {"is": "hoa", "hoa": "Lộc", "at": "here", "of": "than"},
        {"is": "light", "stars": ["Tử Vi"], "at": "here", "light": "bright", "of": "than"},
        {"is": "level", "star": "Tử Vi", "at": "here", "in": ["Miếu"], "of": "than"},
        {"is": "many", "stars": ["Kình Dương", "Đà La"], "at": "meet", "of": "than"},
        {"is": "flank", "stars": ["Tử Vi", "Thiên Cơ"], "of": "than"},
        {"is": "branch", "in": ["Tý"], "of": "than"},
        {"is": "marker", "marker": "Vô chính diệu", "of": "than"},
        {"is": "stage", "stage": "Tuyệt", "at": "here", "of": "than"},
    ],
    ids=lambda node: node["is"],
)
def test_the_palace_of_the_body_is_unknown_on_a_bare_frame(node: dict[str, Any]) -> None:
    result = evaluate(node, Context(frame(0, 2), "menh"))
    assert result.truth is UNKNOWN
    assert [reason.code for reason in result.reasons] == ["no_data"]


def test_an_opposite_star_is_named_in_its_own_palace() -> None:
    texts = dict(Facts(chart(EMPTY_CAREER)).items())
    assert texts["phu_the.sao.liem_trinh"] == "Liêm Trinh tọa thủ cung Phu Thê, hãm địa"
    assert texts["quan_loc.xung_chieu.phu_the"] == "Cung Phu Thê xung chiếu cung Quan Lộc"
    assert "quan_loc.sao.liem_trinh" not in texts
    assert texts["quan_loc.chinh_tinh"] == "Cung Quan Lộc không có chính tinh"
    assert texts["quan_loc.tuan"] == "Cung Quan Lộc có Tuần án ngữ"
    assert texts["quan_loc.triet"] == "Cung Quan Lộc không có Triệt án ngữ"


def test_a_main_star_that_is_not_here_is_answered_by_the_ones_that_are() -> None:
    """Naming the far palace of every absent star would bury the reason a reader needs."""
    facts = Facts(chart(EMPTY_CAREER))
    absent = {"not": {"any": [star(name) for name in ("Tử Vi", "Thiên Phủ", "Vũ Khúc")]}}
    for here in ("menh", "quan_loc"):
        assert evaluate(absent, Context(facts, here)) == Result(MATCH, (f"{here}.chinh_tinh",))
    # Nothing lists the other stars of a palace, so their own place is the reason.
    far = next(item for item in facts.palaces if "Địa Không" in item.stars)
    here = next(item.id for item in facts.palaces if item is not far)
    result = evaluate({"not": star("Địa Không")}, Context(facts, here))
    assert result == Result(MATCH, (f"{far.id}.sao.dia_khong",))


def test_fact_ids_are_unique_stable_and_private(some: list[Facts]) -> None:
    for facts in some[:5]:
        texts = dict(facts.items())
        assert all(ident.isascii() and ident == ident.lower() for ident in texts)
        stars = [star["name"] for palace in facts.chart["palaces"] for star in palace["stars"]]
        assert set(stars) == STARS
        assert sum(".sao." in ident for ident in texts) == len(stars)
        assert Facts(facts.chart).items() == facts.items()
        # The birth date must not be readable from the facts themselves.
        assert not any(str(facts.chart["basis"]["lunar_year"]) in text for text in texts.values())
    assert slug("Đường Phù") == "duong_phu" and slug("Quốc Ấn") == "quoc_an"
    assert {name.rsplit(" ", 1)[1] for name, _ in rules.NAP_AM} == set(rules.ELEMENTS)
    assert all(name.endswith(element) for name, element in rules.NAP_AM)


# --- Properties


def leaves(rnd: random.Random) -> dict[str, Any]:
    stars = [name for name, _ in (*rules.TU_VI_GROUP, *rules.THIEN_PHU_GROUP)] + [
        "Văn Xương", "Kình Dương", "Lưu Hà", "Địa Không", "Hỏa Tinh", "Đào Hoa",
    ]  # fmt: skip
    at = rnd.choice(["here", "trine", "opposite", "aspect", "meet", "near", "pair", "flank"])
    return rnd.choice(
        [
            star(rnd.choice(stars), at),
            {"is": "hoa", "hoa": rnd.choice(rules.HOA_TYPES), "at": at},
            {"is": "branch", "in": rnd.sample(BRANCHES, rnd.randint(1, 6))},
            {"is": "alone"},
            {"is": "marker", "marker": rnd.choice(["Tuần", "Triệt", "Vô chính diệu"])},
            {
                "is": "light",
                "stars": rnd.sample(stars, rnd.randint(1, 3)),
                "at": at,
                "light": rnd.choice(["bright", "dark"]),
            },
            {"is": "many", "stars": stars[-6:], "at": at},
            {"is": "flank", "stars": rnd.sample(stars, 2)},
            {"is": "stage", "stage": rnd.choice(rules.TRANG_SINH_RING), "at": at},
            {"is": "sits", "star": rnd.choice(stars), "in": rnd.sample(BRANCHES, 3)},
        ]
    )


def tree(rnd: random.Random, depth: int = 3) -> dict[str, Any]:
    if depth == 0 or rnd.random() < 0.3:
        return leaves(rnd)
    op = rnd.choice(["all", "any", "agree", "not"])
    if op == "not":
        return {"not": tree(rnd, depth - 1)}
    return {op: [tree(rnd, depth - 1) for _ in range(rnd.randint(2, 3))]}


def test_more_facts_never_flip_a_decided_result(some: list[Facts]) -> None:
    rnd = random.Random(11)
    decided = 0
    for _ in range(2000):
        node, facts = tree(rnd), rnd.choice(some)
        assert c.check(node) == []
        ident = rnd.choice(facts.palaces).id
        basis = facts.chart["basis"]
        full = evaluate(node, Context(facts, ident))
        assert all(fact in facts for fact in full.facts)
        assert len(set(full.facts)) == len(full.facts)
        assert full.facts or full.truth is not MATCH
        assert full.reasons or full.truth is not UNKNOWN
        less = Context(facts, ident, doubts=frozenset({"Lưu Hà", "Hóa Kỵ", "Văn Xương"}))
        tu_vi = facts.where["Tử Vi"].branch
        major_only = Context(frame(facts.palace("menh").branch, tu_vi), ident)
        for poorer in (less, major_only):
            result = evaluate(node, poorer)
            if result.truth is not UNKNOWN:
                assert result.truth is full.truth, (node, basis, ident)
                decided += 1
    assert decided > 1000


def test_check_names_every_problem() -> None:
    assert c.check(star("Tử Vi")) == []
    bad: list[tuple[Any, str]] = [
        ([], "shape"),
        ({"all": []}, "shape"),
        ({"all": [star("Tử Vi")], "any": []}, "shape"),
        ({"agree": [star("Tử Vi"), star("Phá Quân")], "why": "because"}, "shape"),
        (star("Tử Vi", at="behind"), "star.at"),
        (star("Sao Lạ"), "star.star"),
        (star("Tử Vi") | {"note": "x"}, "star.note"),
        ({"is": "star", "at": "here"}, "star.star"),
        (star("Tử Vi", of="cung la"), "star.of"),
        ({"is": "branch", "in": ["Ty"]}, "branch.in"),
        ({"is": "branch", "in": []}, "branch.in"),
        ({"is": "moon_phase"}, "unsupported:moon_phase"),
    ]
    for node, problem in bad:
        assert c.check(node) == [problem], node
    deep: dict[str, Any] = star("Tử Vi")
    for _ in range(20):
        deep = {"not": deep}
    assert c.check(deep) == ["depth"]


def test_a_new_leaf_needs_no_change_elsewhere(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(ctx: Context, node: dict[str, Any]) -> Result:
        odd = ctx.facts.palace(ctx.here).branch % 2 == 1
        return Result(MATCH if odd is node["odd"] else NOT, (f"{ctx.here}.chi",))

    leaf = c.Leaf({"odd": lambda value: type(value) is bool}, run, lambda _: {"chinh_tinh"})
    monkeypatch.setitem(c.LEAVES, "parity", leaf)
    node = {"all": [{"is": "parity", "odd": True}, {"is": "sex", "sex": "male"}]}
    assert c.check(node) == [] and c.check({"is": "parity", "odd": 1}) == ["parity.odd"]
    ctx = Context(Facts(chart(EMPTY_CAREER)), "quan_loc")  # Hợi, an odd index.
    assert evaluate(node, ctx).truth is MATCH


def test_layer_and_groups_come_from_the_condition() -> None:
    plain = {"all": [star("Tử Vi"), {"is": "alone"}, {"is": "branch", "in": ["Tý"]}]}
    assert c.groups(plain) == {"chinh_tinh"} and c.layer(plain) == "khung"
    for extra, group in (
        (star("Văn Xương"), "phu_tinh"),
        (star("Kình Dương"), "sat_tinh"),
        ({"is": "hoa", "hoa": "Kỵ", "at": "here"}, "tu_hoa"),
        ({"is": "marker", "marker": "Tuần"}, "tuan_triet"),
        ({"is": "sex", "sex": "male"}, "ban_than"),
    ):
        mixed = {"all": [plain, {"not": extra}]}
        assert c.groups(mixed) == {"chinh_tinh", group} and c.layer(mixed) == "rieng"
