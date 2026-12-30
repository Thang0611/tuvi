"""Chart snapshot for one birth input: engine facts plus the birth block shown with them."""

import re
from typing import Any

from src.domain import lunar
from src.domain.calendar import CALENDAR_VERSION, CONVENTIONS, CalendarError, resolve
from src.domain.rulesets import BUILTIN, RuleSet
from src.domain.tuvi_engine import MAX_AGE, cast
from src.domain.tuvi_rules import (
    HOA_TYPES,
    OPTIONS,
    PALACES,
    RULES_VERSION,
    THIEN_PHU_GROUP,
    TU_VI_GROUP,
)

__all__ = ["RULES_VERSION", "build_chart", "relations", "supports", "validate_chart"]

_BRANCHES = "Tý Sửu Dần Mão Thìn Tỵ Ngọ Mùi Thân Dậu Tuất Hợi".split()
_INPUT_KEYS = ("calendar", "date", "lunar", "is_leap_month", "time", "zone", "sex", "system")
_MARKERS = {"Tuần", "Triệt", "Vô chính diệu"}
_MAJORS = [name for name, _ in (*TU_VI_GROUP, *THIEN_PHU_GROUP)]


def relations(positions: dict[str, str]) -> dict[str, tuple[list[str], str]]:
    """For each palace ID, return its two trine peers and the opposite palace."""
    if positions.keys() != set(_BRANCHES) or len(set(positions.values())) != 12:
        raise ValueError("Expected one distinct palace per branch")
    ring = [positions[branch] for branch in _BRANCHES]
    return {
        ident: ([ring[(i + 4) % 12], ring[(i + 8) % 12]], ring[(i + 6) % 12])
        for i, ident in enumerate(ring)
    }


def supports(birth: dict[str, Any]) -> bool:
    """A chart needs a valid birth date and a known birth hour."""
    if type(birth) is not dict:
        return False
    try:
        return resolve(birth).basis is not None
    except CalendarError:
        return False


def build_chart(birth: dict[str, Any], ruleset: RuleSet = BUILTIN) -> dict[str, Any]:
    try:
        resolved = resolve(birth)
    except CalendarError:
        raise ValueError("Unsupported chart input") from None
    if resolved.basis is None:
        raise ValueError("Unsupported chart input")
    facts = cast(
        resolved.basis,
        birth["target_year"],
        calendar_version=CALENDAR_VERSION,
        ruleset=ruleset,
    )
    basis, day = resolved.basis, resolved.chart_civil
    year = lunar.year_stem_branch(basis.lunar_year)
    month = lunar.month_stem_branch(basis.lunar_year, basis.month)
    day_pillar = lunar.day_stem_branch(day)
    entered = resolved.lunar
    facts["birth"] = {
        # The entered input, kept so the snapshot can be recomputed and checked when read.
        "input": {key: birth[key] for key in _INPUT_KEYS if key in birth},
        "solar": resolved.civil.isoformat(),
        "lunar": {
            "year": entered.year,
            "month": entered.month,
            "day": entered.day,
            "is_leap_month": entered.leap,
        },
        "hour_branch": lunar.BRANCHES[basis.hour],
        "time_precision": resolved.precision,
        "pillars": {
            "year": lunar.label(*year),
            "month": lunar.label(*month),
            "day": lunar.label(*day_pillar),
            "hour": lunar.label(lunar.hour_stem(day_pillar[0], basis.hour), basis.hour),
        },
        "conventions": dict(CONVENTIONS),
        "notes": list(resolved.warnings[1:]),
    }
    return facts


def _text(value: object) -> bool:
    return type(value) is str and bool(value.strip())


def _int(value: object, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def _record(value: object, keys: set[str]) -> dict[str, Any]:
    if type(value) is not dict or value.keys() != keys:
        raise ValueError
    return value


def _birth(block: dict[str, Any]) -> None:
    given = block["input"]
    if type(given) is not dict or given.get("calendar") not in ("solar", "lunar"):
        raise ValueError
    dated = {"date", "is_leap_month"} if given["calendar"] == "solar" else {"lunar"}
    _record(given, {"calendar", "time", "zone", "sex", "system"} | dated)
    lunar_date = _record(block["lunar"], {"year", "month", "day", "is_leap_month"})
    pillars = _record(block["pillars"], {"year", "month", "day", "hour"})
    conventions, notes = block["conventions"], block["notes"]
    if not (
        type(block["solar"]) is str
        and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", block["solar"])
        and _int(lunar_date["year"], lunar.MIN_YEAR, lunar.MAX_YEAR)
        and _int(lunar_date["month"], 1, 12)
        and _int(lunar_date["day"], 1, 30)
        and type(lunar_date["is_leap_month"]) is bool
        and block["hour_branch"] in _BRANCHES
        and block["time_precision"] in ("exact", "estimated", "branch")
        and all(_text(item) for item in pillars.values())
        and type(conventions) is dict
        and all(_text(key) and _text(item) for key, item in conventions.items())
        and type(notes) is list
        and all(_text(note) for note in notes)
    ):
        raise ValueError


def _stars(palace: dict[str, Any]) -> list[dict[str, Any]]:
    stars = palace["stars"]
    if type(stars) is not list:
        raise ValueError
    for star in stars:
        _record(star, {"name", "kind", "brightness", "nature", "ring", "hoa"})
        major = star["kind"] == "major"
        if not (
            _text(star["name"])
            and star["kind"] in ("major", "minor")
            and (star["brightness"] is None or _text(star["brightness"]))
            and star["nature"] in ("good", "bad")
            and star["ring"] in (None, "thai_tue", "bac_si")
            and star["hoa"] in (None, *HOA_TYPES)
            and (not major or (star["brightness"] is not None and star["ring"] is None))
        ):
            raise ValueError
    # Each of the two rings puts exactly one star in every palace.
    if sorted(star["ring"] for star in stars if star["ring"]) != ["bac_si", "thai_tue"]:
        raise ValueError
    markers = palace["markers"]
    if (
        type(markers) is not list
        or len(set(map(str, markers))) != len(markers)
        or not set(map(str, markers)) <= _MARKERS
        or ("Vô chính diệu" in markers) is any(star["kind"] == "major" for star in stars)
    ):
        raise ValueError
    return stars


def _check(facts: dict[str, Any]) -> None:
    _record(
        facts,
        {
            "is_example",
            "status",
            "rules_version",
            "calendar_version",
            "target_year",
            "options",
            "basis",
            "birth",
            "heaven",
            "palaces",
            "tu_hoa",
        },
    )
    options = _record(facts["options"], set(OPTIONS))
    basis = _record(facts["basis"], {"lunar_year", "month", "day", "hour", "sex"})
    heaven = _record(
        facts["heaven"],
        {
            "can_chi",
            "polarity",
            "nap_am",
            "cuc",
            "menh_lord",
            "than_lord",
            "menh_cuc",
            "direction",
            "age",
        },
    )
    if not (
        facts["is_example"] is False
        and facts["status"] in ("unverified", "verified")
        and all(
            type(facts[key]) is str and re.fullmatch(r"[A-Za-z0-9._-]{1,100}", facts[key])
            for key in ("rules_version", "calendar_version")
        )
        and _int(facts["target_year"], lunar.MIN_YEAR, lunar.MAX_YEAR)
        and all(options[key] in allowed for key, allowed in OPTIONS.items())
        and _int(basis["lunar_year"], lunar.MIN_YEAR, lunar.MAX_YEAR)
        and _int(basis["month"], 1, 12)
        and _int(basis["day"], 1, 30)
        and _int(basis["hour"], 0, 11)
        and basis["sex"] in ("male", "female")
        and all(_text(item) for key, item in heaven.items() if key != "age")
        and heaven["direction"] in ("forward", "reverse")
        and type(heaven["age"]) is int
        and heaven["age"] == facts["target_year"] - basis["lunar_year"] + 1
        and 1 <= heaven["age"] <= MAX_AGE
    ):
        raise ValueError
    _birth(
        _record(
            facts["birth"],
            {
                "input",
                "solar",
                "lunar",
                "hour_branch",
                "time_precision",
                "pillars",
                "conventions",
                "notes",
            },
        )
    )

    palaces = facts["palaces"]
    if type(palaces) is not list or len(palaces) != 12:
        raise ValueError
    names = dict(PALACES)
    placed: dict[str, tuple[str, str | None]] = {}
    majors = []
    for palace, branch in zip(palaces, _BRANCHES, strict=True):
        _record(
            palace,
            {
                "id",
                "name",
                "branch",
                "stem",
                "body",
                "stars",
                "markers",
                "trine",
                "opposite",
                "life_stage",
                "major_period",
                "flights",
            },
        )
        span = _record(palace["major_period"], {"start_age", "end_age"})
        flights = palace["flights"]
        if not (
            palace["branch"] == branch
            and type(palace["id"]) is str
            and names.get(palace["id"]) == palace["name"]
            and palace["stem"] in lunar.STEMS
            and type(palace["body"]) is bool
            and _text(palace["life_stage"])
            and _int(span["start_age"], 1, 200)
            and span["end_age"] == span["start_age"] + 9
            and type(flights) is list
            and len(flights) == 4
        ):
            raise ValueError
        for flight, kind in zip(flights, HOA_TYPES, strict=True):
            _record(flight, {"type", "star", "to"})
            if flight["type"] != kind or not _text(flight["star"]) or flight["to"] not in names:
                raise ValueError
        for star in _stars(palace):
            if star["name"] in placed:
                raise ValueError
            placed[star["name"]] = (palace["id"], star["hoa"])
            if star["kind"] == "major":
                majors.append(star["name"])
    related = relations({palace["branch"]: palace["id"] for palace in palaces})
    if (
        sum(palace["body"] for palace in palaces) != 1
        or sorted(majors) != sorted(_MAJORS)
        or any(
            type(palace["trine"]) is not list
            or (palace["trine"], palace["opposite"]) != related[palace["id"]]
            for palace in palaces
        )
    ):
        raise ValueError

    tu_hoa = _record(facts["tu_hoa"], {"table", "natal", "origin"})
    natal = tu_hoa["natal"]
    if (
        tu_hoa["table"] != options["tu_hoa"]
        or tu_hoa["origin"] not in names
        or type(natal) is not list
        or len(natal) != 4
    ):
        raise ValueError
    for item, kind in zip(natal, HOA_TYPES, strict=True):
        _record(item, {"type", "star", "palace_id"})
        if item["type"] != kind or placed.get(item["star"]) != (item["palace_id"], kind):
            raise ValueError
    if sum(hoa is not None for _, hoa in placed.values()) != 4:
        raise ValueError


def validate_chart(facts: dict[str, Any]) -> None:
    """Check the shape and internal consistency of a snapshot without recomputing it.

    A stored snapshot keeps the rules it was cast with, so it must stay readable after the
    rule tables change. The version check against the stored row is done by the caller.
    """
    try:
        _check(facts)
    except KeyError, TypeError, ValueError:
        raise ValueError("Invalid chart snapshot") from None
