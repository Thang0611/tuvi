"""What a shared link shows, and for how long. Everything else of a profile stays with its owner."""

from typing import Any

from src.application.profiles import Profile, ProfileError, invalid

DAYS = (1, 7, 30)
# Links that are open at the same time, for one account.
MOST = 20


def days(value: object) -> int:
    if type(value) is not int or value not in DAYS:
        raise invalid()
    return value


def choice(value: object) -> bool:
    if type(value) is not bool:
        raise invalid()
    return value


def shown(profile: Profile, *, name: bool, birth: bool) -> dict[str, Any]:
    """Palaces and major stars. No minor stars, periods, articles, questions or files."""
    chart = profile.values["chart"]
    if chart is None or "options" not in chart:
        raise ProfileError(404, "NOT_FOUND")
    return {
        "name": profile.values["name"] if name else None,
        "birth_date": profile.values["birth_date"] if birth else None,
        "status": chart["status"],
        "rules_version": chart["rules_version"],
        "palaces": [
            {
                "id": palace["id"],
                "name": palace["name"],
                "branch": palace["branch"],
                "body": palace["body"],
                "stars": [
                    {"name": star["name"], "brightness": star["brightness"]}
                    for star in palace["stars"]
                    if star["kind"] == "major"
                ],
            }
            for palace in chart["palaces"]
        ],
    }
