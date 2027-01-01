"""PostgreSQL transactions for identities and opaque sessions."""

import secrets
from datetime import datetime
from typing import NamedTuple
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.accounts import PasswordRecord, digest, welcome

SESSION_SECONDS = 8 * 3600


class Account(NamedTuple):
    id: UUID
    email: str
    password: PasswordRecord
    verified: bool

    def public(self) -> dict[str, str]:
        return {"id": str(self.id), "email": self.email}


async def attempt(db: AsyncSession, scope: str, subject: str, limit: int) -> bool:
    result = await db.scalar(
        text("""
            INSERT INTO tuvi.account_attempts(scope,subject,tries,expires_at)
            VALUES (:scope,:subject,1,clock_timestamp()+interval '15 minutes')
            ON CONFLICT (scope,subject) DO UPDATE SET
                tries=CASE WHEN account_attempts.expires_at<=clock_timestamp()
                    THEN 1 ELSE account_attempts.tries+1 END,
                expires_at=CASE WHEN account_attempts.expires_at<=clock_timestamp()
                    THEN clock_timestamp()+interval '15 minutes' ELSE account_attempts.expires_at END
            WHERE account_attempts.expires_at<=clock_timestamp() OR account_attempts.tries<:limit
            RETURNING tries
        """),
        {"scope": scope, "subject": digest(subject), "limit": limit},
    )
    return result is not None


async def find(
    db: AsyncSession, *, email: str | None = None, ident: UUID | None = None, lock: bool = False
) -> Account | None:
    where = "email=:email" if email is not None else "id=:id"
    query = f"""
        SELECT id,email,password_salt,password_digest,verified_at IS NOT NULL AS verified
        FROM tuvi.accounts WHERE {where}
    """
    if lock:
        query += " FOR UPDATE"
    row = (await db.execute(text(query), {"email": email, "id": ident})).one_or_none()
    if row is None:
        return None
    return Account(
        row.id, row.email, PasswordRecord(row.password_salt, row.password_digest), row.verified
    )


async def create(db: AsyncSession, email: str, record: PasswordRecord) -> None:
    await db.execute(
        text("""
            INSERT INTO tuvi.accounts(email,password_salt,password_digest)
            VALUES (:email,:salt,:key) ON CONFLICT (email) DO NOTHING
        """),
        {"email": email, "salt": record.salt, "key": record.digest},
    )


async def send_code(
    db: AsyncSession, ident: UUID, purpose: str, mail_key: str | None = None
) -> None:
    """With a key the code goes out as a letter and is nowhere in clear. Without one nothing is sent,
    and a test reads it from its own table."""
    key = {"id": ident, "purpose": purpose}
    code = secrets.token_hex(16)
    await db.execute(
        text("DELETE FROM tuvi.account_challenges WHERE account_id=:id AND purpose=:purpose"), key
    )
    expiry: datetime = (
        await db.execute(
            text("""
                INSERT INTO tuvi.account_challenges(account_id,purpose,code_hash,expires_at)
                VALUES (:id,:purpose,:code,clock_timestamp()+interval '15 minutes')
                RETURNING expires_at
            """),
            {**key, "code": digest(code)},
        )
    ).scalar_one()
    if mail_key is not None:
        # Only the newest code is good.
        await db.execute(
            text("""
                UPDATE tuvi.mails SET state='canceled', why='gone', encrypted_to=NULL,
                    lease_token=NULL, lease_until=NULL, finished_at=clock_timestamp()
                WHERE owner_id=:id AND kind=:purpose AND finished_at IS NULL
            """),
            key,
        )
        await db.execute(
            text("""
                INSERT INTO tuvi.mails(owner_id,kind,encrypted_to,state)
                SELECT id, :purpose, tuvi.profile_encrypt(email||' '||:code,:mail), 'queued'
                FROM tuvi.accounts WHERE id=:id
            """),
            {**key, "code": code, "mail": mail_key},
        )
        return
    await db.execute(
        text("""
            INSERT INTO tuvi.account_test_mail(account_id,purpose,code,expires_at)
            VALUES (:id,:purpose,:code,:expiry)
        """),
        {**key, "code": code, "expiry": expiry},
    )


async def redeem(db: AsyncSession, ident: UUID, purpose: str, code: str) -> bool:
    row = await db.scalar(
        text("""
            DELETE FROM tuvi.account_challenges WHERE account_id=:id AND purpose=:purpose
            AND code_hash=:code AND expires_at>clock_timestamp() RETURNING account_id
        """),
        {"id": ident, "purpose": purpose, "code": digest(code)},
    )
    return row is not None


async def verify(db: AsyncSession, ident: UUID) -> None:
    await db.execute(
        text("UPDATE tuvi.accounts SET verified_at=clock_timestamp() WHERE id=:id"),
        {"id": ident},
    )


async def reset(db: AsyncSession, ident: UUID, record: PasswordRecord) -> None:
    """A new password shuts every other door, for somebody else may have opened one."""
    await db.execute(
        text("UPDATE tuvi.accounts SET password_salt=:salt,password_digest=:key WHERE id=:id"),
        {"id": ident, "salt": record.salt, "key": record.digest},
    )
    for table in ("account_sessions", "google_identities"):
        await db.execute(text(f"DELETE FROM tuvi.{table} WHERE account_id=:id"), {"id": ident})


async def session_account(db: AsyncSession, token: str) -> UUID | None:
    sha = digest(token)
    ident: UUID | None = await db.scalar(
        text("""
            SELECT account_id FROM tuvi.account_sessions
            WHERE token_hash=:sha AND expires_at>clock_timestamp()
        """),
        {"sha": sha},
    )
    if ident is None:
        return None
    # Lock account before the session so password reset and protected requests serialize.
    found = await db.scalar(
        text("SELECT email FROM tuvi.accounts WHERE id=:id AND verified_at IS NOT NULL FOR SHARE"),
        {"id": ident},
    )
    # Who is taken off the list is out at once.
    if found is None or not welcome(found):
        return None
    valid: UUID | None = await db.scalar(
        text("""
            SELECT account_id FROM tuvi.account_sessions
            WHERE token_hash=:sha AND account_id=:id AND expires_at>clock_timestamp()
            FOR SHARE
        """),
        {"sha": sha, "id": ident},
    )
    return valid


async def issue_session(db: AsyncSession, ident: UUID) -> str:
    token = secrets.token_hex(32)
    await db.execute(
        text("""
            INSERT INTO tuvi.account_sessions(token_hash,account_id,expires_at)
            VALUES (:sha,:id,clock_timestamp()+make_interval(secs => :seconds))
        """),
        {"sha": digest(token), "id": ident, "seconds": SESSION_SECONDS},
    )
    return token


async def revoke(db: AsyncSession, token: str) -> None:
    await db.execute(
        text("DELETE FROM tuvi.account_sessions WHERE token_hash=:sha"), {"sha": digest(token)}
    )
