import json
import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.adapters import releases
from src.application import charts
from src.domain.rulesets import BUILTIN, RuleSet

REVISION = "0021_real_addresses"


class Database:
    def __init__(self, host: str, password: str, pool_size: int, max_overflow: int, timeout: float):
        self.engine = create_async_engine(
            URL.create(
                "postgresql+psycopg",
                username="tuvi_api",
                password=password,
                host=host,
                database="tuvi",
            ),
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=timeout,
            pool_pre_ping=True,
            hide_parameters=True,
            connect_args={
                "connect_timeout": math.ceil(timeout),
                "options": f"-c statement_timeout={max(1, int(timeout * 1000))}",
            },
        )
        self.sessions = async_sessionmaker(self.engine)

    async def compatible(self) -> bool | None:
        try:
            async with self.sessions() as session:
                versions = await session.scalars(
                    text("SELECT version_num FROM tuvi.alembic_version")
                )
                return versions.all() == [REVISION]
        except DBAPIError as error:
            if getattr(error.orig, "sqlstate", None) in {"42P01", "42703", "3F000"}:
                return False
            return None
        except SQLAlchemyError, OSError:
            return None

    async def published(self, slug: str) -> tuple[int, object] | None:
        async with self.sessions() as session:
            row = (
                await session.execute(
                    text("SELECT version, payload FROM tuvi.published_content WHERE slug=:slug"),
                    {"slug": slug},
                )
            ).one_or_none()
            return None if row is None else (row.version, row.payload)

    async def save_preview(
        self,
        previous: str | None,
        fresh: str,
        data: dict[str, Any],
        nickname: str | None,
        context: dict[str, str] | None,
    ) -> tuple[UUID, datetime, bool]:
        async with self.sessions.begin() as session:
            # Pin the version now, so confirming later uses the rules this visitor was shown.
            data["result"]["rules_version"] = await releases.version_for(session, previous or fresh)
            result = await session.execute(
                text("SELECT * FROM tuvi.save_preview(:prior,:fresh,:birth,:nick,:context)"),
                {
                    "prior": previous,
                    "fresh": fresh,
                    "birth": json.dumps(data, ensure_ascii=False),
                    "nick": nickname,
                    "context": json.dumps(context) if context is not None else None,
                },
            )
            row = result.one()
            return row.preview_id, row.expires_at.astimezone(UTC), row.rotated

    async def delete_preview(self, secret: str, ident: UUID) -> str:
        async with self.sessions.begin() as session:
            await session.execute(
                text("SELECT tuvi.delete_draft_shares(:secret,:ident)"),
                {"secret": secret, "ident": ident},
            )
            result = await session.scalar(
                text("SELECT tuvi.delete_preview(:secret,:ident)"),
                {"secret": secret, "ident": ident},
            )
            return str(result)

    async def purge_previews(self) -> None:
        async with self.sessions.begin() as session:
            await session.execute(text("SELECT tuvi.purge_previews()"))

    async def create_chart(
        self, secret: str, preview_id: UUID, key: UUID, expected: str, enabled: bool
    ) -> UUID:
        async with self.sessions.begin() as session:
            result = await session.execute(
                text("SELECT * FROM tuvi.lock_chart_preview(:secret,:target,:key)"),
                {"secret": secret, "target": preview_id, "key": key},
            )
            row = result.one()
            charts.check_access(row.state)
            existing: UUID | None = row.existing_id
            # A chart already created stays reachable after its version is withdrawn.
            served = existing is not None or await releases.is_served(session, expected)
            birth = charts.confirmed_birth(json.loads(row.draft), expected, enabled, served)
            if existing is not None:
                # Never replay a success for a damaged or expired snapshot.
                await self.read_chart_in(session, secret, existing)
                return existing
            ruleset = await releases.load(session, expected)
            if ruleset is None:
                raise charts.ChartError("RULES_CHANGED")
            facts = charts.snapshot(birth, ruleset)
            ident: UUID | None = await session.scalar(
                text("SELECT tuvi.save_chart(:secret,:target,:facts)"),
                {
                    "secret": secret,
                    "target": preview_id,
                    "facts": json.dumps(facts, ensure_ascii=False),
                },
            )
            if ident is None:
                raise charts.ChartError("PREVIEW_EXPIRED")
            return ident

    async def read_chart_in(
        self, session: AsyncSession, secret: str, ident: UUID
    ) -> dict[str, Any]:
        result = await session.execute(
            text("SELECT * FROM tuvi.read_chart(:secret,:ident)"),
            {"secret": secret, "ident": ident},
        )
        row = result.one()
        charts.check_access(row.state)
        return charts.validate_snapshot(
            json.loads(row.facts), row.rules_version, row.calendar_version
        )

    async def read_chart(self, secret: str, ident: UUID) -> dict[str, Any]:
        async with self.sessions() as session:
            return await self.read_chart_in(session, secret, ident)

    async def rules(self, version: str) -> RuleSet:
        """Rules a stored chart was cast with. Older built-in versions use the current tables."""
        async with self.sessions() as session:
            return await releases.load(session, version) or BUILTIN

    async def close(self) -> None:
        await self.engine.dispose()
