"""FR-74. Release documents, their effect on charts, and the sample run."""

import json
from typing import Any

import pytest

from src.domain import rule_samples, rulesets
from src.domain import tuvi_rules as rules
from src.domain.chart import build_chart
from src.domain.periods import for_year
from src.domain.rulesets import BUILTIN, RuleError, build, compare
from tests.unit.test_db_foundation import ROOT

SOLAR = json.loads((ROOT / "contracts/examples/preview-solar.json").read_text())
NHAM = ["Thiên Lương", "Tử Vi", "Tả Phù", "Vũ Khúc"]


def document(**tables: Any) -> dict[str, Any]:
    return {"options": dict(rules.DEFAULT_OPTIONS), "tables": tables}


def test_change_is_named_and_moves_only_what_it_says() -> None:
    changed = build("sach-1", document(luu_ha={"Đinh": ["Thìn"]}, tu_hoa={"Nhâm": NHAM}))
    assert compare(BUILTIN, changed) == [
        {"table": "luu_ha", "row": "Đinh", "before": ["Thân"], "after": ["Thìn"]},
        {"table": "tu_hoa", "row": "Nhâm", "before": list(rules.TU_HOA["vn"][8]), "after": NHAM},
    ]
    birth = SOLAR | {"date": "1987-06-15", "target_year": 2027}  # Đinh Mão
    old, new = build_chart(birth), build_chart(birth, changed)
    where = [
        {s["name"]: p["branch"] for p in facts["palaces"] for s in p["stars"]}
        for facts in (old, new)
    ]
    assert (where[0].pop("Lưu Hà"), where[1].pop("Lưu Hà")) == ("Thân", "Thìn")
    assert where[0] == where[1]
    assert (old["rules_version"], new["rules_version"]) == (rules.RULES_VERSION, "sach-1")


def test_period_uses_the_table_the_chart_was_cast_with() -> None:
    changed = build("sach-1", document(tu_hoa={"Nhâm": NHAM}))
    facts = build_chart(SOLAR, changed)
    # 2032 is a Nhâm Tý year.
    khoa = [
        next(
            item["star"] for item in for_year(facts, 2032, ruleset)["hoa"] if item["type"] == "Khoa"
        )
        for ruleset in (changed, BUILTIN)
    ]
    assert khoa == ["Tả Phù", "Thiên Phủ"]
    layer = for_year(facts, 2032, changed)
    assert layer["version"] == "sach-1" and layer["period_id"] == "sach-1-2032"


def test_option_change_appears_as_changed_rows() -> None:
    chosen = {"options": {"tu_hoa": "trung_chau", "hoa_linh": "vn"}, "tables": {}}
    assert [(c["table"], c["row"]) for c in compare(BUILTIN, build("dai-loan", chosen))] == [
        ("options", "tu_hoa"),
        ("tu_hoa", "Canh"),
        ("tu_hoa", "Nhâm"),
    ]


@pytest.mark.parametrize(
    ("version", "doc", "field"),
    [
        (rules.RULES_VERSION, document(), "version"),
        ("a b", document(), "version"),
        ("sach-1", {"tables": {}}, "document"),
        ("sach-1", document() | {"note": "x"}, "document"),
        ("sach-1", {"options": {"tu_hoa": "vn"}, "tables": {}}, "options"),
        (
            "sach-1",
            {"options": {"tu_hoa": "vn", "hoa_linh": "x"}, "tables": {}},
            "options.hoa_linh",
        ),
        ("sach-1", document(sao_la={"Giáp": ["Tý"]}), "tables"),
        ("sach-1", document(tu_hoa={}), "tables.tu_hoa"),
        ("sach-1", document(tu_hoa={"Nham": NHAM}), "tables.tu_hoa"),
        ("sach-1", document(tu_hoa={"Nhâm": NHAM[:3]}), "tables.tu_hoa.Nhâm"),
        ("sach-1", document(tu_hoa={"Nhâm": [*NHAM[:3], "Tử Vi"]}), "tables.tu_hoa.Nhâm"),
        ("sach-1", document(tu_hoa={"Nhâm": [*NHAM[:3], "Hỏa Tinh"]}), "tables.tu_hoa.Nhâm"),
        ("sach-1", document(luu_ha={"Đinh": ["Thin"]}), "tables.luu_ha.Đinh"),
        ("sach-1", document(khoi_viet={"Canh": ["Ngọ"]}), "tables.khoi_viet.Canh"),
        ("sach-1", document(brightness={"Thất Sát": "MMMMMMMMMMM"}), "tables.brightness.Thất Sát"),
        ("sach-1", document(brightness={"Thất Sát": ["M"] * 12}), "tables.brightness.Thất Sát"),
    ],
)
def test_incomplete_or_unknown_values_are_refused(version: str, doc: Any, field: str) -> None:
    with pytest.raises(RuleError) as caught:
        build(version, doc)
    assert caught.value.field == field


def test_effective_tables_can_be_sent_back_unchanged() -> None:
    tables = rulesets.effective(BUILTIN)
    tables.pop("options")
    whole: dict[str, Any] = {
        name: {key: "".join(row) if name == "brightness" else row for key, row in rows.items()}
        for name, rows in tables.items()
    }
    assert compare(BUILTIN, build("nguyen-ban", document(**whole))) == []


def test_sample_slices_add_up_and_count_affected_charts() -> None:
    changed = build("sach-1", document(luu_ha={"Đinh": ["Thìn"]}))
    parts = [rule_samples.run(changed, BUILTIN, start, 60) for start in range(0, 240, 60)]
    assert [part["done"] for part in parts] == [60] * 4
    assert not any(part["failures"] for part in parts)
    # The inputs cover the sixty-year cycle four times, so about a tenth have a Đinh year.
    assert sum(part["changed"] for part in parts) == sum(
        part["impact"].get("Vị trí Lưu Hà", 0) for part in parts
    )
    assert 20 <= sum(part["changed"] for part in parts) <= 28
    same = rule_samples.run(BUILTIN, BUILTIN, 0, 240)
    assert (same["changed"], same["impact"], same["failures"]) == (0, {}, [])


def test_approved_answer_decides_and_a_broken_input_fails() -> None:
    # Values below are placeholders for the mechanism, not verified answers.
    actual = build_chart(SOLAR)
    luu_ha = next(
        p["branch"] for p in actual["palaces"] for s in p["stars"] if s["name"] == "Lưu Hà"
    )
    good = {"id": "A1", "input": SOLAR, "expected": {"stars": {"Lưu Hà": luu_ha}}}
    bad = good | {"id": "A2", "expected": {"stars": {"Lưu Hà": "?"}, "heaven": {"cuc": "?"}}}
    broken = {"id": "A3", "input": SOLAR | {"date": "2023-02-30"}}
    result = rule_samples.run(BUILTIN, BUILTIN, 0, 10, (good, bad, broken))
    assert result["failures"][0] == {"id": "A2", "fields": ["stars.Lưu Hà", "heaven.cuc"]}
    assert result["failures"][1]["id"] == "A3" and result["done"] == 3
