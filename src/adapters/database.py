import json
import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

REVISION = "0003_previews"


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
            result = await session.scalar(
                text("SELECT tuvi.delete_preview(:secret,:ident)"),
                {"secret": secret, "ident": ident},
            )
            return str(result)

    async def purge_previews(self) -> None:
        async with self.sessions.begin() as session:
            await session.execute(text("SELECT tuvi.purge_previews()"))

    async def close(self) -> None:
        await self.engine.dispose()
