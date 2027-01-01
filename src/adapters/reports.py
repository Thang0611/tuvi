"""Reports in PostgreSQL as the API sees them: asking for one, how far it is, and handing it over.

The API freezes what is printed and names the articles. Making the file is the worker's right alone,
so nothing here can make a report ready.
"""

import base64
import binascii
import json
from collections.abc import Collection, Mapping
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters.releases import utc
from src.application.profiles import NOTICES
from src.application.report import (
    LATE_SECONDS,
    PRODUCT,
    REPORTS_PER_DAY,
    RESENDS_PER_DAY,
    Content,
    ReportError,
    Section,
)

_PART = {"ready": "done", "running": "writing", "validating": "writing"}
_PART |= {"queued": "waiting", "retry_wait": "waiting"}
_MAIL = {"queued": "sending", "canceled": "none"}
_ROW = f"""
    SELECT b.*, n.total, n.done, n.moving,
        b.finished_at IS NULL
            AND b.began_at<clock_timestamp()-make_interval(secs=>{LATE_SECONDS}) AS late,
        b.state<>'canceled' AND tuvi.report_allowed(b.id,:notice) IS NOT DISTINCT FROM 'returned'
            AS returned, clock_timestamp() AS now
    FROM tuvi.reports b CROSS JOIN LATERAL (
        SELECT count(*) AS total, count(*) FILTER (WHERE r.state='ready') AS done,
            count(*) FILTER (WHERE r.state IN ('running','validating')) AS moving
        FROM tuvi.report_parts t JOIN tuvi.readings r ON r.id=t.reading_id
        WHERE t.report_id=b.id) n
"""


class File(NamedTuple):
    code: str
    data: bytes


def _state(row: Row[Any]) -> str:
    if row.state == "building" or (row.state == "writing" and row.done == row.total):
        return "checking"
    if row.state == "writing":
        return "writing" if row.done or row.moving else "waiting"
    state: str = row.state
    return {"failed": "needs_action", "canceled": "stopped"}.get(state, state)


def _summary(row: Row[Any]) -> dict[str, Any]:
    """A report is over once a part of it went back, whether or not a worker has seen that."""
    over: dict[str, Any] = {}
    if row.returned:
        ended = utc(row.finished_at or row.now)
        over = {"state": "stopped", "reason": "returned", "late": False, "finished_at": ended}
    return {
        "id": str(row.id),
        "code": row.code,
        "year": row.year,
        "template": row.template,
        "state": _state(row),
        "reason": row.reason,
        "late": row.late,
        "done": row.done,
        "total": row.total,
        "created_at": utc(row.created_at),
        "finished_at": utc(row.finished_at),
    } | over


class Reports:
    def __init__(self, db: AsyncSession, owner: UUID, key: str, mail: str | None) -> None:
        """mail: the key of addresses, or None where no mail is sent."""
        self.db = db
        self.owner = owner
        self.key = key
        self.mail = mail

    async def _run(self, sql: str, **values: Any) -> Any:
        return await self.db.execute(text(sql), {"owner": self.owner} | values)

    async def whole(self, profile: UUID, sections: Collection[Section]) -> bool:
        """Whether this chart was bought whole and not all of it went back, or section by section
        until nothing was left to buy. sections: what contents() says of it now."""
        found = await self._run(
            """
            SELECT coalesce(bool_or(o.product=:product), false) AS whole, count(*) AS bought
            FROM tuvi.grants g JOIN tuvi.orders o ON o.id=g.order_id
            WHERE g.owner_id=:owner AND g.profile_id=:profile AND g.section IS NOT NULL
                AND g.returned_at IS NULL
            """,
            profile=profile,
            product=PRODUCT,
        )
        row = found.one()
        left = any(one["kind"] == "closed" for one in sections)
        return bool(row.whole or (row.bought and not left))

    async def listed(self, profile: UUID) -> list[dict[str, Any]]:
        rows = await self._run(
            f"""
            {_ROW} WHERE b.profile_id=:profile AND b.owner_id=:owner
            ORDER BY b.created_at DESC, b.id LIMIT 50
            """,
            profile=profile,
            notice=NOTICES["ai_processing"],
        )
        return [_summary(row) for row in rows]

    async def _found(self, ident: UUID) -> Row[Any]:
        rows = await self._run(
            f"""
            {_ROW} WHERE b.id=:id AND b.owner_id=:owner AND EXISTS (SELECT FROM tuvi.profiles p
                WHERE p.id=b.profile_id AND p.deleted_at IS NULL)
            """,
            id=ident,
            notice=NOTICES["ai_processing"],
        )
        row: Row[Any] | None = rows.one_or_none()
        if row is None:
            raise ReportError("NOT_FOUND")
        return row

    async def refused(self, ident: UUID) -> str | None:
        """Why it may not be handed over now, as a code for its owner."""
        said = await self._run(
            "SELECT tuvi.report_allowed(:id,:notice)", id=ident, notice=NOTICES["ai_processing"]
        )
        names = {"deleted": "NOT_FOUND", "consent": "CONSENT_REQUIRED"}
        names["returned"] = "PAYMENT_REQUIRED"
        reason = said.scalar_one()
        return names[reason] if reason else None

    async def read(self, ident: UUID) -> dict[str, Any]:
        row = await self._found(ident)
        refused = await self.refused(ident)
        if refused in {"NOT_FOUND", "CONSENT_REQUIRED"}:
            raise ReportError(refused)
        content = await self._content(ident)
        about = _summary(row)
        found = await self._run(
            """
            SELECT t.section, r.state FROM tuvi.report_parts t
            JOIN tuvi.readings r ON r.id=t.reading_id WHERE t.report_id=:id
            """,
            id=ident,
        )
        parts = {part.section: _PART.get(part.state, "failed") for part in found}
        return about | {
            "profile": {"id": str(row.profile_id), "name": content.name},
            "sections": [
                {**one, "state": parts.get(one["id"]) if one["kind"] == "article" else None}
                for one in content.sections
            ],
            "seconds_left": await self._left(ident)
            if about["state"] in {"waiting", "writing", "checking"}
            else None,
            "file": await self._file(ident) if about["state"] == "ready" else None,
            "mail": await self._mail(ident) if self.mail else None,
            "versions": {
                "template": content.template,
                "rules": content.chart["rules_version"],
                "knowledge": content.overview["knowledge_version"],
            },
        }

    async def _content(self, ident: UUID) -> Content:
        row = await self._run(
            """
            SELECT tuvi.profile_decrypt(encrypted_content,:key) AS content FROM tuvi.reports
            WHERE id=:id
            """,
            id=ident,
            key=self.key,
        )
        return Content.opened(row.scalar_one())

    async def _left(self, ident: UUID) -> int | None:
        """From how long the last articles took and how many are written before its last one."""
        row = (
            await self._run(
                """
                WITH last AS (
                    SELECT r.id FROM tuvi.readings r WHERE r.state='ready'
                    ORDER BY r.finished_at DESC LIMIT 50
                ), mine AS (
                    SELECT max(r.created_at) AS at, bool_and(r.batch) AS batch
                    FROM tuvi.report_parts t JOIN tuvi.readings r ON r.id=t.reading_id
                    WHERE t.report_id=:id AND r.finished_at IS NULL
                )
                SELECT (SELECT avg(ms) FROM (SELECT sum(c.ms) AS ms FROM tuvi.llm_calls c
                        JOIN last ON last.id=c.reading_id GROUP BY c.reading_id) each) AS ms,
                    (SELECT count(*) FROM tuvi.readings r CROSS JOIN mine WHERE r.finished_at IS NULL
                        AND (r.created_at<=mine.at OR (mine.batch AND NOT r.batch))) AS ahead,
                    (SELECT bool_and(r.state='ready') FROM tuvi.report_parts t
                        JOIN tuvi.readings r ON r.id=t.reading_id WHERE t.report_id=:id) AS whole
                """,
                id=ident,
            )
        ).one()
        if row.whole:
            return 5
        # Nobody is at the missing ones now: the AI is off, or they rest before another try.
        return (
            None
            if not row.ahead or row.ms is None
            else max(5, round(row.ahead * float(row.ms) / 1000))
        )

    async def _file(self, ident: UUID) -> dict[str, Any] | None:
        row = (
            await self._run(
                """
                SELECT bytes, pages, built_at, expires_at FROM tuvi.report_files
                WHERE report_id=:id
                """,
                id=ident,
            )
        ).one_or_none()
        return row and {
            "bytes": row.bytes,
            "pages": row.pages,
            "built_at": utc(row.built_at),
            "expires_at": utc(row.expires_at),
        }

    # --- Asking for one

    async def same(self, profile: UUID, mark: str) -> UUID | None:
        """The report that says exactly this, if there is one. Needs the lock of readings."""
        rows = await self._run(
            """
            SELECT id FROM tuvi.reports
            WHERE owner_id=:owner AND profile_id=:profile AND mark=:mark AND state<>'canceled'
            """,
            profile=profile,
            mark=mark,
        )
        found: UUID | None = rows.scalar_one_or_none()
        return found

    async def begin(self, profile: UUID, year: int, content: Content, mark: str) -> UUID:
        """A new one. What was not finished for the same year and template makes room."""
        recent = await self._run(
            """
            SELECT count(*) FROM tuvi.reports
            WHERE owner_id=:owner AND created_at>clock_timestamp()-interval '24 hours'
            """
        )
        if recent.scalar_one() >= REPORTS_PER_DAY:
            raise ReportError("TOO_MANY_REPORTS")
        await self._run(
            """
            WITH old AS (
                UPDATE tuvi.reports SET state='canceled', reason='replaced', lease_token=NULL,
                    lease_until=NULL, finished_at=clock_timestamp()
                WHERE owner_id=:owner AND profile_id=:profile AND year=:year
                    AND template=:template AND state IN ('writing','building','failed')
                RETURNING id
            )
            UPDATE tuvi.mails SET state='canceled', why='gone', encrypted_to=NULL,
                lease_token=NULL, lease_until=NULL, finished_at=clock_timestamp()
            WHERE report_id IN (SELECT id FROM old) AND finished_at IS NULL
            """,
            profile=profile,
            year=year,
            template=content.template,
        )
        row = await self._run(
            """
            INSERT INTO tuvi.reports(owner_id,profile_id,mark,year,template,encrypted_content)
            VALUES (:owner,:profile,:mark,:year,:template,tuvi.profile_encrypt(:content,:key))
            RETURNING id
            """,
            profile=profile,
            mark=mark,
            year=year,
            template=content.template,
            content=content.sealed(),
            key=self.key,
        )
        ident: UUID = row.scalar_one()
        await self._write("held", ident)
        return ident

    async def link(self, ident: UUID, parts: Mapping[str, UUID]) -> None:
        """Which reading each section waits for. One that two articles failed for today gets no
        further try of its own."""
        for place, (section, reading) in enumerate(parts.items(), 1):
            await self._run(
                """
                INSERT INTO tuvi.report_parts(report_id,section,place,reading_id)
                VALUES (:id,:section,:place,:reading)
                ON CONFLICT (report_id,section) DO UPDATE SET reading_id=excluded.reading_id
                """,
                id=ident,
                section=section,
                place=place,
                reading=reading,
            )
        await self._run(
            """
            UPDATE tuvi.report_parts t SET tries=CASE WHEN r.state='needs_review' THEN 2 ELSE 1 END
            FROM tuvi.readings r WHERE r.id=t.reading_id AND t.report_id=:id AND r.state<>'ready'
            """,
            id=ident,
        )

    async def stopped(self, ident: UUID) -> tuple[UUID, Content] | None:
        """The profile and the content of a report that can go on, or None when it needs no push.

        Only what it says under the lock of readings is still so a moment later."""
        row = await self._found(ident)
        if row.state in {"writing", "building", "ready"}:
            return None
        if refused := await self.refused(ident):
            raise ReportError("REPORT_GONE" if refused == "PAYMENT_REQUIRED" else refused)
        if row.state == "canceled" and (
            row.reason == "replaced" or await self.same(row.profile_id, row.mark)
        ):
            raise ReportError("REPORT_GONE")
        return row.profile_id, await self._content(ident)

    async def go_on(self, ident: UUID) -> None:
        await self._run(
            """
            UPDATE tuvi.reports SET state='writing', reason=NULL, attempt=0, finished_at=NULL,
                next_at=clock_timestamp(), began_at=clock_timestamp()
            WHERE id=:id AND state IN ('expired','failed','canceled')
            """,
            id=ident,
        )
        # A mail about the old file waits for the new one. The one it was to get may have gone with
        # what stopped it.
        await self._run(
            "UPDATE tuvi.mails SET state='held' WHERE report_id=:id AND state='queued'", id=ident
        )
        known = await self._run(
            """
            SELECT EXISTS (SELECT FROM tuvi.mails WHERE report_id=:id
                AND (finished_at IS NULL OR state='sent'))
            """,
            id=ident,
        )
        if not known.scalar_one():
            await self._write("held", ident)

    # --- Mail

    async def _write(self, state: str, ident: UUID) -> None:
        if self.mail is None:
            return
        await self._run(
            """
            INSERT INTO tuvi.mails(owner_id,report_id,encrypted_to,state)
            SELECT id, :id, tuvi.profile_encrypt(email,:mail), :state
            FROM tuvi.accounts WHERE id=:owner
            """,
            id=ident,
            mail=self.mail,
            state=state,
        )

    async def _mail(self, ident: UUID) -> dict[str, Any]:
        rows = (
            await self._run(
                """
                SELECT state, finished_at,
                    created_at>clock_timestamp()-interval '24 hours' AS recent
                FROM tuvi.mails WHERE report_id=:id ORDER BY created_at DESC, id
                """,
                id=ident,
            )
        ).all()
        # The first one nobody asked for.
        asked = sum(row.recent for row in rows[:-1])
        state = _MAIL.get(rows[0].state, rows[0].state) if rows else "none"
        return {
            "state": state,
            "at": utc(rows[0].finished_at) if rows and state != "none" else None,
            "resends_left": max(0, RESENDS_PER_DAY - asked),
        }

    async def resend(self, ident: UUID) -> None:
        """Needs the lock of readings, so that two clicks are one mail."""
        row = await self._found(ident)
        if self.mail is None:
            raise ReportError("NOT_FOUND")
        if refused := await self.refused(ident):
            raise ReportError(refused)
        if row.state != "ready":
            raise ReportError("REPORT_NOT_READY")
        mail = await self._mail(ident)
        if mail["state"] in {"held", "sending"}:
            return
        if not mail["resends_left"]:
            raise ReportError("TOO_MANY_MAILS")
        await self._write("queued", ident)

    # --- The file

    async def file(self, ident: UUID) -> File | None:
        """The file, checked once more. None when it is not there or not right any more. What was
        found out is kept then, so the caller must not roll back."""
        row = await self._found(ident)
        if refused := await self.refused(ident):
            raise ReportError(refused)
        if row.state != "ready":
            return None
        found = await self._opened(ident)
        if isinstance(found, File):
            return found
        state, reason = found
        # The report first, as the worker does when it clears old files.
        await self._run(
            """
            UPDATE tuvi.reports SET state=:state, reason=:reason, finished_at=clock_timestamp()
            WHERE id=:id AND state='ready'
            """,
            id=ident,
            state=state,
            reason=reason,
        )
        await self._run("DELETE FROM tuvi.report_files WHERE report_id=:id", id=ident)
        return None

    async def _opened(self, ident: UUID) -> File | tuple[str, str | None]:
        damaged = "failed", "damaged"
        try:
            # A file that cannot be decrypted is an error to the database, and would end all of it.
            async with self.db.begin_nested():
                row = (
                    await self._run(
                        """
                        SELECT b.code, f.sha256, f.bytes, f.expires_at,
                            tuvi.profile_decrypt(f.encrypted_file,:key) AS data,
                            tuvi.profile_decrypt(f.encrypted_units,:key) AS units
                        FROM tuvi.report_files f JOIN tuvi.reports b ON b.id=f.report_id
                        WHERE f.report_id=:id
                        """,
                        id=ident,
                        key=self.key,
                    )
                ).one_or_none()
        except DBAPIError as exc:
            if exc.connection_invalidated or not str(getattr(exc.orig, "sqlstate", "")) == "39000":
                raise
            return damaged
        if row is None:
            return damaged
        if row.expires_at <= datetime.now(UTC):
            return "expired", None
        try:
            data = base64.b64decode(row.data, validate=True)
            units: Collection[str] = json.loads(row.units)
        except binascii.Error, ValueError:
            return damaged
        if len(data) != row.bytes or sha256(data).digest() != row.sha256:
            return damaged
        gone = await self._run(
            "SELECT EXISTS (SELECT FROM tuvi.kb_withdrawn(cast(:units AS text[])))",
            units=[*units],
        )
        return ("expired", "source_revoked") if gone.scalar_one() else File(row.code, data)
