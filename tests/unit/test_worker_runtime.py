"""S00.06 worker boundaries. All broker and store calls are isolated."""

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, call, patch
from uuid import UUID

import pytest
from celery import signals  # type: ignore[import-untyped]
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from apps.worker import celery_app, healthcheck, monitor
from apps.worker.runtime import Settings
from src.adapters.probe_store import ProbeStore

KIND = "worker.probe.v1"
PAYLOAD = json.loads(Path("contracts/events/worker-probe.v1.json").read_text())["examples"][0]


@pytest.fixture
def config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    (tmp_path / "redis").write_text(secrets.token_hex(32) + "\n")
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("BUILD_SHA", "a" * 40)
    monkeypatch.setenv("APP_ENV", "test")
    return Settings.load()


def test_import_is_inert(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-c", "from apps.worker import celery_app, monitor, healthcheck"],
        env={"SECRETS_DIR": str(tmp_path)},
        capture_output=True,
        timeout=5,
    )
    assert result.returncode == 0
    assert not result.stdout and not result.stderr


@pytest.mark.parametrize(
    "key,value",
    [
        ("APP_ENV", "staging"),
        ("BUILD_SHA", "bad"),
        ("REDIS_HOST", "bad/1"),
        ("CELERY_BROKER_URL", "memory://"),
        ("CELERY_RESULT_BACKEND", "rpc://"),
    ],
)
def test_reject_unsafe_config(
    config: Settings, monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        celery_app.create_app()


def test_worker_and_api_share_the_key_of_production(
    config: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    with Settings.load().store() as store:
        # The API looks for the signs of life of its own environment only.
        assert store.key == "tuvi:production:monitor:v1"


def test_secret_is_private(config: Settings, tmp_path: Path) -> None:
    secret = tmp_path / "redis"
    assert secret.read_text().strip() not in repr(config)
    secret.write_text("PRIVATE")
    with pytest.raises(ValueError) as error:
        Settings.load()
    assert "PRIVATE" not in str(error.value)


def test_worker_config(config: Settings) -> None:
    with celery_app.create_app() as app:
        conf = app.conf
        assert conf.worker_pool == "prefork" and conf.worker_concurrency == 2
        assert conf.task_default_queue == "tuvi.monitor"
        assert conf.accept_content == conf.result_accept_content == ["json"]
        assert conf.task_serializer == conf.event_serializer == conf.result_serializer == "json"
        assert not conf.worker_enable_remote_control and not conf.result_backend
        assert not conf.task_publish_retry and not conf.worker_redirect_stdouts
        assert 0 < conf.broker_connection_max_retries <= 10
        options = conf.broker_transport_options
        assert options["max_retries"] == 0
        assert 0 < options["socket_connect_timeout"] <= 2
        assert 0 < options["socket_timeout"] <= 2
        task = app.tasks[KIND]
        assert task.ignore_result and task.soft_time_limit == 5 and task.time_limit == 8
        assert task.max_retries == 0
        with app.connection_for_read() as connection:
            assert connection.virtual_host == "0" and connection.hostname == "redis"


def test_worker_start_prefork(config: Settings) -> None:
    with celery_app.create_app() as app, patch.object(app, "Worker") as factory:
        factory.return_value.exitcode = 1
        assert celery_app.worker_start(app) == 1
        factory.assert_called_once_with(
            quiet=True,
            pool_cls="prefork",
            concurrency=2,
            queues=["tuvi.monitor"],
            without_mingle=True,
            without_gossip=True,
            without_heartbeat=True,
        )
        factory.return_value.start.assert_called_once_with()


def test_parent_ready_recovers_and_shares_session_with_task(config: Settings) -> None:
    with (
        patch.object(ProbeStore, "heartbeat", side_effect=[RedisError("PRIVATE"), None]) as beat,
        patch.object(ProbeStore, "record", return_value="success") as record,
        celery_app.create_app() as app,
    ):
        consumer = Mock(app=app)
        beat.assert_not_called()
        signals.worker_ready.send(sender=consumer)
        session = beat.call_args.args[0]
        assert str(UUID(session)) == session
        assert beat.call_count == 1
        interval, tick = consumer.timer.call_repeatedly.call_args.args
        assert interval == 15
        tick()
        assert beat.call_args_list == [call(session), call(session)]
        with patch("os.getpid", return_value=os.getpid() + 1):
            tick()
            app.tasks[KIND].run(PAYLOAD)
        assert beat.call_count == 2
        record.assert_called_once_with(PAYLOAD, session)


def test_restart_gets_new_session(config: Settings) -> None:
    with patch.object(ProbeStore, "heartbeat") as beat:
        with celery_app.create_app() as first, celery_app.create_app() as second:
            for app in (first, second):
                signals.worker_ready.send(sender=Mock(app=app))
        assert beat.call_count == 2
        assert beat.call_args_list[0] != beat.call_args_list[1]


def test_task_outage_no_retry_or_leak(config: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    with (
        celery_app.create_app() as app,
        patch.object(ProbeStore, "record", side_effect=RedisError("PRIVATE")) as record,
    ):
        app.tasks[KIND].run({"extra": "PRIVATE"})
        assert record.call_count == 1
    out, err = capsys.readouterr()
    assert "PRIVATE" not in out + err
    assert json.loads(out)["event"] == "record_failed"


def test_monitor_claim_publish_recover() -> None:
    app, stop, store = Mock(), Mock(), Mock()
    timeline = Mock()
    timeline.attach_mock(store, "store")
    timeline.attach_mock(app, "app")
    stop.wait.side_effect = [False, False, False, True]
    store.claim.side_effect = [RedisError("PRIVATE"), None, PAYLOAD, PAYLOAD]
    app.send_task.side_effect = [OperationalError("PRIVATE"), None]
    monitor.run(app, store, stop)
    assert stop.wait.call_args_list == [call(1)] * 4
    assert store.claim.call_count == 4
    store.published.assert_called_once_with(PAYLOAD)
    assert [entry[0] for entry in timeline.mock_calls] == [
        "store.claim",
        "store.claim",
        "store.claim",
        "app.send_task",
        "store.claim",
        "app.send_task",
        "store.published",
    ]
    assert (
        app.send_task.call_args_list
        == [
            call(
                KIND,
                args=[PAYLOAD],
                queue="tuvi.monitor",
                expires=10,
                serializer="json",
                retry=False,
                ignore_result=True,
            )
        ]
        * 2
    )


@pytest.mark.parametrize("kind", ["worker", "monitor"])
def test_health_requires_fresh_observation(config: Settings, kind: str) -> None:
    with patch.object(ProbeStore, "recent", side_effect=[False, RedisError(), True]) as recent:
        assert healthcheck.main([kind]) == 1
        assert healthcheck.main([kind]) == 1
        assert healthcheck.main([kind]) == 0
        assert recent.call_args_list == [call(kind)] * 3


def test_invalid_health_args() -> None:
    assert healthcheck.main([]) == 2
    assert healthcheck.main(["api"]) == 2
    assert healthcheck.main(["worker", "monitor"]) == 2


@pytest.mark.parametrize("module", ["celery_app", "monitor", "healthcheck"])
def test_cli_config_failure_safe(module: str, tmp_path: Path) -> None:
    (tmp_path / "redis").write_text("PRIVATE")
    args = ["worker"] if module == "healthcheck" else []
    result = subprocess.run(
        [sys.executable, "-m", "apps.worker." + module, *args],
        env={"SECRETS_DIR": str(tmp_path), "APP_ENV": "test", "BUILD_SHA": "a" * 40},
        capture_output=True,
        timeout=5,
    )
    assert result.returncode == 1
    assert not result.stderr and b"PRIVATE" not in result.stdout
    for line in result.stdout.splitlines():
        assert set(json.loads(line)) <= {"timestamp", "service", "event", "build", "environment"}


def test_only_allowlisted_events_escape_cli() -> None:
    script = """
import logging, os, sys
from apps.worker.runtime import event, run_cli
def start():
    logging.getLogger("celery.worker").critical("PRIVATE")
    os.write(1, b"PRIVATE")
    os.write(2, b"PRIVATE")
    print("PRIVATE", flush=True)
    print("PRIVATE", file=sys.stderr, flush=True)
    event("worker", "ready")
    raise RuntimeError("PRIVATE")
raise SystemExit(run_cli("worker", start))
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=5)
    assert result.returncode == 1
    assert not result.stderr and b"PRIVATE" not in result.stdout
    assert [json.loads(line)["event"] for line in result.stdout.splitlines()] == ["ready", "failed"]


def test_publish_confirmation_outage_waits_for_next_claim() -> None:
    app, stop, store = Mock(), Mock(), Mock()
    store.claim.side_effect = [PAYLOAD, None]
    store.published.side_effect = RedisError("PRIVATE")
    stop.wait.side_effect = [False, True]
    monitor.run(app, store, stop)
    assert stop.wait.call_args_list == [call(1)] * 2
    assert app.send_task.call_count == 1
    store.published.assert_called_once_with(PAYLOAD)


def test_worker_real_entrypoint_preserves_failure(config: Settings) -> None:
    # Exercise the actual Celery entry, replacing only the service loop.
    script = """
from apps.worker.celery_app import create_app, worker_start, run_cli
with create_app() as app:
    app.Worker.start = lambda worker: setattr(worker, "exitcode", 1)
    raise SystemExit(run_cli("worker", lambda: worker_start(app)))
"""
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=5)
    assert result.returncode == 1
    assert not result.stderr
    assert json.loads(result.stdout)["event"] == "failed"


@pytest.mark.parametrize("name", ["BROKER_URL", "RESULT_BACKEND", "CONFIG_MODULE"])
def test_cli_overrides_rejected(config: Settings, name: str) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "apps.worker.celery_app"],
        env={**os.environ, name: "memory://"},
        capture_output=True,
        timeout=4,
    )
    assert result.returncode == 1 and not result.stderr
    assert json.loads(result.stdout)["event"] == "failed"


def test_shutdown_retires_own_session(config: Settings) -> None:
    with (
        patch.object(ProbeStore, "heartbeat") as beat,
        patch.object(ProbeStore, "retire") as retire,
        celery_app.create_app() as app,
    ):
        signals.worker_ready.send(sender=Mock(app=app))
        signals.worker_shutdown.send(sender=Mock(app=app))
        retire.assert_called_once_with(beat.call_args.args[0])
