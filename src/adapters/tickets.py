"""Tickets in PostgreSQL: taking one in, finding it by its code, and the work of staff."""

import json
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters.accounts import attempt
from src.adapters.releases import utc
from src.application.tickets import (
    LOOKUPS,
    LOOKUPS_PER_SENDER,
    PLACES_FOR_PRIVACY,
    TICKETS_PER_DAY,
    TICKETS_PER_HOUR,
    Report,
    TicketError,
    code_hash,
    code_start,
    keyed,
)

MADE_WITH = ("rules_version", "palace", "knowledge_version", "prompt", "model", "reader")
# How many a list shows. The rest is found by state or by code.
PAGE = 100


class Source(NamedTuple):
    """What a ticket is about, read by the server itself. shared is what the sender may add."""

    made_with: dict[str, str | None]
    shared: str
    profile: UUID | None = None
    reading: UUID | None = None
    chart: UUID | None = None


class Tickets:
    def __init__(self, db: AsyncSession, key: str) -> None:
        self.db = db
        self.key = key

    # --- Senders

    async def known(self, request: UUID, report: Report) -> str | None:
        """The code of a request that was taken in before. Another report needs another key."""
        # One at a time: a double click finds the first ticket, and the counts below are exact.
        await self.db.execute(text("SELECT pg_advisory_xact_lock(71012)"))
        mark = await self.db.scalar(
            text("SELECT report_mark FROM tuvi.tickets WHERE request_hash=:request"),
            {"request": keyed(self.key, "request", str(request))},
        )
        if mark is None:
            return None
        if bytes(mark) != report.mark(self.key):
            raise TicketError(409, "IDEMPOTENCY_CONFLICT")
        return report.code(self.key, request)

    async def create(
        self, request: UUID, sender: str, report: Report, source: Source | None
    ) -> str:
        """Call known first: it holds the lock that keeps the limits. Thanks have limits of their
        own, so that nobody who thanked a lot is refused when something is wrong."""
        code = report.code(self.key, request)
        if report.kind == "useful" and await self.db.scalar(
            text("SELECT EXISTS (SELECT FROM tuvi.tickets WHERE code_hash=:code)"),
            {"code": code_hash(self.key, code)},
        ):
            return code
        who = keyed(self.key, "sender", sender)
        sent = (
            await self.db.execute(
                text("""
                    SELECT count(*) FILTER (WHERE kind<>'worrying') AS today,
                        count(*) FILTER (WHERE sender=:sender
                            AND created_at>clock_timestamp()-interval '1 hour') AS mine
                    FROM tuvi.tickets WHERE created_at>clock_timestamp()-interval '24 hours'
                        AND (kind='useful')=:thanks
                """),
                {"sender": who, "thanks": report.kind == "useful"},
            )
        ).one()
        if sent.mine >= TICKETS_PER_HOUR:
            raise TicketError(429, "TOO_MANY_TICKETS")
        # Thanks are never about private data, so there is nothing to keep free among them.
        kept = 0 if report.kind in ("privacy", "useful") else PLACES_FOR_PRIVACY
        if report.kind != "worrying" and sent.today >= TICKETS_PER_DAY - kept:
            raise TicketError(429, "TICKETS_FULL_TODAY")
        made_with = source.made_with if source else {}
        ident = await self.db.scalar(
            text(f"""
                INSERT INTO tuvi.tickets(request_hash,report_mark,code_hash,code_start,sender,
                    kind,state,encrypted_message,{",".join(MADE_WITH)})
                VALUES (:request,:mark,:code,:start,:sender,:kind,:state,
                    tuvi.profile_encrypt(cast(:message AS text),:key),
                    {",".join(f":{name}" for name in MADE_WITH)})
                RETURNING id
            """),
            {
                "request": keyed(self.key, "request", str(request)),
                "mark": report.mark(self.key),
                "code": code_hash(self.key, code),
                "start": code_start(code),
                "sender": who,
                "kind": report.kind,
                "state": "closed" if report.kind == "useful" else "open",
                "message": report.message or None,
                "key": self.key,
                **{name: made_with.get(name) for name in MADE_WITH},
            },
        )
        if source and report.share:
            await self.db.execute(
                text("""
                    INSERT INTO tuvi.ticket_shares(ticket_id,kind,reading_id,profile_id,chart_mark,encrypted_data)
                    VALUES (:id,:kind,:reading,:profile,
                        sha256(uuid_send(cast(:chart AS uuid))),tuvi.profile_encrypt(:data,:key))
                """),
                {
                    "id": ident,
                    "kind": "excerpt" if source.reading else "birth",
                    "reading": source.reading,
                    "profile": source.profile,
                    "chart": source.chart,
                    "data": source.shared,
                    "key": self.key,
                },
            )
        return code

    async def may_look(self, sender: str | None) -> bool:
        """The count has to be committed whatever the answer is. The sender comes first: whoever is
        refused takes nothing from what everybody has together."""
        if sender and not await attempt(self.db, "ticket_lookup", sender, LOOKUPS_PER_SENDER):
            return False
        return await attempt(self.db, "ticket_lookup", "", LOOKUPS)

    async def lookup(self, code: object) -> dict[str, Any]:
        row = (
            await self.db.execute(
                text("""
                    SELECT kind, state, created_at, updated_at,
                        tuvi.profile_decrypt(encrypted_answer,:key) AS answer
                    FROM tuvi.tickets WHERE code_hash=:code
                """),
                {"code": code_hash(self.key, code), "key": self.key},
            )
        ).one_or_none()
        if row is None:
            raise TicketError(404, "TICKET_NOT_FOUND")
        return {
            "kind": row.kind,
            "state": row.state,
            "created_at": utc(row.created_at),
            "updated_at": utc(row.updated_at),
            "answer": row.answer,
        }

    # --- Staff

    async def listed(self, state: str | None, start: str | None) -> dict[str, Any]:
        rows = (
            await self.db.execute(
                text("""
                    SELECT id, code_start, kind, state, created_at, updated_at,
                        count(*) OVER () AS total
                    FROM tuvi.tickets
                    WHERE (cast(:state AS text) IS NULL OR state=:state)
                        AND (cast(:start AS text) IS NULL OR code_start=:start)
                    ORDER BY created_at DESC, id LIMIT :page
                """),
                {"state": state, "start": start, "page": PAGE},
            )
        ).all()
        return {"items": [_summary(row) for row in rows], "total": rows[0].total if rows else 0}

    async def read(self, ident: UUID, *, birth: bool) -> dict[str, Any]:
        """birth: whether this member of staff may see birth data that was shared."""
        row = (
            await self.db.execute(
                text(f"""
                    SELECT t.id, t.code_start, t.kind, t.state, t.created_at, t.updated_at,
                        t.revision, {",".join(f"t.{name}" for name in MADE_WITH)},
                        tuvi.profile_decrypt(t.encrypted_message,:key) AS message,
                        tuvi.profile_decrypt(t.encrypted_answer,:key) AS answer,
                        s.kind AS shared, CASE WHEN s.kind='excerpt' OR :birth
                            THEN tuvi.profile_decrypt(s.encrypted_data,:key) END AS data
                    FROM tuvi.tickets t LEFT JOIN tuvi.ticket_shares s ON s.ticket_id=t.id
                        -- A profile that is being deleted takes it away at once.
                        AND NOT EXISTS (SELECT FROM tuvi.profiles p
                            WHERE p.id=s.profile_id AND p.deleted_at IS NOT NULL)
                    WHERE t.id=:id
                """),
                {"id": ident, "key": self.key, "birth": birth},
            )
        ).one_or_none()
        if row is None:
            raise TicketError(404, "NOT_FOUND")
        return _summary(row) | {
            "revision": row.revision,
            "made_with": {name: getattr(row, name) for name in MADE_WITH},
            "message": row.message,
            "answer": row.answer,
            "shared": row.shared,
            "excerpt": row.data if row.shared == "excerpt" else None,
            "birth": json.loads(row.data) if row.shared == "birth" and row.data else None,
        }

    async def change(self, ident: UUID, state: str, answer: str | None, revision: int) -> None:
        """revision is the one the member of staff has read. An answer stays unless replaced."""
        now = (
            await self.db.execute(
                text("""
                    SELECT revision, encrypted_answer IS NOT NULL AS answered
                    FROM tuvi.tickets WHERE id=:id FOR UPDATE
                """),
                {"id": ident},
            )
        ).one_or_none()
        if now is None:
            raise TicketError(404, "NOT_FOUND")
        if now.revision != revision:
            raise TicketError(409, "TICKET_CHANGED")
        if state == "answered" and answer is None and not now.answered:
            raise TicketError(422, "ANSWER_REQUIRED")
        await self.db.execute(
            text("""
                UPDATE tuvi.tickets SET state=:state, revision=revision+1,
                    updated_at=clock_timestamp(), encrypted_answer=coalesce(
                        tuvi.profile_encrypt(cast(:answer AS text),:key), encrypted_answer)
                WHERE id=:id
            """),
            {"id": ident, "state": state, "answer": answer, "key": self.key},
        )

    async def erase(self, ident: UUID) -> list[str]:
        """Every word of a ticket and what was added to it, for good. Returns what there was.

        Only the owner of the tables may: the API can delete nothing.
        """
        there = (
            await self.db.execute(
                text("""
                    SELECT encrypted_message IS NOT NULL AS message,
                        encrypted_answer IS NOT NULL AS answer
                    FROM tuvi.tickets WHERE id=:id FOR UPDATE
                """),
                {"id": ident},
            )
        ).one_or_none()
        if there is None:
            raise TicketError(404, "NOT_FOUND")
        shared = await self.db.scalar(
            text("DELETE FROM tuvi.ticket_shares WHERE ticket_id=:id RETURNING kind"), {"id": ident}
        )
        gone = [name for name in ("message", "answer") if getattr(there, name)]
        if shared:
            gone.append(shared)
        if gone:
            # The new revision stops a member of staff who still has the old words open.
            await self.db.execute(
                text("""
                    UPDATE tuvi.tickets SET encrypted_message=NULL, encrypted_answer=NULL,
                        revision=revision+1, updated_at=clock_timestamp()
                    WHERE id=:id
                """),
                {"id": ident},
            )
        return gone


def _summary(row: Row[Any]) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "code_start": row.code_start,
        "kind": row.kind,
        "state": row.state,
        "created_at": utc(row.created_at),
        "updated_at": utc(row.updated_at),
    }
