"""Rule releases in PostgreSQL: which version a visitor gets, drafts, approval, publishing."""

import json
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.rule_samples import APPROVED, SAMPLES
from src.domain.rulesets import BUILTIN, RuleSet, build, compare, digest

_LIST = """
    SELECT r.id, r.version, r.document, r.digest, r.source, r.build, r.author, r.created_at,
        r.published_at, author.email AS author_email,
        c.state, c.digest AS check_digest, c.build AS check_build, c.baseline, c.total, c.done,
        c.report, c.finished_at,
        a.approver, a.digest AS approval_digest, a.approved_at, a.reason AS approval_reason,
        approver.email AS approver_email,
        EXISTS (SELECT FROM tuvi.staff_roles s
            WHERE s.account_id=a.approver AND s.role='reviewer') AS approver_active
    FROM tuvi.rule_releases r
    JOIN tuvi.accounts author ON author.id=r.author
    JOIN tuvi.rule_checks c ON c.release_id=r.id
    LEFT JOIN tuvi.rule_approvals a ON a.release_id=r.id
    LEFT JOIN tuvi.accounts approver ON approver.id=a.approver
"""


class ReleaseError(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status, self.code = status, code


def bucket(token: str) -> int:
    """Stable 0-99 share for one visitor, independent of any stored session hash."""
    return int.from_bytes(sha256(b"rule rollout:" + token.encode()).digest()[:4]) % 100


async def load(db: AsyncSession, version: str) -> RuleSet | None:
    """A version that was ever published stays loadable, whatever the channel says now."""
    if version == BUILTIN.version:
        return BUILTIN
    document = await db.scalar(
        text("SELECT document FROM tuvi.rule_releases WHERE version=:version"),
        {"version": version},
    )
    return None if document is None else build(version, document)


async def _served(db: AsyncSession) -> tuple[str, str | None, int]:
    row = (
        await db.execute(
            text("""
                SELECT s.version AS stable, c.version AS candidate, h.percent
                FROM tuvi.rule_channel h
                LEFT JOIN tuvi.rule_releases s ON s.id=h.stable
                LEFT JOIN tuvi.rule_releases c ON c.id=h.candidate
            """)
        )
    ).one()
    return row.stable or BUILTIN.version, row.candidate, row.percent


async def version_for(db: AsyncSession, token: str) -> str:
    stable, candidate, percent = await _served(db)
    return candidate if candidate and bucket(token) < percent else stable


async def is_served(db: AsyncSession, version: str) -> bool:
    """A draft confirmed on a withdrawn version must be reviewed again."""
    stable, candidate, _ = await _served(db)
    return version in {stable, candidate}


def _time(value: Any) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value else None


def _state(row: Row[Any], channel: Row[Any], build_sha: str) -> str:
    if row.id == channel.stable:
        return "stable"
    if row.id == channel.candidate:
        return "candidate"
    if row.published_at:
        return "retired"
    if row.state != "passed":
        return "failed" if row.state == "failed" else "checking"
    if row.check_build != build_sha or row.check_digest != row.digest:
        return "recheck"
    if row.approver is None:
        return "checked"
    return "approved" if row.approver_active else "approval_void"


class Releases:
    def __init__(self, db: AsyncSession, build_sha: str) -> None:
        self.db, self.build = db, build_sha

    async def _channel(self, *, lock: bool = False) -> Row[Any]:
        query = "SELECT stable,candidate,percent,revision FROM tuvi.rule_channel"
        return (await self.db.execute(text(query + (" FOR UPDATE" if lock else "")))).one()

    def _summary(self, row: Row[Any], channel: Row[Any]) -> dict[str, Any]:
        return {
            "id": str(row.id),
            "version": row.version,
            "state": _state(row, channel, self.build),
            "source": row.source,
            "author": row.author_email,
            "created_at": _time(row.created_at),
            "published_at": _time(row.published_at),
            "check": {
                "state": row.state,
                "done": row.done,
                "total": row.total or len(SAMPLES),
                "build": row.check_build,
            },
        }

    async def overview(self) -> dict[str, Any]:
        channel = await self._channel()
        rows = (await self.db.execute(text(_LIST + " ORDER BY r.created_at DESC LIMIT 100"))).all()
        stable, candidate, percent = await _served(self.db)
        return {
            "channel": {
                "stable": stable,
                "candidate": candidate,
                "percent": percent,
                "revision": channel.revision,
                "builtin": BUILTIN.version,
            },
            "approved_samples": len(APPROVED),
            "items": [self._summary(row, channel) for row in rows],
        }

    async def _row(self, ident: UUID) -> Row[Any]:
        row = (await self.db.execute(text(_LIST + " WHERE r.id=:id"), {"id": ident})).one_or_none()
        if row is None:
            raise ReleaseError(404, "NOT_FOUND")
        return row

    async def detail(self, ident: UUID) -> dict[str, Any]:
        row, channel = await self._row(ident), await self._channel()
        stable, _, _ = await _served(self.db)
        baseline = await load(self.db, stable) or BUILTIN
        summary = self._summary(row, channel)
        summary["check"] |= {
            "baseline": row.baseline,
            "finished_at": _time(row.finished_at),
            **row.report,
        }
        return summary | {
            "digest": row.digest,
            "build": row.build,
            "document": row.document,
            "compared_with": stable,
            "changes": compare(baseline, build(row.version, row.document)),
            "approval": None
            if row.approver is None
            else {
                "by": row.approver_email,
                "at": _time(row.approved_at),
                "reason": row.approval_reason,
                "valid": row.approver_active,
            },
        }

    async def create(
        self, author: UUID, version: str, document: dict[str, Any], source: str
    ) -> UUID:
        candidate = build(version, document)
        if not compare(BUILTIN, candidate):
            raise ReleaseError(422, "NO_CHANGES")
        sha = digest(document)
        ident: UUID | None = await self.db.scalar(
            text("""
                INSERT INTO tuvi.rule_releases(version,document,digest,source,build,author)
                VALUES (:version,cast(:document AS jsonb),:digest,:source,:build,:author)
                ON CONFLICT (version) DO NOTHING RETURNING id
            """),
            {
                "version": version,
                "document": json.dumps(document, ensure_ascii=False),
                "digest": sha,
                "source": source,
                "build": self.build,
                "author": author,
            },
        )
        if ident is None:
            raise ReleaseError(409, "VERSION_EXISTS")
        await self.db.execute(
            text("INSERT INTO tuvi.rule_checks(release_id,digest) VALUES (:id,:digest)"),
            {"id": ident, "digest": sha},
        )
        return ident

    async def recheck(self, ident: UUID) -> None:
        changed = await self.db.scalar(
            text("""
                UPDATE tuvi.rule_checks SET state='queued', done=0, total=0, build=NULL,
                    baseline=NULL, report=DEFAULT, queued_at=clock_timestamp(), finished_at=NULL
                WHERE release_id=:id AND state IN ('passed','failed') RETURNING release_id
            """),
            {"id": ident},
        )
        if changed is None:
            await self._row(ident)
            raise ReleaseError(409, "CHECK_RUNNING")

    async def approve(self, ident: UUID, approver: UUID, digest_seen: str, reason: str) -> None:
        row = await self._row(ident)
        if row.author == approver:
            raise ReleaseError(403, "SELF_APPROVAL")
        if row.digest != digest_seen:
            raise ReleaseError(409, "RELEASE_CHANGED")
        if _state(row, await self._channel(), self.build) not in {"checked", "approval_void"}:
            raise ReleaseError(409, "RELEASE_NOT_READY")
        await self.db.execute(
            text("""
                INSERT INTO tuvi.rule_approvals(release_id,digest,approver,reason)
                VALUES (:id,:digest,:approver,:reason)
                ON CONFLICT (release_id) DO UPDATE SET digest=excluded.digest,
                    approver=excluded.approver, reason=excluded.reason,
                    approved_at=clock_timestamp()
            """),
            {"id": ident, "digest": row.digest, "approver": approver, "reason": reason},
        )

    async def _move(
        self, channel: Row[Any], stable: UUID | None, candidate: UUID | None, percent: int
    ) -> None:
        await self.db.execute(
            text("""
                UPDATE tuvi.rule_channel SET stable=:stable, candidate=:candidate,
                    percent=:percent, revision=revision+1, changed_at=clock_timestamp()
            """),
            {"stable": stable, "candidate": candidate, "percent": percent},
        )

    async def publish(self, ident: UUID, percent: int, revision: int) -> None:
        channel = await self._channel(lock=True)
        if channel.revision != revision:
            raise ReleaseError(409, "CHANNEL_CHANGED")
        # Hold the reviewer's role until commit, so a withdrawal and a publish cannot cross.
        await self.db.execute(
            text("""
                SELECT s.role FROM tuvi.staff_roles s JOIN tuvi.rule_approvals a
                    ON a.approver=s.account_id
                WHERE a.release_id=:id AND s.role='reviewer' FOR SHARE OF s
            """),
            {"id": ident},
        )
        row = await self._row(ident)
        state = _state(row, channel, self.build)
        if state not in {"approved", "candidate"}:
            raise ReleaseError(409, "RELEASE_NOT_READY")
        if state == "candidate" and not (
            row.approver_active and row.state == "passed" and row.check_build == self.build
        ):
            raise ReleaseError(409, "RELEASE_NOT_READY")
        if percent == 100:
            await self._move(channel, ident, None, 0)
        else:
            await self._move(channel, channel.stable, ident, percent)
        await self.db.execute(
            text("""
                UPDATE tuvi.rule_releases SET published_at=clock_timestamp()
                WHERE id=:id AND published_at IS NULL
            """),
            {"id": ident},
        )

    async def rollback(self, version: str, revision: int) -> None:
        """Point back at a published version. Nothing is deleted and no data is restored."""
        channel = await self._channel(lock=True)
        if channel.revision != revision:
            raise ReleaseError(409, "CHANNEL_CHANGED")
        target: UUID | None = None
        if version != BUILTIN.version:
            target = await self.db.scalar(
                text("""
                    SELECT id FROM tuvi.rule_releases
                    WHERE version=:version AND published_at IS NOT NULL
                """),
                {"version": version},
            )
            if target is None:
                raise ReleaseError(404, "NOT_FOUND")
        if target == channel.stable and channel.candidate is None:
            raise ReleaseError(409, "ALREADY_STABLE")
        if target is not None and target == channel.candidate:
            raise ReleaseError(409, "RELEASE_NOT_READY")
        await self._move(channel, target, None, 0)
