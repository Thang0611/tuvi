"""The samples a visitor sees before typing anything are what the code writes for a made-up birth.

After the words change, run this file as a script to write the samples again.
"""

import json
from pathlib import Path

import pytest

from src.domain import tuvi_rules as rules
from src.domain.bat_tu import bat_tu
from src.domain.knowledge.facts import slug
from src.domain.luck import luck
from src.domain.points import _GROUPS, _ORDER, DEEP, book, nature

FOLDER = Path(__file__).resolve().parents[2] / "apps/web/lib/samples"
YEAR = 2027
BIRTH = {
    "calendar": "solar",
    "date": "1991-05-17",
    "is_leap_month": False,
    "zone": "Asia/Ho_Chi_Minh",
    "sex": "male",
    "time": {"kind": "exact", "local": "09:20"},
}


def stars() -> dict[str, object]:
    """What a star says in each palace, by the name of its page. Stars that speak together share the words."""
    keys = {star: slug(star) for star in _ORDER}
    keys.update({star: key for key, members in _GROUPS for star in members})
    told: dict[str, object] = {}
    for star, key in keys.items():
        palaces = [
            {
                "id": ident,
                "name": dict(rules.PALACES)[ident],
                **{
                    tone: {"title": words["ten"], "text": words["nhan"]}
                    for tone, words in book(ident)[key].items()
                },
            }
            for ident in DEEP
            if key in book(ident)
        ]
        told[slug(star).replace("_", "-")] = {
            "nature": nature(star) if star in _ORDER else None,
            "with": [other for other, same in keys.items() if same == key and other != star],
            "palaces": palaces,
        }
    return told


def samples() -> dict[str, object]:
    year = luck({**BIRTH, "year": YEAR})
    pillars = bat_tu({**BIRTH, "system": "bat_tu", "target_year": YEAR})
    first = pillars["reading"]["parts"][0]
    return {
        "year": {key: year[key] for key in ("year", "can_chi", "age", "reading")},
        "pillars": {
            "pillars": [
                {
                    key: item[key]
                    for key in ("key", "stem", "branch", "stem_element", "branch_element")
                }
                for item in pillars["pillars"]
            ],
            "elements": [
                {key: item[key] for key in ("element", "visible", "hidden")}
                for item in pillars["elements"]
            ],
            "told": {key: first[key] for key in ("title", "text", "example", "tip")},
            "now": {key: pillars["reading"]["year"][key] for key in ("title", "text", "tip")},
        },
        "stars": stars(),
        "natures": {slug(star).replace("_", "-"): nature(star) for star in _ORDER},
    }


@pytest.mark.parametrize("name", ["year", "pillars", "stars", "natures"])
def test_sample_is_what_the_code_writes(name: str) -> None:
    assert json.loads((FOLDER / f"{name}.json").read_text("utf-8")) == samples()[name]


if __name__ == "__main__":
    for name, data in samples().items():
        (FOLDER / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8"
        )
