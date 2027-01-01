"""PostgreSQL transactions for the links of S11. Only the hash of a token is kept."""

import json
import secrets
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.profiles import ProfileError
from src.application.share import MOST


def _hash(token: str) -> bytes:
    return sha256(token.encode()).digest()


async def create(
    db: AsyncSession, owner: UUID, profile: UUID, content: dict[str, Any], days: int, key: str
) -> dict[str, Any]:
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(cast(:owner AS text), 71017))"),
        {"owner": owner},
    )
    await db.execute(
        text("DELETE FROM tuvi.shares WHERE owner_id=:owner AND expires_at<=clock_timestamp()"),
        {"owner": owner},
    )
    count = await db.scalar(
        text("SELECT count(*) FROM tuvi.shares WHERE owner_id=:owner"), {"owner": owner}
    )
    if count is not None and count >= MOST:
        raise ProfileError(409, "TOO_MANY_SHARES")
    token = secrets.token_hex(32)
    row = (
        await db.execute(
            text("""
                INSERT INTO tuvi.shares(owner_id,profile_id,token_hash,encrypted_data,created_at,expires_at)
                SELECT :owner,:profile,:hash,tuvi.profile_encrypt(:data,:key),t,
                    t+make_interval(days=>:days)
                FROM (SELECT clock_timestamp() AS t) now RETURNING id,expires_at
            """),
            {
                "owner": owner,
                "profile": profile,
                "hash": _hash(token),
                "data": json.dumps(content, ensure_ascii=False),
                "key": key,
                "days": days,
            },
        )
    ).one()
    return {"id": str(row.id), "token": token, "expires_at": row.expires_at.isoformat()}


async def listed(db: AsyncSession, owner: UUID, key: str) -> list[dict[str, Any]]:
    """The name is the one of today, for the owner alone. The link may not show it."""
    rows = await db.execute(
        text("""
            SELECT s.id, s.profile_id, s.created_at, s.expires_at,
                tuvi.profile_decrypt(p.encrypted_data,:key) AS data
            FROM tuvi.shares s JOIN tuvi.profiles p ON p.id=s.profile_id
            WHERE s.owner_id=:owner AND s.expires_at>clock_timestamp() AND p.deleted_at IS NULL
            ORDER BY s.created_at DESC, s.id
        """),
        {"owner": owner, "key": key},
    )
    return [
        {
            "id": str(row.id),
            "profile_id": str(row.profile_id),
            "name": json.loads(row.data)["name"],
            "created_at": row.created_at.isoformat(),
            "expires_at": row.expires_at.isoformat(),
        }
        for row in rows
    ]


async def revoke(db: AsyncSession, owner: UUID, ident: UUID) -> None:
    gone = await db.scalar(
        text("DELETE FROM tuvi.shares WHERE id=:id AND owner_id=:owner RETURNING id"),
        {"id": ident, "owner": owner},
    )
    if gone is None:
        raise ProfileError(404, "NOT_FOUND")


async def opened(db: AsyncSession, token: str, key: str) -> dict[str, Any]:
    """Asked again on every read, so a link that was taken back is closed at once."""
    row = (
        await db.execute(
            text("""
                SELECT s.expires_at, tuvi.profile_decrypt(s.encrypted_data,:key) AS data
                FROM tuvi.shares s JOIN tuvi.profiles p ON p.id=s.profile_id
                WHERE s.token_hash=:hash AND s.expires_at>clock_timestamp()
                    AND p.deleted_at IS NULL
            """),
            {"hash": _hash(token), "key": key},
        )
    ).one_or_none()
    if row is None:
        raise ProfileError(404, "NOT_FOUND")
    return {**json.loads(row.data), "expires_at": row.expires_at.isoformat()}


async def sweep(db: AsyncSession) -> None:
    await db.execute(text("DELETE FROM tuvi.shares WHERE expires_at<=clock_timestamp()"))
