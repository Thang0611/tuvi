"""Versioned rule sets: the built-in tables plus the named changes of one release.

A release never edits code. It stores a small document with the chosen options and the table
rows that differ from tuvi_rules, each written with stem, branch and star names so a person can
compare it with a book. Charts keep the version they were cast with.
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any

from src.domain import tuvi_rules as rules
from src.domain.lunar import BRANCHES, STEMS

VERSION_PATTERN = r"[A-Za-z0-9][A-Za-z0-9._-]{2,59}"
# Table name to the built-in row for each stem, as branch indexes.
_BY_STEM: dict[str, tuple[tuple[int, ...], ...]] = {
    "khoi_viet": rules.KHOI_VIET,
    "luu_ha": tuple((value,) for value in rules.LUU_HA),
    "thien_tru": tuple((value,) for value in rules.THIEN_TRU),
    "thien_quan": tuple((value,) for value in rules.THIEN_QUAN),
    "thien_phuc": tuple((value,) for value in rules.THIEN_PHUC),
}
TABLES = ("tu_hoa", *_BY_STEM, "brightness")
_HOA_STARS = {name for name, _ in (*rules.TU_VI_GROUP, *rules.THIEN_PHU_GROUP)} | {
    "Văn Xương",
    "Văn Khúc",
    "Tả Phù",
    "Hữu Bật",
}


class RuleError(ValueError):
    """A release document that must not be saved. field names the offending part."""

    def __init__(self, field: str) -> None:
        super().__init__(f"Invalid rule document: {field}")
        self.field = field


@dataclass(frozen=True)
class RuleSet:
    version: str
    options: Mapping[str, str]
    tu_hoa: Mapping[int, tuple[str, ...]] = field(default_factory=dict)
    by_stem: Mapping[str, Mapping[int, tuple[int, ...]]] = field(default_factory=dict)
    brightness: Mapping[str, str] = field(default_factory=dict)

    def hoa_row(self, stem: int, table: str) -> tuple[str, ...]:
        return self.tu_hoa.get(stem) or rules.TU_HOA[table][stem]

    def stem_row(self, table: str, stem: int) -> tuple[int, ...]:
        return self.by_stem.get(table, {}).get(stem) or _BY_STEM[table][stem]

    def brightness_row(self, star: str) -> str | None:
        return self.brightness.get(star) or rules.BRIGHTNESS.get(star)


BUILTIN = RuleSet(rules.RULES_VERSION, dict(rules.DEFAULT_OPTIONS))


def _rows(value: object, name: str, keys: tuple[str, ...]) -> dict[str, Any]:
    if type(value) is not dict or not value or not value.keys() <= set(keys):
        raise RuleError(f"tables.{name}")
    return value


def _names(row: object, size: int, allowed: set[str]) -> list[str] | None:
    if (
        type(row) is list
        and len(row) == size
        and all(type(item) is str and item in allowed for item in row)
        and len(set(row)) == size
    ):
        return row
    return None


def build(version: str, document: object) -> RuleSet:
    """Validate one release document completely. Any missing or odd field is an error."""
    if not re.fullmatch(VERSION_PATTERN, version) or version == rules.RULES_VERSION:
        raise RuleError("version")
    if type(document) is not dict or document.keys() != {"options", "tables"}:
        raise RuleError("document")
    options, tables = document["options"], document["tables"]
    if type(options) is not dict or options.keys() != rules.OPTIONS.keys():
        raise RuleError("options")
    for key, allowed in rules.OPTIONS.items():
        if options[key] not in allowed:
            raise RuleError(f"options.{key}")
    if type(tables) is not dict or not tables.keys() <= set(TABLES):
        raise RuleError("tables")

    tu_hoa: dict[int, tuple[str, ...]] = {}
    by_stem: dict[str, dict[int, tuple[int, ...]]] = {}
    brightness: dict[str, str] = {}
    for name, value in tables.items():
        if name == "brightness":
            for star, row in _rows(value, name, tuple(rules.BRIGHTNESS)).items():
                if type(row) is not str or not re.fullmatch("[MVĐBH]{12}", row):
                    raise RuleError(f"tables.{name}.{star}")
                brightness[star] = row
            continue
        for stem, row in _rows(value, name, STEMS).items():
            index = STEMS.index(stem)
            if name == "tu_hoa":
                stars = _names(row, 4, _HOA_STARS)
                if stars is None:
                    raise RuleError(f"tables.{name}.{stem}")
                tu_hoa[index] = tuple(stars)
            else:
                places = _names(row, len(_BY_STEM[name][0]), set(BRANCHES))
                if places is None:
                    raise RuleError(f"tables.{name}.{stem}")
                by_stem.setdefault(name, {})[index] = tuple(map(BRANCHES.index, places))
    return RuleSet(version, dict(options), tu_hoa, by_stem, brightness)


def digest(document: Mapping[str, Any]) -> str:
    canonical = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode()).hexdigest()


def _cells(ruleset: RuleSet) -> dict[tuple[str, str], list[str]]:
    """Every value a release can change, in names."""
    cells = {("options", key): [ruleset.options[key]] for key in rules.OPTIONS}
    table = ruleset.options["tu_hoa"]
    for index, stem in enumerate(STEMS):
        cells["tu_hoa", stem] = list(ruleset.hoa_row(index, table))
        for name in _BY_STEM:
            cells[name, stem] = [BRANCHES[item] for item in ruleset.stem_row(name, index)]
    for star in rules.BRIGHTNESS:
        cells["brightness", star] = list(ruleset.brightness_row(star) or "")
    return cells


def compare(before: RuleSet, after: RuleSet) -> list[dict[str, Any]]:
    """Rows whose effective value differs, including rows changed only through an option."""
    old, new = _cells(before), _cells(after)
    return [
        {"table": table, "row": row, "before": old[table, row], "after": new[table, row]}
        for table, row in old
        if old[table, row] != new[table, row]
    ]


def effective(ruleset: RuleSet) -> dict[str, dict[str, list[str]]]:
    """The full tables in names, for the editor form."""
    result: dict[str, dict[str, list[str]]] = {}
    for (table, row), value in _cells(ruleset).items():
        result.setdefault(table, {})[row] = value
    return result
