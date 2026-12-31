"""Sample run for a rule release. Structural checks, approved answers, and impact on charts.

The generated inputs only show that a release casts valid charts and how many charts it
changes. They are not answers. Correctness comes solely from APPROVED, which holds answers
taken from a source the owner designated; never fill it from engine output.
"""

from collections import Counter
from collections.abc import Sequence
from typing import Any

from src.domain.chart import build_chart, validate_chart
from src.domain.rulesets import RuleSet
from src.domain.tuvi_engine import period

# Each entry: {"id", "source", "input", "expected": {"stars": {name: branch},
# "hoa": {type: star}, "heaven": {key: text}}}. Empty until the first book check (QA-01).
APPROVED: tuple[dict[str, Any], ...] = ()


def _generated() -> tuple[dict[str, Any], ...]:
    # The sixty-year cycle, both sexes, two birth hours each. 23:30 covers the late Tý hour.
    items = []
    for index in range(240):
        cycle, variant = index % 60, index // 60
        year, hour = 1940 + cycle, (index * 5 + variant * 2) % 24
        items.append(
            {
                "id": f"M{index + 1:03d}",
                "input": {
                    "calendar": "solar",
                    "date": f"{year}-{(index * 7) % 12 + 1:02d}-{(index * 11) % 28 + 1:02d}",
                    "is_leap_month": False,
                    "time": {"kind": "exact", "local": f"{hour:02d}:30"},
                    "zone": "Asia/Ho_Chi_Minh",
                    "sex": ("male", "female")[variant % 2],
                    "target_year": 2027,
                    "system": "tuvi",
                },
            }
        )
    return tuple(items)


GENERATED = _generated()
SAMPLES = (*GENERATED, *APPROVED)


def _places(facts: dict[str, Any]) -> dict[str, str]:
    return {
        star["name"]: palace["branch"] for palace in facts["palaces"] for star in palace["stars"]
    }


def _mismatches(facts: dict[str, Any], expected: dict[str, dict[str, str]]) -> list[str]:
    actual = {
        "stars": _places(facts),
        "hoa": {item["type"]: item["star"] for item in facts["tu_hoa"]["natal"]},
        "heaven": facts["heaven"],
    }
    return [
        f"{group}.{key}"
        for group, values in expected.items()
        for key, value in values.items()
        if actual[group].get(key) != value
    ]


def _changes(old: dict[str, Any], new: dict[str, Any]) -> set[str]:
    """What a reader of this chart would see change."""
    changed: set[str] = set()
    before, after = _places(old), _places(new)
    changed.update(f"Vị trí {name}" for name in before if before[name] != after[name])
    for left, right in zip(old["palaces"], new["palaces"], strict=True):
        shine = {star["name"]: star["brightness"] for star in left["stars"]}
        changed.update(
            f"Độ sáng {star['name']}"
            for star in right["stars"]
            if star["name"] in shine and shine[star["name"]] != star["brightness"]
        )
        if left["flights"] != right["flights"]:
            changed.add("Phi hóa")
    for left, right in zip(old["tu_hoa"]["natal"], new["tu_hoa"]["natal"], strict=True):
        if left["star"] != right["star"]:
            changed.add(f"Hóa {left['type']} năm sinh")
    return changed


def run(
    candidate: RuleSet,
    baseline: RuleSet,
    start: int,
    count: int,
    samples: Sequence[dict[str, Any]] = SAMPLES,
) -> dict[str, Any]:
    """Check a slice. The caller adds slices together, so a restart resumes where it stopped."""
    failures: list[dict[str, Any]] = []
    impact: Counter[str] = Counter()
    changed = 0
    batch = samples[start : start + count]
    for sample in batch:
        try:
            facts = build_chart(sample["input"], candidate)
            validate_chart(facts)
            period(facts, sample["input"]["target_year"], candidate)
        except (KeyError, StopIteration, TypeError, ValueError) as error:
            failures.append({"id": sample["id"], "fields": [type(error).__name__]})
            continue
        if wrong := _mismatches(facts, sample.get("expected", {})):
            failures.append({"id": sample["id"], "fields": wrong})
        differences = _changes(build_chart(sample["input"], baseline), facts)
        changed += bool(differences)
        impact.update(differences)
    return {
        "done": len(batch),
        "failures": failures,
        "changed": changed,
        "impact": dict(impact),
    }
