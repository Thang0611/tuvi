"""PostgreSQL transactions for the circles of S15 and S17. Call with an authenticated DB session.

Every read joins each seat to its profile again, so a withdrawal or a deletion counts at once.
"""

import json
import secrets
from datetime import datetime
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.circle import DAILY, INVITE_DAYS, NOTICE, Member, Seat, status, view
from src.application.profiles import Profile, ProfileError

LISTED = 100
# Midnight in Vietnam that began today.
TODAY = """date_trunc('day', clock_timestamp() AT TIME ZONE 'Asia/Ho_Chi_Minh')
    AT TIME ZONE 'Asia/Ho_Chi_Minh'"""
# A circle its creator deleted is gone for everybody.
THERE = """c.closed_reason IS DISTINCT FROM 'owner' AND (c.owner_id=:me OR EXISTS (
    SELECT FROM tuvi.circle_members m WHERE m.circle_id=c.id AND m.owner_id=:me))"""


def _hash(token: str) -> bytes:
    return sha256(token.encode()).digest()


def _missing() -> ProfileError:
    return ProfileError(404, "NOT_FOUND")


async def create(
    db: AsyncSession, owner: UUID, context: str, seats: list[Seat], key: str
) -> dict[str, Any]:
    """The caller has already read every own profile of the seats."""
    # One at a time for each account, or two requests would both take the last turn of the day.
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(cast(:owner AS text), 71018))"),
        {"owner": owner},
    )
    # Deleted circles are kept until their day is over, so that deleting gives no turn back.
    await db.execute(
        text(f"""
            DELETE FROM tuvi.circles
            WHERE owner_id=:owner AND closed_reason='owner' AND created_at < {TODAY}
        """),
        {"owner": owner},
    )
    made = await db.scalar(
        text(f"SELECT count(*) FROM tuvi.circles WHERE owner_id=:owner AND created_at >= {TODAY}"),
        {"owner": owner},
    )
    if made is not None and made >= DAILY:
        raise ProfileError(429, "TOO_MANY_CIRCLES")
    ident = await db.scalar(
        text("INSERT INTO tuvi.circles(owner_id,context) VALUES (:owner,:context) RETURNING id"),
        {"owner": owner, "context": context},
    )
    invitations = []
    for number, seat in enumerate(seats, 1):
        if seat.profile is not None:
            await db.execute(
                text("""
                    INSERT INTO tuvi.circle_members(circle_id,seat,profile_id,owner_id,role,state,
                        notice_version,decided_at)
                    VALUES (:circle,:seat,:profile,:owner,:role,'accepted',:notice,
                        clock_timestamp())
                """),
                {
                    "circle": ident,
                    "seat": number,
                    "profile": seat.profile,
                    "owner": owner,
                    "role": seat.role,
                    "notice": NOTICE,
                },
            )
            continue
        token = secrets.token_hex(32)
        expires = await db.scalar(
            text("""
                INSERT INTO tuvi.circle_members(circle_id,seat,role,label,invite_hash,
                    invite_expires_at,state)
                VALUES (:circle,:seat,:role,tuvi.profile_encrypt(:label,:key),:hash,
                    clock_timestamp()+make_interval(days=>:days),'invited')
                RETURNING invite_expires_at
            """),
            {
                "circle": ident,
                "seat": number,
                "role": seat.role,
                "label": seat.label,
                "key": key,
                "hash": _hash(token),
                "days": INVITE_DAYS,
            },
        )
        assert expires is not None
        invitations.append({"seat": number, "token": token, "expires_at": expires.isoformat()})
    return {"id": str(ident), "invitations": invitations}


def _member(row: Row[Any], me: UUID) -> Member:
    profile = None
    if row.data is not None:
        profile = Profile(row.profile_id, row.profile_created_at, json.loads(row.data))
    expires: datetime | None = row.invite_expires_at
    return Member(
        seat=row.seat,
        role=row.role,
        state=row.state,
        mine=row.owner_id == me,
        label=row.label,
        expires_at=expires.isoformat() if expires else None,
        expired=row.expired,
        profile=profile,
    )


# A seat counts a profile only while that is alive and belongs to the account that put it there.
ALIVE = """LEFT JOIN tuvi.profiles p
    ON p.id=m.profile_id AND p.owner_id=m.owner_id AND p.deleted_at IS NULL"""
EXPIRED = "coalesce(m.invite_expires_at<=clock_timestamp(), false) AS expired"


async def read(db: AsyncSession, me: UUID, ident: UUID, key: str) -> dict[str, Any]:
    circle = (
        await db.execute(
            text(f"""
                SELECT c.owner_id, c.context, c.created_at, c.closed_at FROM tuvi.circles c
                WHERE c.id=:id AND {THERE} FOR SHARE
            """),
            {"id": ident, "me": me},
        )
    ).one_or_none()
    if circle is None:
        raise _missing()
    rows = await db.execute(
        text(f"""
            SELECT m.seat, m.role, m.state, m.owner_id, m.invite_expires_at, {EXPIRED},
                tuvi.profile_decrypt(m.label,:key) AS label,
                p.id AS profile_id, p.created_at AS profile_created_at,
                tuvi.profile_decrypt(p.encrypted_data,:key) AS data
            FROM tuvi.circle_members m {ALIVE}
            WHERE m.circle_id=:id ORDER BY m.seat
        """),
        {"id": ident, "key": key},
    )
    members = [_member(row, me) for row in rows]
    creator = circle.owner_id == me
    return {
        "id": str(ident),
        "context": circle.context,
        "created_at": circle.created_at.isoformat(),
        "mine": creator,
        **view(circle.context, creator, circle.closed_at is not None, members),
    }


async def listed(db: AsyncSession, me: UUID) -> list[dict[str, Any]]:
    """No chart and no name is opened for the list."""
    rows = await db.execute(
        text(f"""
            SELECT c.id, c.context, c.created_at, c.owner_id=:me AS mine,
                c.closed_at IS NOT NULL AS closed,
                array_agg(CASE
                    WHEN m.state='accepted' AND p.id IS NULL THEN 'withdrawn'
                    WHEN m.state='invited' AND m.invite_expires_at<=clock_timestamp()
                        THEN 'expired'
                    ELSE m.state END) AS states
            FROM tuvi.circles c JOIN tuvi.circle_members m ON m.circle_id=c.id {ALIVE}
            WHERE {THERE}
            GROUP BY c.id ORDER BY c.created_at DESC, c.id LIMIT {LISTED}
        """),
        {"me": me},
    )
    return [
        {
            "id": str(row.id),
            "context": row.context,
            "created_at": row.created_at.isoformat(),
            "mine": row.mine,
            "size": len(row.states),
            "status": status(row.closed, list(row.states)),
        }
        for row in rows
    ]


async def _lock(db: AsyncSession, ident: UUID) -> Row[Any] | None:
    """Changes of one circle happen one after another."""
    return (
        await db.execute(
            text("""
                SELECT owner_id, context, closed_at, closed_reason FROM tuvi.circles
                WHERE id=:id FOR UPDATE
            """),
            {"id": ident},
        )
    ).one_or_none()


async def delete(db: AsyncSession, me: UUID, ident: UUID) -> None:
    circle = await _lock(db, ident)
    if circle is None or circle.owner_id != me or circle.closed_reason == "owner":
        raise _missing()
    await db.execute(
        text("""
            UPDATE tuvi.circles SET closed_at=clock_timestamp(), closed_reason='owner'
            WHERE id=:id
        """),
        {"id": ident},
    )
    # Nothing of the people stays behind in the row that counts the turn of the day.
    await db.execute(
        text("""
            UPDATE tuvi.circle_members SET profile_id=NULL, label=NULL, invite_hash=NULL,
                state=CASE WHEN state='declined' THEN state ELSE 'withdrawn' END
            WHERE circle_id=:id
        """),
        {"id": ident},
    )


async def withdraw(db: AsyncSession, me: UUID, ident: UUID) -> None:
    """Takes back every seat of this account. Asking twice is no error."""
    circle = await _lock(db, ident)
    if circle is None or circle.closed_reason == "owner":
        raise _missing()
    seats = await db.scalar(
        text("SELECT count(*) FROM tuvi.circle_members WHERE circle_id=:id AND owner_id=:me"),
        {"id": ident, "me": me},
    )
    if not seats:
        raise _missing()
    await db.execute(
        text("""
            UPDATE tuvi.circle_members
            SET state='withdrawn', profile_id=NULL, decided_at=clock_timestamp()
            WHERE circle_id=:id AND owner_id=:me AND state='accepted'
        """),
        {"id": ident, "me": me},
    )


async def swap(db: AsyncSession, me: UUID, ident: UUID) -> None:
    circle = await _lock(db, ident)
    if circle is None or circle.owner_id != me or circle.closed_at is not None:
        raise _missing()
    roles = (
        await db.scalars(
            text("SELECT role FROM tuvi.circle_members WHERE circle_id=:id ORDER BY seat"),
            {"id": ident},
        )
    ).all()
    if len(roles) != 2:
        raise ProfileError(409, "NOT_A_PAIR")
    for seat, role in enumerate(reversed(roles), 1):
        await db.execute(
            text("UPDATE tuvi.circle_members SET role=:role WHERE circle_id=:id AND seat=:seat"),
            {"id": ident, "seat": seat, "role": role},
        )


# An invitation is good once, for seven days, while its circle is open.
OPEN = """m.invite_hash=:hash AND m.state='invited' AND m.invite_expires_at>clock_timestamp()
    AND c.closed_at IS NULL"""


async def look(db: AsyncSession, token: str, key: str) -> dict[str, Any]:
    """What somebody is asked to join, and nothing about who is in it."""
    row = (
        await db.execute(
            text(f"""
                SELECT c.context, m.role, m.invite_expires_at,
                    tuvi.profile_decrypt(m.label,:key) AS label
                FROM tuvi.circle_members m JOIN tuvi.circles c ON c.id=m.circle_id
                WHERE {OPEN}
            """),
            {"hash": _hash(token), "key": key},
        )
    ).one_or_none()
    if row is None:
        raise _missing()
    return {
        "context": row.context,
        "role": row.role,
        "label": row.label,
        "expires_at": row.invite_expires_at.isoformat(),
        "notice_version": NOTICE,
    }


async def _invited(db: AsyncSession, token: str) -> tuple[UUID, int]:
    """The circle is locked first and the token looked at again, so that it lets one answer in."""
    ident = await db.scalar(
        text("SELECT circle_id FROM tuvi.circle_members WHERE invite_hash=:hash"),
        {"hash": _hash(token)},
    )
    if ident is None:
        raise _missing()
    await _lock(db, ident)
    seat = await db.scalar(
        text(f"""
            SELECT m.seat FROM tuvi.circle_members m JOIN tuvi.circles c ON c.id=m.circle_id
            WHERE c.id=:id AND {OPEN}
        """),
        {"id": ident, "hash": _hash(token)},
    )
    if seat is None:
        raise _missing()
    return ident, seat


async def accept(db: AsyncSession, me: UUID, token: str, profile: UUID) -> dict[str, str]:
    """The caller has already read the profile as one of this account."""
    ident, seat = await _invited(db, token)
    taken = await db.scalar(
        text("SELECT seat FROM tuvi.circle_members WHERE circle_id=:id AND profile_id=:profile"),
        {"id": ident, "profile": profile},
    )
    if taken is not None:
        raise ProfileError(409, "DUPLICATE_PROFILE")
    await db.execute(
        text("""
            UPDATE tuvi.circle_members
            SET state='accepted', profile_id=:profile, owner_id=:me, notice_version=:notice,
                decided_at=clock_timestamp(), invite_hash=NULL
            WHERE circle_id=:id AND seat=:seat
        """),
        {"id": ident, "seat": seat, "profile": profile, "me": me, "notice": NOTICE},
    )
    return {"id": str(ident)}


async def decline(db: AsyncSession, token: str) -> None:
    """Who said no is not written down."""
    ident, seat = await _invited(db, token)
    await db.execute(
        text("""
            UPDATE tuvi.circle_members
            SET state='declined', decided_at=clock_timestamp(), invite_hash=NULL
            WHERE circle_id=:id AND seat=:seat
        """),
        {"id": ident, "seat": seat},
    )


async def using(db: AsyncSession, profile: UUID) -> int:
    """How many circles would lose a seat with this profile."""
    count = await db.scalar(
        text("""
            SELECT count(*) FROM tuvi.circle_members m JOIN tuvi.circles c ON c.id=m.circle_id
            WHERE m.profile_id=:profile AND c.closed_at IS NULL
        """),
        {"profile": profile},
    )
    return count or 0
