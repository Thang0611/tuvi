"""FR-31. Finding the names of a chart in text, first of all in the facts code writes itself."""

import pytest

from src.domain import tuvi_rules as rules
from src.domain.knowledge.facts import MAJORS, slug
from src.domain.knowledge.mentions import find, plain
from src.domain.knowledge.names import STARS
from src.domain.lunar import BRANCHES, STEMS
from tests.unit.test_knowledge_evidence import charts


def names(text: str) -> set[str]:
    return {name for mention in find(plain(text)) for name in mention.names}


def test_no_name_in_the_facts_of_a_chart_escapes() -> None:
    palaces = dict(rules.PALACES)
    seen: set[str] = set()
    for facts in charts(60, seed=11):
        for ident, text in facts.items():
            here, _, rest = ident.partition(".")
            kind, _, detail = rest.partition(".")
            found = names(text)
            seen.add(kind if here in palaces else ident)
            if here in palaces:
                assert f"cung {palaces[here]}" in found, text
            if kind == "sao":
                assert next(name for name in STARS if slug(name) == detail) in found, text
            elif kind == "chinh_tinh":
                assert found >= set(facts.palace(here).majors), text
            elif kind == "hoa":
                assert any(name.startswith("Hóa ") for name in found), text
            elif kind in ("tuan", "triet"):
                assert {"tuan": "Tuần", "triet": "Triệt"}[kind] in found, text
            elif kind == "chi" and here in palaces:
                assert f"chi {BRANCHES[facts.palace(here).branch]}" in found, text
            elif kind in ("tam_hop", "xung_chieu", "nhi_hop", "giap"):
                assert f"cung {palaces[detail]}" in found, text
            elif ident == "tuoi.can":
                assert f"can {facts.stem}" in found, text
            elif ident == "tuoi.chi":
                assert f"chi {facts.year}" in found, text
            elif ident == "ban_menh":
                assert f"hành {facts.element}" in found, text
            elif ident == "cuc":
                assert facts.cuc in found, text
            elif ident == "than_cu":
                assert facts.body is not None
                assert found >= {"cung Thân", f"cung {facts.body.name}"}, text
    assert seen >= {"sao", "chinh_tinh", "hoa", "tuan", "triet", "chi", "tuoi.can", "than_cu"}


def test_one_spelling_leaves_every_name_alone() -> None:
    for name in (*STARS, *STEMS, *BRANCHES, *(name for _, name in rules.PALACES)):
        assert plain(name) == name


@pytest.mark.parametrize("name", MAJORS)
def test_a_major_star_is_found_in_any_spelling(name: str) -> None:
    for form in (name, name.upper(), name.replace(" ", "  "), name.replace(" ", "-")):
        assert name in names(f"Bạn có {form} nên hay lo xa."), form


def test_a_short_name_keeps_every_meaning() -> None:
    assert names("Nhờ có Tướng, bạn được tin.") == {"Thiên Tướng", "Tướng Quân"}
    assert names("Bạn mệnh Hỏa nên hay vội.") == {"hành Hỏa"}
    assert names("Bạn có Hỏa nên hay vội.") == {"Hỏa Tinh", "hành Hỏa"}
    assert names("Bạn tuổi Quý nên hay lo xa.") == {"can Quý"}
    assert names("Cung Thân của bạn khá yên.") >= {"cung Thân"}


def test_a_name_that_is_both_a_star_and_a_palace() -> None:
    assert names("Cung Phúc Đức của bạn khá yên.") == {"cung Phúc Đức"}
    assert names("Sao Phúc Đức giúp bạn điềm đạm.") == {"Phúc Đức"}
    assert names("Nhờ Phúc Đức, bạn hay gặp người tốt.") == {"Phúc Đức", "cung Phúc Đức"}
    assert names("Bạn sống có phúc đức.") == set()


@pytest.mark.parametrize(
    "text",
    [
        "Người Việt Nam hay nói thương trường là chiến trường.",
        "Quý bạn đọc nên coi đây là gợi ý, thưa Quý vị.",
        "Văn hóa khoa học giúp bạn quen với việc đo đếm.",
        "Vận mệnh, số mệnh hay bản mệnh đều là cách nói.",
        "Thân thể khỏe thì đầu óc tỉnh táo.",
        "Mệnh lệnh khô khan không hợp với bạn.",
        "Tuần tới hay tuần sau đều được.",
        "Triệt để tiết kiệm không phải nét của bạn.",
        "Ý hay: “Cơ hội chỉ đến một lần”.",
        "Trong Tử Vi, đây chỉ là một góc nhìn.",
        "Quan niệm Tử Vi coi đó là một nét tính.",
    ],
)
def test_ordinary_sentences_hold_no_name(text: str) -> None:
    assert names(text) == set()
