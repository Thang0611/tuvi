"""The free overview: facts of a chart next to the book statements they satisfy.

Code puts it together, so it reads the same while the AI is switched off. Every line names the
facts it rests on, every quotation its book and page. A statement the engine could not settle is
listed apart with the reason and is never presented as true for the chart.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from src.domain.knowledge.conditions import REASONS
from src.domain.knowledge.evidence import Evidence, Finding, Library, Unit, compatible
from src.domain.knowledge.facts import Facts, Palace, slug
from src.domain.rulesets import BUILTIN, RuleSet

# Facts about the person rather than a palace. Statements resting on these alone go together.
PERSON = ("ban_menh", "cuc", "menh_cuc")
_SOURCE = ("id", "title", "author", "authorship", "edition", "school")


def overview(
    chart: Mapping[str, Any],
    version: str | None,
    library: Library | None,
    reviews: Mapping[str, Mapping[str, str]] | None = None,
    ruleset: RuleSet = BUILTIN,
) -> dict[str, Any]:
    """version and library are None while no knowledge is served."""
    facts = Facts(chart)
    shelf = library or Library((), ())
    evidence = shelf.chart(facts, ("menh", "than"), ruleset)
    menh, than = facts.palace("menh"), facts.palace("than")
    about_person, about_palace = _split(evidence["menh"].matched)
    # With both in one palace the second section would only repeat the first.
    same = than is menh
    told = {
        item.unit["id"] for item in (*evidence["menh"].matched, *evidence["menh"].unknown) if same
    }
    sections = [
        _palace_section("menh", facts, menh, about_palace, evidence["menh"], reviews or {}, ()),
        _palace_section(
            "than", facts, than, evidence["than"].matched, evidence["than"], reviews or {}, told
        ),
        {
            "id": "menh_cuc",
            "palace": None,
            "facts": [_line(facts, ident) for ident in PERSON],
            "links": [],
            **_statements(facts, menh, about_person, reviews or {}),
            "open": [],
            "open_hidden": 0,
            "coverage": [],
        },
    ]
    return {
        "chart_version_id": chart["chart_version_id"],
        "rules_version": chart["rules_version"],
        "knowledge_version": version,
        "origin": "template",
        "sources": _books(chart, shelf),
        "sections": sections,
    }


def one_palace(
    chart: Mapping[str, Any],
    here: str,
    library: Library,
    reviews: Mapping[str, Mapping[str, str]] | None = None,
    ruleset: RuleSet = BUILTIN,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Any palace the way the overview shows Mệnh, and the books its statements come from."""
    facts = Facts(chart)
    evidence = library.palace(facts, here, ruleset)
    palace = facts.palace(here)
    section = _palace_section(here, facts, palace, evidence.matched, evidence, reviews or {}, ())
    named = {row["source"] for row in section["statements"]}
    return section, [book for book in _books(chart, library) if book["id"] in named]


def _books(chart: Mapping[str, Any], library: Library) -> list[dict[str, Any]]:
    return [
        {key: source[key] for key in _SOURCE}
        for source in library.sources.values()
        if compatible(source, chart["options"])
    ]


def _split(matched: Iterable[Finding]) -> tuple[list[Finding], list[Finding]]:
    person: list[Finding] = []
    palace: list[Finding] = []
    for item in matched:
        (person if set(item.facts) <= set(PERSON) else palace).append(item)
    return person, palace


def _palace_section(
    ident: str,
    facts: Facts,
    palace: Palace,
    matched: Iterable[Finding],
    evidence: Evidence,
    reviews: Mapping[str, Mapping[str, str]],
    told: Iterable[str],
) -> dict[str, Any]:
    told = set(told)
    unknown = [item for item in evidence.unknown if item.unit["id"] not in told]
    shown = [item for item in unknown if not item.unit["care"]]
    body = ident == "than"
    alone = body and palace.id == "menh"
    lines = [["than_cu"]] if body else []
    lines += [] if alone else [[fact] for fact in _own(facts, palace)]
    return {
        "id": ident,
        "palace": palace.id,
        "facts": [_line(facts, *line) for line in lines],
        "links": [] if alone else [_line(facts, *link) for link in _links(facts, palace)],
        **_statements(
            facts, palace, [item for item in matched if item.unit["id"] not in told], reviews
        ),
        # The nearest to a decision first.
        "open": [
            _quotation(item.unit)
            | {
                "reasons": [
                    {"text": REASONS[reason.code], "detail": reason.detail}
                    for reason in item.reasons
                ]
            }
            for item in sorted(shown, key=lambda item: len(item.reasons))
        ],
        "open_hidden": len(unknown) - len(shown),
        "coverage": []
        if alone
        else [
            {
                "group": group,
                "facts": len(item.facts),
                "cited": len(item.cited),
                "label": item.label,
            }
            for group, item in evidence.coverage.items()
            if item.facts
        ],
    }


# --- Lines about the chart


def _line(facts: Facts, *idents: str) -> dict[str, Any]:
    return {"text": ". ".join(facts.text(ident) for ident in idents), "facts": list(idents)}


def _own(facts: Facts, palace: Palace) -> list[str]:
    """Its place, major stars, transformations, Tuần and Triệt. The rest is on the chart."""
    small = {f"{palace.id}.sao.{slug(name)}" for name in palace.stars if name not in palace.majors}
    return [f"{palace.id}.chi", *(ident for ident in _held(facts, palace) if ident not in small)]


def _links(facts: Facts, palace: Palace) -> list[list[str]]:
    """The opposite palace, then the two of the trine, each with its major stars."""
    seats = [facts.palaces[(palace.branch + gap) % 12] for gap in (6, 4, 8)]
    return [[facts.link(palace, seat), f"{seat.id}.chinh_tinh"] for seat in seats]


# --- Statements of the books


def _quotation(unit: Unit) -> dict[str, Any]:
    return {key: unit[key] for key in ("id", "quote", "source", "pages", "path")}


def _statements(
    facts: Facts,
    palace: Palace,
    matched: Iterable[Finding],
    reviews: Mapping[str, Mapping[str, str]],
) -> dict[str, Any]:
    matched = list(matched)
    shown = [item for item in matched if not item.unit["care"]]
    held = _held(facts, palace)
    lent = _held(facts, facts.opposite(palace.id))
    rank = {name: at for at, name in enumerate(dict.fromkeys([*held.values(), *lent.values()]))}
    rows = []
    for item in shown:
        names = held | lent if item.borrowed else held
        rows.append(
            _quotation(item.unit)
            | {
                "about": next((names[ident] for ident in item.facts if ident in names), None),
                "facts": [
                    {"id": ident, "text": facts.text(ident)}
                    for ident in sorted(
                        item.facts, key=lambda ident: ident.partition(".")[0] != palace.id
                    )
                ],
                "general": item.general,
                "borrowed": item.borrowed,
                "partial": item.unit["partial"],
                "opposed": list(item.opposed),
                "expert": reviews.get(item.unit["id"]),
            }
        )
    # As the chart lists what the palace holds, and the narrower statement before the general.
    rows.sort(key=lambda row: (rank.get(row["about"], len(rank)), row["general"]))
    return {"statements": rows, "hidden": len(matched) - len(shown)}


def _held(facts: Facts, palace: Palace) -> dict[str, str]:
    """Fact IDs of what sits in a palace, by the name a reader sees on the chart."""
    here = palace.id
    stars = {f"{here}.sao.{slug(name)}": name for name in palace.stars}
    majors = {f"{here}.sao.{slug(name)}": name for name in palace.majors}
    return (
        (majors or {f"{here}.chinh_tinh": "Vô chính diệu"})
        | {
            f"{here}.hoa.{slug(kind)}": f"Hóa {kind}"
            for kind, seat in facts.hoa.items()
            if seat is palace
        }
        | {f"{here}.{slug(name)}": name for name in sorted(palace.markers or (), reverse=True)}
        | stars
    )
