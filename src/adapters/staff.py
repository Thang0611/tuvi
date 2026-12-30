"""Staff roles, one-time-code state and the append-only audit trail."""

import time
from datetime import datetime
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.accounts import digest
from src.application.staff import MFA_SECONDS, ROLES, accepted_step


class Staff(NamedTuple):
    id: UUID
    roles: frozenset[str]
    mfa: str


async def find(db: AsyncSession, ident: UUID, token: str) -> Staff:
    # Share-lock the roles: a role withdrawn meanwhile waits, or this request sees it gone.
    roles = frozenset(
        await db.scalars(
            text("SELECT role FROM tuvi.staff_roles WHERE account_id=:id FOR SHARE"), {"id": ident}
        )
    )
    row = (
        await db.execute(
            text("""
                SELECT EXISTS (SELECT FROM tuvi.staff_totp
                        WHERE account_id=:id AND confirmed_at IS NOT NULL) AS enrolled,
                    EXISTS (SELECT FROM tuvi.staff_mfa
                        WHERE token_hash=:sha AND expires_at>clock_timestamp()) AS passed
            """),
            {"id": ident, "sha": digest(token)},
        )
    ).one()
    return Staff(
        ident,
        roles,
        "ok" if row.enrolled and row.passed else "required" if row.enrolled else "enrol",
    )


async def start_enrolment(db: AsyncSession, ident: UUID, secret: str, key: str) -> bool:
    """Replace an unconfirmed secret only. A confirmed one is reset by an admin."""
    saved = await db.scalar(
        text("""
            INSERT INTO tuvi.staff_totp(account_id,encrypted_secret)
            VALUES (:id,tuvi.profile_encrypt(:secret,:key))
            ON CONFLICT (account_id) DO UPDATE SET encrypted_secret=excluded.encrypted_secret
                WHERE staff_totp.confirmed_at IS NULL
            RETURNING account_id
        """),
        {"id": ident, "secret": secret, "key": key},
    )
    return saved is not None


async def pass_mfa(db: AsyncSession, ident: UUID, token: str, code: object, key: str) -> bool:
    row = (
        await db.execute(
            text("""
                SELECT tuvi.profile_decrypt(encrypted_secret,:key) AS secret, last_step
                FROM tuvi.staff_totp WHERE account_id=:id FOR UPDATE
            """),
            {"id": ident, "key": key},
        )
    ).one_or_none()
    step = accepted_step(row.secret, code, time.time(), row.last_step) if row else None
    if step is None:
        return False
    await db.execute(
        text("""
            UPDATE tuvi.staff_totp SET last_step=:step,
                confirmed_at=coalesce(confirmed_at,clock_timestamp()) WHERE account_id=:id
        """),
        {"id": ident, "step": step},
    )
    await db.execute(
        text("""
            INSERT INTO tuvi.staff_mfa(token_hash,expires_at)
            VALUES (:sha,clock_timestamp()+make_interval(secs => :seconds))
            ON CONFLICT (token_hash) DO UPDATE SET expires_at=excluded.expires_at
        """),
        {"sha": digest(token), "seconds": MFA_SECONDS},
    )
    return True


async def members(db: AsyncSession) -> list[dict[str, Any]]:
    rows = await db.execute(
        text("""
            SELECT a.email, array_agg(s.role) AS roles, bool_or(t.confirmed_at IS NOT NULL) AS mfa
            FROM tuvi.staff_roles s JOIN tuvi.accounts a ON a.id=s.account_id
            LEFT JOIN tuvi.staff_totp t ON t.account_id=a.id
            GROUP BY a.email ORDER BY a.email
        """)
    )
    return [
        {"email": row.email, "roles": [r for r in ROLES if r in row.roles], "mfa": row.mfa}
        for row in rows
    ]


async def set_roles(db: AsyncSession, target: UUID, roles: frozenset[str], actor: UUID) -> None:
    await db.execute(
        text("DELETE FROM tuvi.staff_roles WHERE account_id=:id AND role<>ALL(:roles)"),
        {"id": target, "roles": list(roles)},
    )
    for role in sorted(roles):
        await db.execute(
            text("""
                INSERT INTO tuvi.staff_roles(account_id,role,granted_by)
                VALUES (:id,:role,:actor) ON CONFLICT DO NOTHING
            """),
            {"id": target, "role": role, "actor": actor},
        )
    if not roles:
        # Leaving staff also clears the device, so a later return enrols again.
        await db.execute(text("DELETE FROM tuvi.staff_totp WHERE account_id=:id"), {"id": target})
        await db.execute(
            text("""
                DELETE FROM tuvi.staff_mfa WHERE token_hash IN
                    (SELECT token_hash FROM tuvi.account_sessions WHERE account_id=:id)
            """),
            {"id": target},
        )


async def record(
    db: AsyncSession, actor: UUID, action: str, target: str, reason: str, request_id: str
) -> None:
    await db.execute(
        text("""
            INSERT INTO tuvi.audit_log(actor,action,object,reason,request_id)
            VALUES (:actor,:action,:target,:reason,:rid)
        """),
        {"actor": actor, "action": action, "target": target, "reason": reason, "rid": request_id},
    )


async def trail(db: AsyncSession, before: int | None) -> list[dict[str, Any]]:
    rows = await db.execute(
        text("""
            SELECT l.id, l.at, a.email, l.action, l.object, l.reason, l.request_id
            FROM tuvi.audit_log l LEFT JOIN tuvi.accounts a ON a.id=l.actor
            WHERE cast(:before AS bigint) IS NULL OR l.id<:before
            ORDER BY l.id DESC LIMIT 50
        """),
        {"before": before},
    )
    return [
        {
            "id": row.id,
            "at": _utc(row.at),
            "actor": row.email,
            "action": row.action,
            "object": row.object,
            "reason": row.reason,
            "request_id": row.request_id,
        }
        for row in rows
    ]


async def deletion(db: AsyncSession, ident: UUID) -> dict[str, Any] | None:
    """Status of one deletion request. Never the owner, the name or the birth data."""
    row = (
        await db.execute(
            text("SELECT requested_at,completed_at FROM tuvi.profile_deletions WHERE id=:id"),
            {"id": ident},
        )
    ).one_or_none()
    if row is None:
        return None
    return {
        "id": str(ident),
        "status": "completed" if row.completed_at else "pending",
        "requested_at": _utc(row.requested_at),
        "completed_at": _utc(row.completed_at) if row.completed_at else None,
    }


def _utc(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")
