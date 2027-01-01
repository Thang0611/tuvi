import asyncio
import json
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch

from redis.exceptions import ConnectionError
from sqlalchemy.exc import OperationalError

from src.application.system_health import Health

REVISION = "0021_real_addresses"


async def stalled(*args: object) -> None:
    await asyncio.sleep(5)


class HealthTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.health = Health("db.invalid", "fake", "redis.invalid", "fake", 1, 0, 0.1)
        self.addAsyncCleanup(self.health.close)
        self.sessions = self.enterContext(patch.object(self.health.db, "sessions"))
        self.session = self.sessions.return_value.__aenter__.return_value
        self.query = self.session.scalars = AsyncMock(return_value=MagicMock())
        self.query.return_value.all.return_value = [REVISION]
        self.ping = self.enterContext(
            patch.object(self.health.cache.client, "ping", AsyncMock(return_value=True))
        )

    async def test_schema_requires_exact_head(self) -> None:
        for versions in ([], ["0003_previews"], [REVISION, "extra"]):
            self.query.return_value.all.return_value = versions
            self.assertEqual(await self.health.readiness(), "SCHEMA_NOT_READY")
            self.assertEqual(
                (await self.health.services())["database"],
                {"status": "degraded", "schema": "incompatible"},
            )

    async def test_database_failure_and_recovery(self) -> None:
        self.query.side_effect = OperationalError(None, None, Exception("private"))
        self.assertEqual(await self.health.readiness(), "DEPENDENCY_UNAVAILABLE")
        self.assertEqual(
            (await self.health.services())["database"],
            {"status": "unavailable", "schema": "unknown"},
        )
        self.query.side_effect = None
        self.assertIsNone(await self.health.readiness())

    async def test_redis_independent_and_recovers(self) -> None:
        self.ping.side_effect = ConnectionError("private")
        self.assertIsNone(await self.health.readiness())
        self.ping.assert_not_called()
        expected = json.loads(Path("contracts/examples/internal.json").read_text())
        self.assertEqual(await self.health.services(), expected["services"])
        self.ping.side_effect = None
        self.assertEqual((await self.health.services())["redis"], {"status": "healthy"})

    async def test_pool_and_query_timeout(self) -> None:
        for operation in (self.sessions.return_value.__aenter__, self.query):
            operation.side_effect = stalled
            async with asyncio.timeout(0.5):
                self.assertEqual(await self.health.readiness(), "DEPENDENCY_UNAVAILABLE")
            operation.side_effect = None
            self.assertIsNone(await self.health.readiness())

    async def test_slow_dependencies_share_deadline(self) -> None:
        self.ping.side_effect = self.query.side_effect = stalled
        async with asyncio.timeout(0.5):
            result = await self.health.services()
        self.assertEqual(result["database"]["status"], "unavailable")
        self.assertEqual(result["redis"]["status"], "unavailable")

    async def test_slow_rollback_does_not_delay_response(self) -> None:
        release = asyncio.Event()
        cleaned = asyncio.Event()

        async def slow_cleanup(*args: object) -> None:
            try:
                await stalled()
            finally:
                await release.wait()
                cleaned.set()

        self.query.side_effect = slow_cleanup
        try:
            async with asyncio.timeout(0.5):
                self.assertEqual(await self.health.readiness(), "DEPENDENCY_UNAVAILABLE")
            self.assertFalse(cleaned.is_set())
            self.query.side_effect = None
            self.assertIsNone(await self.health.readiness())
        finally:
            release.set()
        await asyncio.wait_for(cleaned.wait(), 0.5)

    async def test_missing_revision_table(self) -> None:
        from psycopg.errors import UndefinedTable

        self.query.side_effect = OperationalError(None, None, UndefinedTable())
        self.assertEqual(await self.health.readiness(), "SCHEMA_NOT_READY")

    async def test_slow_redis_preserves_database_result(self) -> None:
        self.ping.side_effect = stalled
        result = await self.health.services()
        self.assertEqual(result["database"]["schema"], "compatible")
        self.assertEqual(result["redis"]["status"], "unavailable")

    async def test_close_drains_repeated_timeouts(self) -> None:
        release = asyncio.Event()

        async def slow_cleanup(*args: object) -> None:
            try:
                await stalled()
            finally:
                await release.wait()

        self.query.side_effect = slow_cleanup
        for _ in range(3):
            self.assertEqual(await self.health.readiness(), "DEPENDENCY_UNAVAILABLE")
        self.assertEqual(len(self.health.pending), 3)
        try:
            await self.health.close()
            self.assertFalse(self.health.pending)
        finally:
            release.set()
