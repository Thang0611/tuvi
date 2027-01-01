"""The knowledge library in PostgreSQL: imports, releases, revoked sources and the serving copy.

Statements are only added. What readers get is one pointer to a release plus the revoked sources
and the verdicts of people, so publishing, rolling back and revoking all take effect at once.
"""

import json
import logging
from asyncio import Lock, timeout
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters.database import Database
from src.adapters.releases import ReleaseError, utc
from src.domain.knowledge.evidence import Library
from src.domain.knowledge.pack import CHECKER, KINDS, canon, verify
from src.domain.knowledge.words import describe, difference

PAGE = 50
# The last verdict on a statement is the one that counts.
_REVIEWS = """
    SELECT DISTINCT ON (unit_id) unit_id, verdict, reviewer, reference, reviewed_on
    FROM tuvi.kb_expert_reviews ORDER BY unit_id, id DESC
"""


# --- The serving copy


@dataclass(frozen=True)
class Served:
    version: str
    library: Library
    # What people with the knowledge said about a statement, by its ID.
    reviews: Mapping[str, Mapping[str, str]]


class Shelf:
    """Keeps the serving library of one process until the channel says something changed."""

    def __init__(self) -> None:
        self._kept: tuple[tuple[UUID | None, int], Served | None] | None = None
        self._loading = Lock()

    async def serving(self, db: AsyncSession) -> Served | None:
        channel = await _channel(db)
        key = (channel.release_id, channel.revision)
        if self._kept is None or self._kept[0] != key:
            # Loading takes most of the time a request has. Several at once would all run out of it.
            async with self._loading:
                if self._kept is None or self._kept[0] != key:
                    self._kept = key, await _load(db, channel.release_id)
        return self._kept[1]

    async def warm(self, db: Database) -> None:
        """Before the first visitor asks. Without it that visitor waits, and nothing else is lost."""
        try:
            async with timeout(20), db.sessions.begin() as session:
                await self.serving(session)
        except TimeoutError, SQLAlchemyError, OSError:
            logging.getLogger("tuvi.knowledge").warning("The library is not warm")


async def _channel(db: AsyncSession, *, lock: bool = False) -> Row[Any]:
    query = "SELECT release_id,revision,changed_at FROM tuvi.kb_channel"
    return (await db.execute(text(query + (" FOR UPDATE" if lock else "")))).one()


async def _load(db: AsyncSession, release: UUID | None) -> Served | None:
    if release is None:
        return None
    version = await db.scalar(
        text("SELECT version FROM tuvi.kb_releases WHERE id=:id"), {"id": release}
    )
    packs = (
        await db.execute(
            text("""
                SELECT p.id, p.source_id, p.profile FROM tuvi.kb_release_packs r
                JOIN tuvi.kb_packs p ON p.id=r.pack_id
                JOIN tuvi.kb_sources s ON s.id=p.source_id
                WHERE r.release_id=:id AND s.revoked_at IS NULL ORDER BY p.source_id
            """),
            {"id": release},
        )
    ).all()
    # A release with every book withdrawn says nothing, so it is not being read by anybody.
    if not packs:
        return None
    reviews = {row.unit_id: _review(row) for row in await db.execute(text(_REVIEWS))}
    units = []
    for pack in packs:
        rows = await db.execute(
            text("""
                SELECT id, body FROM tuvi.kb_units WHERE pack_id=:id AND usable ORDER BY position
            """),
            {"id": pack.id},
        )
        units += [
            row.body | {"id": row.id, "source": pack.source_id}
            for row in rows
            if reviews.get(row.id, {}).get("verdict") != "rejected"
        ]
    return Served(str(version), Library([pack.profile for pack in packs], units), reviews)


def _review(row: Row[Any]) -> dict[str, str]:
    return {
        "verdict": row.verdict,
        "reviewer": row.reviewer,
        "reference": row.reference,
        "reviewed_on": row.reviewed_on.isoformat(),
    }


# --- Changing what is served


async def _changed(db: AsyncSession, release: UUID | None) -> None:
    await db.execute(
        text("""
            UPDATE tuvi.kb_channel SET release_id=:release, revision=revision+1,
                changed_at=clock_timestamp()
        """),
        {"release": release},
    )


async def _claim(db: AsyncSession, revision: int | None) -> Row[Any]:
    """Locks the channel. None is for the owner at the server, who sees no page to go stale."""
    channel = await _channel(db, lock=True)
    if revision is not None and channel.revision != revision:
        raise ReleaseError(409, "CHANNEL_CHANGED")
    return channel


async def publish(
    db: AsyncSession,
    version: str,
    packs: Sequence[UUID],
    reason: str,
    *,
    author: UUID | None = None,
    revision: int | None = None,
) -> None:
    await _claim(db, revision)
    rows = (
        await db.execute(
            text("""
                SELECT p.id, p.source_id, p.checker, s.revoked_at FROM tuvi.kb_packs p
                JOIN tuvi.kb_sources s ON s.id=p.source_id WHERE p.id=ANY(:ids)
            """),
            {"ids": list(packs)},
        )
    ).all()
    if len(rows) != len(packs):
        raise ReleaseError(404, "NOT_FOUND")
    if len({row.source_id for row in rows}) != len(rows):
        raise ValueError("One pack per source")
    if any(row.checker != CHECKER or row.revoked_at for row in rows):
        raise ReleaseError(409, "PACK_NOT_READY")
    release: UUID | None = await db.scalar(
        text("""
            INSERT INTO tuvi.kb_releases(version,reason,author) VALUES (:version,:reason,:author)
            ON CONFLICT (version) DO NOTHING RETURNING id
        """),
        {"version": version, "reason": reason, "author": author},
    )
    if release is None:
        raise ReleaseError(409, "VERSION_EXISTS")
    await db.execute(
        text("""
            INSERT INTO tuvi.kb_release_packs(release_id,source_id,pack_id)
            VALUES (:release,:source,:pack)
        """),
        [{"release": release, "source": row.source_id, "pack": row.id} for row in rows],
    )
    await _changed(db, release)


async def roll_back(db: AsyncSession, version: str | None, *, revision: int | None = None) -> None:
    """Points at an earlier release. None serves no knowledge at all; charts stay as they are."""
    channel = await _claim(db, revision)
    target: UUID | None = None
    if version is not None:
        target = await db.scalar(
            text("SELECT id FROM tuvi.kb_releases WHERE version=:version"), {"version": version}
        )
        if target is None:
            raise ReleaseError(404, "NOT_FOUND")
    if target == channel.release_id:
        raise ReleaseError(409, "ALREADY_STABLE")
    await _changed(db, target)


async def revoke(
    db: AsyncSession, source: str, revoked: bool, reason: str, *, revision: int | None = None
) -> None:
    """Withdraws a source from every later read, or allows it again."""
    channel = await _claim(db, revision)
    done = await db.scalar(
        text("""
            UPDATE tuvi.kb_sources SET revoked_at=CASE WHEN :revoked THEN clock_timestamp() END,
                revoked_reason=CASE WHEN :revoked THEN :reason ELSE '' END
            WHERE id=:id AND (revoked_at IS NOT NULL)<>:revoked RETURNING id
        """),
        {"id": source, "revoked": revoked, "reason": reason},
    )
    if done is None:
        known = await db.scalar(text("SELECT id FROM tuvi.kb_sources WHERE id=:id"), {"id": source})
        raise ReleaseError(409, "NO_CHANGES") if known else ReleaseError(404, "NOT_FOUND")
    await _changed(db, channel.release_id)


# --- Commands of the server owner. The API role may not write these tables.


async def store(db: AsyncSession, pack: Any) -> tuple[UUID, bool]:
    """Keeps a pack whole, or raises ValueError with the reasons. True when it is new."""
    problems = verify(pack)
    if not problems and pack["checker"] != CHECKER:
        problems = [f"gói dựng bằng bản đọc {pack['checker']}, mã này cần {CHECKER}"]
    if problems:
        raise ValueError(*problems)
    source, digest = pack["source"], sha256(canon(pack).encode()).hexdigest()
    await db.execute(
        text("""
            INSERT INTO tuvi.kb_sources(id,title) VALUES (:id,:title)
            ON CONFLICT (id) DO UPDATE SET title=excluded.title
        """),
        {"id": source["id"], "title": source["title"]},
    )
    ident: UUID | None = await db.scalar(
        text("""
            INSERT INTO tuvi.kb_packs(source_id,digest,checker,profile,summary)
            VALUES (:source,:digest,:checker,cast(:profile AS jsonb),cast(:summary AS jsonb))
            ON CONFLICT (digest) DO NOTHING RETURNING id
        """),
        {
            "source": source["id"],
            "digest": digest,
            "checker": CHECKER,
            "profile": canon(source),
            "summary": canon(_summary(pack)),
        },
    )
    if ident is None:
        found = await db.scalar(
            text("SELECT id FROM tuvi.kb_packs WHERE digest=:digest"), {"digest": digest}
        )
        return UUID(str(found)), False
    await db.execute(
        text("""
            INSERT INTO tuvi.kb_units(pack_id,position,id,body)
            VALUES (:pack,:position,:id,cast(:body AS jsonb))
        """),
        _rows(ident, pack["units"]),
    )
    return ident, True


def _rows(pack: UUID, units: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for position, unit in enumerate(units):
        body = {key: value for key, value in unit.items() if key != "id"}
        rows.append(
            {
                "pack": pack,
                "position": position,
                "id": unit["id"],
                "body": json.dumps(body, ensure_ascii=False),
            }
        )
    return rows


def _summary(pack: Mapping[str, Any]) -> dict[str, Any]:
    usable = [unit for unit in pack["units"] if not unit["problems"]]
    kinds = Counter(unit["kind"] for unit in usable)
    return {
        "lines": len(pack["lines"]),
        "kinds": {name: kinds[name] for name in KINDS},
        "quarantined": len(pack["units"]) - len(usable),
        "problems": Counter(name for unit in pack["units"] for name in unit["problems"]),
    }


async def review(
    db: AsyncSession, unit: str, verdict: str, reviewer: str, reference: str, on: date
) -> None:
    """Records what a named person says about a statement. No program calls this."""
    channel = await _claim(db, None)
    if not await db.scalar(
        text("SELECT count(*) FROM tuvi.kb_units WHERE id=:unit"), {"unit": unit}
    ):
        raise ReleaseError(404, "NOT_FOUND")
    await db.execute(
        text("""
            INSERT INTO tuvi.kb_expert_reviews(unit_id,verdict,reviewer,reference,reviewed_on)
            VALUES (:unit,:verdict,:reviewer,:reference,:on)
        """),
        {"unit": unit, "verdict": verdict, "reviewer": reviewer, "reference": reference, "on": on},
    )
    await _changed(db, channel.release_id)


# --- Reading for the staff area

_PACKS = f"""
    SELECT p.id, p.source_id, p.checker, p.profile, p.summary, p.imported_at, s.revoked_at,
        count(*) FILTER (WHERE v.verdict='verified') AS verified,
        count(*) FILTER (WHERE v.verdict='rejected') AS rejected
    FROM tuvi.kb_packs p JOIN tuvi.kb_sources s ON s.id=p.source_id
    LEFT JOIN (SELECT u.pack_id, r.verdict FROM tuvi.kb_units u JOIN ({_REVIEWS}) r
        ON r.unit_id=u.id) v ON v.pack_id=p.id
"""


def _pack(row: Row[Any]) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "source": row.source_id,
        "title": row.profile["title"],
        "imported_at": utc(row.imported_at),
        "ready": row.checker == CHECKER and row.revoked_at is None,
        "lines": row.summary["lines"],
        "kinds": row.summary["kinds"],
        "quarantined": row.summary["quarantined"],
        "verified": row.verified,
        "rejected": row.rejected,
    }


async def board(db: AsyncSession) -> dict[str, Any]:
    channel = await _channel(db)
    sources = await db.execute(text("SELECT * FROM tuvi.kb_sources ORDER BY title, id"))
    packs = await db.execute(
        text(_PACKS + " GROUP BY p.id, s.revoked_at ORDER BY p.imported_at DESC LIMIT 100")
    )
    releases = await db.execute(
        text("""
            SELECT r.id, r.version, r.reason, r.created_at, a.email,
                array(SELECT pack_id FROM tuvi.kb_release_packs WHERE release_id=r.id
                    ORDER BY source_id) AS packs
            FROM tuvi.kb_releases r LEFT JOIN tuvi.accounts a ON a.id=r.author
            ORDER BY r.created_at DESC LIMIT 100
        """)
    )
    items = [
        {
            "version": row.version,
            "reason": row.reason,
            "author": row.email,
            "created_at": utc(row.created_at),
            "serving": row.id == channel.release_id,
            "packs": [str(ident) for ident in row.packs],
        }
        for row in releases
    ]
    return {
        "channel": {
            "version": next((item["version"] for item in items if item["serving"]), None),
            "revision": channel.revision,
            "changed_at": utc(channel.changed_at),
        },
        "sources": [
            {
                "id": row.id,
                "title": row.title,
                "revoked_at": utc(row.revoked_at),
                "revoked_reason": row.revoked_reason,
            }
            for row in sources
        ],
        "packs": [_pack(row) for row in packs],
        "releases": items,
    }


async def pack(
    db: AsyncSession, ident: UUID, scope: str | None, kind: str | None, after: int
) -> dict[str, Any]:
    row = (
        await db.execute(
            text(_PACKS + " WHERE p.id=:id GROUP BY p.id, s.revoked_at"), {"id": ident}
        )
    ).one_or_none()
    if row is None:
        raise ReleaseError(404, "NOT_FOUND")
    held = kind == "cach_ly"
    found = (
        await db.execute(
            text(f"""
                SELECT u.position, u.id, u.body, r.unit_id, r.verdict, r.reviewer, r.reference,
                    r.reviewed_on
                FROM tuvi.kb_units u LEFT JOIN ({_REVIEWS}) r ON r.unit_id=u.id
                WHERE u.pack_id=:id AND u.position>:after
                    AND (cast(:scope AS text) IS NULL
                        OR u.body->'scope' @> to_jsonb(cast(:scope AS text)))
                    AND (cast(:kind AS text) IS NULL OR u.body->>'kind'=:kind)
                    AND (NOT :held OR NOT u.usable)
                ORDER BY u.position LIMIT :limit
            """),
            {
                "id": ident,
                "after": after,
                "scope": scope,
                "kind": None if held else kind,
                "held": held,
                "limit": PAGE + 1,
            },
        )
    ).all()
    profile = row.profile
    return {
        "pack": _pack(row),
        "profile": {
            **{
                key: profile[key]
                for key in ("author", "authorship", "edition", "lineage", "school", "rights")
            },
            "options": profile["options"],
            "differences": [difference(cell) for cell in profile.get("differences", ())],
            "corrections": profile.get("measured", {}).get("corrections", 0),
        },
        "problems": row.summary["problems"],
        "units": [_unit(item) for item in found[:PAGE]],
        "next": found[PAGE - 1].position if len(found) > PAGE else None,
    }


def _unit(row: Row[Any]) -> dict[str, Any]:
    body = row.body
    return {
        "position": row.position,
        "id": row.id,
        **{
            key: body[key]
            for key in (
                "scope", "path", "pages", "quote", "kind", "layer", "polarity", "care", "notes",
                "problems",
            )
        },
        "condition": describe(body["when"]) if body["when"] else None,
        "expert": _review(row) if row.unit_id else None,
    }  # fmt: skip
