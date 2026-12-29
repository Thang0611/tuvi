import math

from sqlalchemy import URL, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

REVISION = "0002_public_content"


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

    async def close(self) -> None:
        await self.engine.dispose()
