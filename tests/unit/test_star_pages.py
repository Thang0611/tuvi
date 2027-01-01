"""The public star pages (apps/web/lib/stars.ts) must say what the engine does.

Each star carries its placement rule as data and the page words are generated from it. This
places every star by that data and compares the result with the engine, so the two cannot drift.
"""

import json
import re
from pathlib import Path

from src.domain import tuvi_rules as rules
from src.domain.rulesets import BUILTIN
from src.domain.tuvi_engine import Basis, _Chart, tu_vi_branch

SOURCE = Path(__file__).resolve().parents[2] / "apps/web/lib/stars.ts"
_FOUND = re.search(r"/\* du-lieu \*/(.*)/\* het-du-lieu \*/", SOURCE.read_text("utf-8"), re.S)
assert _FOUND
STARS = json.loads(_FOUND[1])
BY_NAME = {star["name"]: star for star in STARS}


def engine(basis: Basis) -> _Chart:
    chart = _Chart(basis, dict(rules.DEFAULT_OPTIONS), BUILTIN)
    chart.place()
    return chart


def position(name: str, chart: _Chart, done: dict[str, int]) -> int:
    if name in done:
        return done[name]
    place, basis = BY_NAME[name]["place"], chart.basis

    def of() -> int:
        return position(place["of"], chart, done)

    step = 1 if chart.forward else -1
    match place["t"]:
        case "tuvi":
            at = tu_vi_branch(chart.cuc, basis.day)
        case "mirror":
            at = 4 - of()
        case "offset":
            at = of() + place["k"]
        case "count":
            value = {"gio": basis.hour, "thang": basis.month - 1, "chi": chart.branch}[place["by"]]
            at = place["start"] + place["dir"] * value
        case "hoalinh":
            turn = step if place["which"] == "hoa" else -step
            at = place["table"][chart.branch] + turn * basis.hour
        case "day":
            at = of() + place["dir"] * (basis.day - 1) + place["shift"]
        case "table":
            at = place["table"][chart.stem if place["by"] == "can" else chart.branch]
        case "ring":
            at = of() + step * place["k"]
        case "from_palace":
            at = (chart.menh if place["of"] == "menh" else chart.than) + chart.branch
        case "palace":
            at = chart.menh + place["k"]
        case "dauquan":
            at = chart.branch - (basis.month - 1) + basis.hour
        case "fixed":
            at = place["at"]
    done[name] = at % 12
    return done[name]


def test_the_page_lists_exactly_the_stars_the_engine_places() -> None:
    chart = engine(Basis(1990, 1, 1, 0, True))
    assert set(BY_NAME) == set(chart.where)
    assert len(BY_NAME) == len(STARS)
    major = {name for name, _ in rules.TU_VI_GROUP + rules.THIEN_PHU_GROUP}
    assert {s["name"] for s in STARS if s["group"] in ("tu_vi", "thien_phu")} == major


def test_brightness_tables_are_the_engine_tables() -> None:
    assert {s["name"]: s["brightness"] for s in STARS if s["brightness"]} == rules.BRIGHTNESS


def test_the_palaces_named_in_words_are_the_ones_used() -> None:
    assert rules.PALACES[5][1] == "Nô Bộc"
    assert rules.PALACES[7][1] == "Tật Ách"
    assert {s["place"]["k"] for s in STARS if s["place"]["t"] == "palace"} == {5, 7}


def test_every_placement_rule_puts_the_star_where_the_engine_does() -> None:
    # Sixty years, every month, hour and sex; the day walks through 1..30 alongside.
    count = 0
    for year in range(1924, 1984):
        for month in range(1, 13):
            for hour in range(12):
                for male in (True, False):
                    count += 1
                    chart = engine(Basis(year, month, count % 30 + 1, hour, male))
                    done: dict[str, int] = {}
                    for name in BY_NAME:
                        assert position(name, chart, done) == chart.where[name], (name, chart.basis)
