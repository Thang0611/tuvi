"""Questions about a saved chart in PostgreSQL. A profile has one conversation, since its birth never
changes, and every question in it is a reading of its own that the same worker writes.
"""

import json
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters.readings import WHOLE, Readings
from src.adapters.shop import Shop
from src.application.chat import same
from src.application.reading import ACTIVE, LOCK, ReadingError

# How many a page shows. The export of the profile has all of them.
PAGE = 50
_LEFT_OUT = ("evidence", "sources")


class Threads:
    def __init__(self, readings: Readings) -> None:
        self.readings = readings
        self.key = readings.key

    @property
    def db(self) -> AsyncSession:
        return self.readings.db

    async def of(self, profile: UUID) -> Row[Any] | None:
        return (
            await self.db.execute(
                text("SELECT id, created_at FROM tuvi.threads WHERE profile_id=:profile"),
                {"profile": profile},
            )
        ).one_or_none()

    async def opened(self, profile: UUID) -> Row[Any]:
        """The conversation of a profile. Asking twice opens one."""
        await self.db.execute(
            text("INSERT INTO tuvi.threads(profile_id) VALUES (:profile) ON CONFLICT DO NOTHING"),
            {"profile": profile},
        )
        found = await self.of(profile)
        assert found
        return found

    async def profile(self, owner: UUID, thread: UUID) -> UUID:
        found: UUID | None = await self.db.scalar(
            text("""
                SELECT p.id FROM tuvi.threads t JOIN tuvi.profiles p ON p.id=t.profile_id
                WHERE t.id=:thread AND p.owner_id=:owner AND p.deleted_at IS NULL
            """),
            {"thread": thread, "owner": owner},
        )
        if found is None:
            raise ReadingError(404, "NOT_FOUND")
        return found

    async def messages(self, thread: UUID) -> list[dict[str, Any]]:
        """The last questions with their answers, oldest first, without the quotations behind them."""
        rows = (
            await self.db.execute(
                text(f"""
                    SELECT {WHOLE} FROM tuvi.readings WHERE thread_id=:thread
                    ORDER BY created_at DESC, id LIMIT {PAGE}
                """),
                {"thread": thread, "key": self.key},
            )
        ).all()
        return [
            {name: value for name, value in item.items() if name not in _LEFT_OUT}
            for item in await self.readings.shown(rows[::-1])
        ]

    async def known(
        self, owner: UUID, request_key: UUID, thread: UUID, said: str, about: str | None
    ) -> UUID | None:
        """The question this key was used for. Another question needs another key."""
        row = (
            await self.db.execute(
                text("""
                    SELECT id, thread_id, tuvi.profile_decrypt(encrypted_pack,:key) AS pack
                    FROM tuvi.readings WHERE owner_id=:owner AND request_key=:request_key
                """),
                {"owner": owner, "request_key": request_key, "key": self.key},
            )
        ).one_or_none()
        if row is None:
            return None
        if row.thread_id != thread or not same(json.loads(row.pack)["question"], said, about):
            raise ReadingError(409, "IDEMPOTENCY_CONFLICT")
        found: UUID = row.id
        return found

    async def ask(
        self,
        owner: UUID,
        profile: UUID,
        thread: UUID,
        request_key: UUID,
        pack: Mapping[str, Any],
        said: str,
        about: str | None,
        shop: Shop | None = None,
    ) -> UUID:
        await self.db.execute(text(LOCK))
        # It may have been deleted since it was looked up. From here on that has to wait.
        await self.profile(owner, thread)
        if ident := await self.known(owner, request_key, thread, said, about):
            return ident
        busy = await self.db.scalar(
            text(f"""
                SELECT EXISTS (SELECT FROM tuvi.readings
                    WHERE thread_id=:thread AND state IN {ACTIVE})
            """),
            {"thread": thread},
        )
        if busy:
            raise ReadingError(409, "QUESTION_RUNNING")
        config = await self.readings.settings()
        return await self.readings.taken(owner, profile, request_key, pack, config, thread, shop)

    async def delete(self, owner: UUID, thread: UUID) -> None:
        await self.db.execute(text(LOCK))
        if not await self.db.scalar(
            text("SELECT tuvi.delete_thread(:thread,:owner)"), {"thread": thread, "owner": owner}
        ):
            raise ReadingError(404, "NOT_FOUND")
