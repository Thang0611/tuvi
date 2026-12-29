import asyncio
import math
from collections.abc import Coroutine

from src.adapters.cache import Cache
from src.adapters.database import Database


class Health:
    def __init__(
        self,
        db_host: str,
        db_password: str,
        redis_host: str,
        redis_password: str,
        pool_size: int,
        max_overflow: int,
        timeout: float,
    ):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Invalid health timeout")
        self.timeout = min(timeout, 1.8)
        self.db = Database(db_host, db_password, pool_size, max_overflow, self.timeout)
        self.cache = Cache(redis_host, redis_password, self.timeout)
        self.pending: set[asyncio.Task[bool | None]] = set()

    async def _probe(self, check: Coroutine[object, object, bool | None]) -> bool | None:
        # Driver cancellation and rollback may outlive the HTTP deadline.
        task = asyncio.create_task(check)
        self.pending.add(task)
        task.add_done_callback(self._retire)
        try:
            done, _ = await asyncio.wait({task}, timeout=self.timeout)
            return task.result() if done else None
        finally:
            if not task.done():
                task.cancel()

    def _retire(self, task: asyncio.Task[bool | None]) -> None:
        self.pending.discard(task)
        # Retrieve late exceptions too. A timed-out caller no longer awaits this task.
        if not task.cancelled():
            task.exception()

    async def readiness(self) -> str | None:
        compatible = await self._probe(self.db.compatible())
        if compatible is None:
            return "DEPENDENCY_UNAVAILABLE"
        return None if compatible else "SCHEMA_NOT_READY"

    async def services(self) -> dict[str, dict[str, str | None]]:
        compatible, redis = await asyncio.gather(
            self._probe(self.db.compatible()), self._probe(self.cache.available())
        )
        database: dict[str, str | None] = {"status": "unavailable", "schema": "unknown"}
        if compatible is not None:
            database = {
                "status": "healthy" if compatible else "degraded",
                "schema": "compatible" if compatible else "incompatible",
            }
        return {
            "api": {"status": "healthy"},
            "database": database,
            "redis": {"status": "healthy" if redis else "unavailable"},
            "worker": {"status": "unknown", "last_success_at": None},
        }

    async def close(self) -> None:
        if self.pending:
            _, unfinished = await asyncio.wait(self.pending.copy(), timeout=self.timeout)
            for task in unfinished:
                task.cancel()
            if unfinished:
                await asyncio.gather(*unfinished, return_exceptions=True)
        await asyncio.gather(self.db.close(), self.cache.close())
