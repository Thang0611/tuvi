import asyncio
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from redis.asyncio.client import Pipeline
from redis.exceptions import ConnectionError

from apps.api.main import create_app
from apps.api.settings import Settings
from src.application.system_health import Health

NOW = 1_700_000_000_123_457
EPOCH = "a" * 40
FIELDS = {
    "epoch": EPOCH,
    "session": "3818610c-aa08-46e5-b203-be4db17dbd61",
    "started_us": str(NOW - 120_000_000),
    "heartbeat_us": str(NOW),
    "success_us": str(NOW - 1),
    "sent_us": str(NOW - 2),
}
UNKNOWN = {"status": "unknown", "last_success_at": None}


def snapshot(fields: dict[str, str]) -> list[object]:
    return [{"run_id": EPOCH}, fields, divmod(NOW, 1_000_000)]


class WorkerStatusTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.clock = self.enterContext(
            patch("src.application.system_health.monotonic_ns", return_value=1000)
        )
        self.health = Health(
            "db.invalid",
            "fake",
            "redis.invalid",
            "fake",
            1,
            0,
            0.1,
            worker_enabled=True,
            environment="test",
        )
        self.addAsyncCleanup(self.health.close)
        self.db = self.enterContext(patch.object(self.health.db, "compatible", return_value=True))
        self.read = self.enterContext(
            patch.object(Pipeline, "execute", return_value=snapshot(FIELDS))
        )

    async def test_readiness_and_outage_recovery(self) -> None:
        self.read.side_effect = ConnectionError("private")
        self.assertIsNone(await self.health.readiness())
        self.read.assert_not_called()
        services = await self.health.services()
        self.assertEqual(services["redis"]["status"], "unavailable")
        self.assertEqual(services["worker"], UNKNOWN)
        self.read.side_effect = None
        recovered = await self.health.services()
        self.assertEqual(recovered["redis"]["status"], "healthy")
        self.assertEqual(
            recovered["worker"],
            {"status": "healthy", "last_success_at": "2023-11-14T22:13:20.123456Z"},
        )

    async def test_oldest_signal_at_microsecond_boundaries(self) -> None:
        for field in ("heartbeat_us", "success_us"):
            for age, expected in (
                (59_999_999, "healthy"),
                (60_000_000, "degraded"),
                (89_999_999, "degraded"),
                (90_000_000, "unavailable"),
            ):
                with self.subTest(field=field, age=age):
                    fields = {**FIELDS, field: str(NOW - age)}
                    if field == "success_us":
                        fields["sent_us"] = str(NOW - age - 1)
                    self.read.return_value = snapshot(fields)
                    worker = (await self.health.services())["worker"]
                    self.assertEqual(worker["status"], expected)
                    self.assertIsNotNone(worker["last_success_at"])

    async def test_incomplete_signals_use_start_time(self) -> None:
        for missing in (
            {"heartbeat_us"},
            {"success_us", "sent_us"},
            {"session", "heartbeat_us", "success_us", "sent_us"},
        ):
            for age, expected in (
                (59_999_999, "starting"),
                (60_000_000, "degraded"),
                (90_000_000, "unavailable"),
            ):
                with self.subTest(missing=missing, age=age):
                    fields = {k: v for k, v in FIELDS.items() if k not in missing}
                    fields["started_us"] = str(NOW - age)
                    self.read.return_value = snapshot(fields)
                    worker = (await self.health.services())["worker"]
                    self.assertEqual(worker["status"], expected)
                    if "success_us" in missing:
                        self.assertIsNone(worker["last_success_at"])

    async def test_empty_hash_ages_from_api_start(self) -> None:
        self.read.return_value = snapshot({})
        for age, expected in (
            (59_999_999, "starting"),
            (60_000_000, "degraded"),
            (90_000_000, "unavailable"),
        ):
            self.clock.return_value = (age + 1) * 1000
            worker = (await self.health.services())["worker"]
            self.assertEqual(worker, {"status": expected, "last_success_at": None})

    async def test_invalid_or_stale_data_never_reports_success(self) -> None:
        for bad in (
            snapshot({**FIELDS, "epoch": "b" * 40}),
            snapshot({**FIELDS, "session": "invalid"}),
            snapshot({**FIELDS, "started_us": str(NOW)}),
            snapshot({**FIELDS, "heartbeat_us": str(NOW + 1)}),
            snapshot({**FIELDS, "success_us": str(NOW + 1)}),
            snapshot({**FIELDS, "sent_us": str(NOW)}),
            snapshot({**FIELDS, "sent_us": str(NOW - 10_000_001)}),
            snapshot({k: v for k, v in FIELDS.items() if k != "sent_us"}),
            snapshot({k: v for k, v in FIELDS.items() if k != "success_us"}),
            snapshot({**FIELDS, "success_us": "1.7e15"}),
            snapshot({**FIELDS, "started_us": "-1"}),
            snapshot({**FIELDS, "success_us": "9" * 100}),
            *(
                snapshot({k: v for k, v in FIELDS.items() if k != key})
                for key in ("epoch", "started_us", "session")
            ),
            [{}, FIELDS, divmod(NOW, 1_000_000)],
            [{"run_id": EPOCH}, FIELDS, (NOW // 1_000_000, 1_000_000)],
            [{"run_id": EPOCH}, FIELDS, (NOW // 1_000_000 + 1, True)],
            [{"run_id": EPOCH}, None, divmod(NOW, 1_000_000)],
        ):
            with self.subTest(bad=bad):
                self.read.return_value = bad
                services = await self.health.services()
                self.assertEqual(services["worker"], UNKNOWN)
                self.assertEqual(services["database"]["status"], "healthy")

    async def test_db_timeout_keeps_worker_result(self) -> None:
        async def slow_db() -> None:
            await asyncio.sleep(5)

        self.db.side_effect = slow_db
        async with asyncio.timeout(0.5):
            result = await self.health.services()
        self.assertEqual(result["database"]["status"], "unavailable")
        self.assertEqual(result["redis"]["status"], "healthy")
        self.assertEqual(result["worker"]["status"], "healthy")

    async def test_parallel_timeout_keeps_db_and_cancels_read(self) -> None:
        started, cancelled = asyncio.Event(), asyncio.Event()

        async def db() -> bool:
            await started.wait()
            return True

        async def slow_read() -> None:
            started.set()
            try:
                await asyncio.sleep(5)
            finally:
                cancelled.set()

        self.db.side_effect = db
        self.read.side_effect = slow_read
        async with asyncio.timeout(0.5):
            result = await self.health.services()
            await cancelled.wait()
        self.assertEqual(result["database"]["status"], "healthy")
        self.assertEqual(result["redis"]["status"], "unavailable")
        self.assertEqual(result["worker"], UNKNOWN)


@pytest.fixture
def api_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for index, name in enumerate(("api", "redis", "status_admin", "status_viewer")):
        (tmp_path / name).write_text(str(index) * 64)
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("BUILD_SHA", "a" * 40)
    monkeypatch.delenv("WORKER_ENABLED", raising=False)


@pytest.mark.parametrize("flag", [None, "0", "1"])
def test_status_reads_only_when_enabled(
    api_env: None, flag: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    if flag is not None:
        monkeypatch.setenv("WORKER_ENABLED", flag)
    config = Settings.load()
    commands: list[tuple[object, ...]] = []

    async def read(pipe: Pipeline) -> list[object]:
        commands.extend(args for args, _ in pipe.command_stack)
        return snapshot(FIELDS)

    with (
        patch.object(Pipeline, "execute", read),
        patch("src.adapters.cache.Redis.ping", AsyncMock(return_value=True)) as ping,
        patch("src.adapters.database.Database.compatible", return_value=True),
        TestClient(create_app(config)) as client,
    ):
        response = client.get(
            "/v1/internal/status", auth=("admin", config.status_admin.get_secret_value())
        )
    assert response.status_code == 200
    body = response.json()
    if flag == "1":
        assert commands == [("INFO", "server"), ("HGETALL", "tuvi:test:monitor:v1"), ("TIME",)]
        ping.assert_not_called()
        assert body["status"] == "healthy"
        assert body["services"]["worker"]["last_success_at"] == "2023-11-14T22:13:20.123456Z"
    else:
        assert not commands
        ping.assert_awaited_once()
        assert body["status"] == "degraded"
        assert body["services"]["worker"] == UNKNOWN


def test_invalid_flag_rejected(api_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WORKER_ENABLED", "true")
    with pytest.raises(ValueError):
        Settings.load()
