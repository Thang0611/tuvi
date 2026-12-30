"""Celery consumer for the internal S00 probe queue."""

import os
from typing import Any
from uuid import uuid4

from celery import Celery, signals  # type: ignore[import-untyped]
from redis.exceptions import RedisError

from apps.worker.profile_purge import ProfilePurge
from apps.worker.rule_check import RuleCheck
from apps.worker.runtime import Settings, event, run_cli
from src.application.probe import KIND, TTL

QUEUE = "tuvi.monitor"


class WorkerProbe:
    def __init__(self, app: Celery, settings: Settings):
        self.app = app
        self.settings = settings
        self.session = str(uuid4())
        self.parent = os.getpid()
        purge_flag = os.getenv("PROFILE_PURGE_ENABLED", "0")
        if purge_flag not in {"0", "1"}:
            raise ValueError("Invalid PROFILE_PURGE_ENABLED")
        self.purge = ProfilePurge(settings) if purge_flag == "1" else None
        checks_flag = os.getenv("RULE_CHECKS_ENABLED", "0")
        if checks_flag not in {"0", "1"}:
            raise ValueError("Invalid RULE_CHECKS_ENABLED")
        self.checks = RuleCheck(settings) if checks_flag == "1" else None

    def ready(self, sender: Any, **kwargs: object) -> None:
        if sender.app is not self.app or os.getpid() != self.parent:
            return
        event("worker", "ready", self.settings)
        self.heartbeat()
        sender.timer.call_repeatedly(15, self.heartbeat)
        if self.purge:
            sender.timer.call_repeatedly(3, self.purge.run)
        if self.checks:
            sender.timer.call_repeatedly(2, self.checks.run)

    def heartbeat(self) -> None:
        if os.getpid() != self.parent:
            return
        try:
            with self.settings.store() as store:
                store.heartbeat(self.session)
        except RedisError:
            event("worker", "heartbeat_failed", self.settings)

    def shutdown(self, sender: Any, **kwargs: object) -> None:
        if sender.app is not self.app or os.getpid() != self.parent:
            return
        try:
            with self.settings.store() as store:
                store.retire(self.session)
        except RedisError:
            event("worker", "retire_failed", self.settings)

    def record(self, payload: object) -> None:
        try:
            with self.settings.store() as store:
                result = store.record(payload, self.session)
        except RedisError:
            event("worker", "record_failed", self.settings)
            return
        if result in {"success", "invalid", "expired", "duplicate", "stale"}:
            event("worker", result, self.settings)


def create_app() -> Celery:
    settings = Settings.load()
    app = Celery(
        "tuvi",
        broker=f"redis://:{settings.password}@{settings.host}:{settings.port}/0",
        set_as_current=False,
    )
    app.conf.update(
        broker_connection_retry=True,
        broker_connection_retry_on_startup=True,
        broker_connection_max_retries=5,
        broker_connection_timeout=2,
        broker_pool_limit=1,
        broker_transport_options={
            "socket_connect_timeout": 1,
            "socket_timeout": 2,
            "retry_on_timeout": False,
            "max_retries": 0,
            "health_check_interval": 5,
        },
        task_default_queue=QUEUE,
        task_create_missing_queues=False,
        task_serializer="json",
        event_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        result_accept_content=["json"],
        task_ignore_result=True,
        task_publish_retry=False,
        task_soft_time_limit=5,
        task_time_limit=8,
        worker_pool="prefork",
        worker_pool_start_method="fork",
        worker_concurrency=2,
        worker_prefetch_multiplier=1,
        worker_enable_remote_control=False,
        worker_hijack_root_logger=False,
        worker_redirect_stdouts=False,
    )
    probe = WorkerProbe(app, settings)
    signals.worker_ready.connect(probe.ready)
    signals.worker_shutdown.connect(probe.shutdown)

    def record(payload: object) -> None:
        probe.record(payload)

    app.task(name=KIND, shared=False, lazy=False, max_retries=0, expires=TTL)(record)
    return app


def worker_start(app: Celery) -> int:
    # Celery.start discards the return value of Click in non-standalone mode.
    # Read the controller exit code directly for Docker's on-failure policy.
    worker = app.Worker(
        quiet=True,
        pool_cls="prefork",
        concurrency=2,
        queues=[QUEUE],
        without_mingle=True,
        without_gossip=True,
        without_heartbeat=True,
    )
    worker.start()
    return int(worker.exitcode) if worker.exitcode is not None else 1


def main() -> int:
    with create_app() as app:
        return worker_start(app)


if __name__ == "__main__":
    raise SystemExit(run_cli("worker", main))
