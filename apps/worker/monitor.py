"""The store grants one publish slot per 30 seconds or new session."""

import signal
from threading import Event
from types import FrameType

from celery import Celery  # type: ignore[import-untyped]
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from apps.worker.celery_app import QUEUE, create_app
from apps.worker.runtime import Settings, event, run_cli
from src.adapters.probe_store import ProbeStore
from src.application.probe import KIND, TTL


def run(app: Celery, store: ProbeStore, stop: Event) -> None:
    while True:
        try:
            payload = store.claim()
            if payload is not None:
                app.send_task(
                    KIND,
                    args=[payload],
                    queue=QUEUE,
                    expires=TTL,
                    serializer="json",
                    retry=False,
                    ignore_result=True,
                )
                store.published(payload)
                event("monitor", "published")
        except RedisError, OperationalError, OSError:
            event("monitor", "unavailable")
        if stop.wait(1):
            return


def main() -> int:
    stop = Event()

    def shutdown(signum: int, frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    settings = Settings.load()
    with create_app() as app, settings.store() as store:
        event("monitor", "started", settings)
        run(app, store, stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli("monitor", main))
