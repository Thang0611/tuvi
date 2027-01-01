"""S15 and S17 rules of a circle: who may sit in it and what may be seen of it."""

from dataclasses import dataclass
from typing import Any, Final
from uuid import UUID

from src.application.profiles import Profile, ProfileError, invalid, text_input
from src.application.share import shown
from src.domain.lunar import year_stem_branch
from src.domain.pairing import Person, pairs

# The roles of each context. Their words are in apps/web/lib/circles.ts.
ROLES: Final[dict[str, tuple[str, ...]]] = {
    "tinh_yeu": ("nguoi_yeu",),
    "doi_tac": ("doi_tac",),
    "quan_ly": ("quan_ly", "cong_su"),
    "dong_nghiep": ("dong_nghiep",),
    "gia_dinh": ("cha_me", "con", "anh_chi_em", "vo_chong", "nguoi_than"),
    "ban_be": ("ban",),
}
SEATS: Final = (2, 5)
# New circles of one account between two midnights in Vietnam.
DAILY: Final = 10
INVITE_DAYS: Final = 7
# What a person agrees to when taking a seat. The words are on the page /loi-moi, and other words
# need another version.
NOTICE: Final = "circle-v1"
SCORE_NOTE: Final = (
    "Chưa chấm điểm vì chưa có bộ trọng số nào được duyệt. Phần dưới chỉ liệt kê dữ kiện."
)


@dataclass(frozen=True)
class Seat:
    """A seat asked for: a profile of the creator, or an invitation named by a label."""

    role: str
    profile: UUID | None
    label: str | None


def new_circle(data: dict[str, Any]) -> tuple[str, list[Seat]]:
    """profile_id arrives here already parsed into a UUID."""
    context, asked = data["context"], data["seats"]
    # The creator has to state that they may use these charts.
    if data["permitted"] is not True or not isinstance(context, str) or context not in ROLES:
        raise invalid()
    most = 2 if context == "tinh_yeu" else SEATS[1]
    if not isinstance(asked, list) or not SEATS[0] <= len(asked) <= most:
        raise invalid()
    seats = []
    for one in asked:
        if not isinstance(one, dict) or one.keys() not in (
            {"role", "profile_id"},
            {"role", "label"},
        ):
            raise invalid()
        if one["role"] not in ROLES[context]:
            raise invalid()
        label = None
        if "label" in one:
            label = text_input(one["label"])
            if len(label) > 30:
                raise invalid()
        seats.append(Seat(one["role"], one.get("profile_id"), label))
    own = [seat.profile for seat in seats if seat.profile is not None]
    if len(own) != len(set(own)):
        raise ProfileError(409, "DUPLICATE_PROFILE")
    return context, seats


@dataclass(frozen=True)
class Member:
    """A seat as stored. profile is None once it is deleted, withdrawn or not chosen yet."""

    seat: int
    role: str
    state: str
    mine: bool
    label: str | None
    expires_at: str | None
    expired: bool
    profile: Profile | None

    def now(self) -> str:
        """The state as of this read."""
        if self.state == "accepted" and self.profile is None:
            return "withdrawn"
        if self.state == "invited" and self.expired:
            return "expired"
        return self.state


def status(closed: bool, states: list[str]) -> str:
    if closed:
        return "closed"
    for state, said in (
        ("withdrawn", "withdrawn"),
        ("declined", "declined"),
        ("expired", "expired"),
        ("invited", "waiting"),
    ):
        if state in states:
            return said
    return "ready"


def _person(seat: int, profile: Profile) -> tuple[Person, dict[str, Any]]:
    chart = shown(profile, name=True, birth=False)
    stem, branch = year_stem_branch(profile.values["chart"]["basis"]["lunar_year"])
    return Person(seat, stem, branch, tuple(chart["palaces"])), {"seat": seat, **chart}


def view(context: str, creator: bool, closed: bool, members: list[Member]) -> dict[str, Any]:
    """Charts and facts are there only while every seat is taken and still agrees."""
    state = status(closed, [member.now() for member in members])
    people = []
    if state == "ready":
        people = [_person(m.seat, m.profile) for m in members if m.profile is not None]
    seats = []
    for member in members:
        now = member.now()
        # A name is part of the comparison. Without one, people see their own alone.
        named = member.profile is not None and (state == "ready" or member.mine)
        seats.append(
            {
                "seat": member.seat,
                "role": member.role,
                "state": now,
                "mine": member.mine,
                "label": member.label if creator or member.mine else None,
                "name": member.profile.values["name"] if named and member.profile else None,
                "expires_at": member.expires_at if now == "invited" else None,
            }
        )
    return {
        "status": state,
        "seats": seats,
        "charts": [chart for _, chart in people],
        "pairs": pairs([person for person, _ in people], context),
        "score": None,
        "score_note": SCORE_NOTE,
    }
