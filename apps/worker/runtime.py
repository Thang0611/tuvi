"""Configuration shared by the worker, monitor and healthcheck."""

import json
import os
import re
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Self, TextIO

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from src.adapters.probe_store import ProbeStore

_events: ContextVar[TextIO | None] = ContextVar("worker_events", default=None)


@dataclass(frozen=True)
class Settings:
    environment: str
    build: str
    host: str
    port: int
    password: str = field(repr=False)

    @classmethod
    def load(cls) -> Self:
        environment = os.getenv("APP_ENV", "local")
        build = os.getenv("BUILD_SHA", "")
        host = os.getenv("REDIS_HOST", "redis")
        port = int(os.getenv("REDIS_PORT", "6379"))
        # Celery gives these variables priority over the factory's configuration.
        overrides = (
            "BROKER_URL",
            "BROKER_READ_URL",
            "BROKER_WRITE_URL",
            "RESULT_BACKEND",
            "CONFIG_MODULE",
        )
        if (
            environment not in {"local", "test", "production"}
            or not re.fullmatch("[a-f0-9]{40}", build)
            or not re.fullmatch("[a-zA-Z0-9.-]+", host)
            or not 1 <= port <= 65535
            or any(os.getenv(key) or os.getenv("CELERY_" + key) for key in overrides)
        ):
            raise ValueError("Invalid worker configuration")
        secret = (Path(os.getenv("SECRETS_DIR", "/run/secrets")) / "redis").read_bytes()
        if not re.fullmatch(rb"[a-f0-9]{64}\n?", secret):
            raise ValueError("Invalid Redis secret")
        return cls(environment, build, host, port, secret.decode("ascii").strip())

    @contextmanager
    def store(self) -> Iterator[ProbeStore]:
        # Open sockets only in the process that uses them, never before fork.
        with Redis(
            host=self.host,
            port=self.port,
            password=self.password,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
            retry=Retry(NoBackoff(), 0),
        ) as client:
            yield ProbeStore(client, self.environment)


def event(service: str, name: str, settings: Settings | None = None) -> None:
    row = {"timestamp": datetime.now(UTC).isoformat(), "service": service, "event": name}
    if settings:
        row.update(environment=settings.environment, build=settings.build)
    print(json.dumps(row), file=_events.get(), flush=True)


def run_cli(service: str, start: Callable[[], int]) -> int:
    # Celery can write broker URLs, arguments and tracebacks even outside
    # logging. Give only event() the original output, inherited by prefork.
    with (
        os.fdopen(os.dup(1), "w") as out,
        os.fdopen(os.dup(2), "w") as err,
        open(os.devnull, "w") as sink,
        _events.set(out),
    ):
        try:
            os.dup2(sink.fileno(), 1)
            os.dup2(sink.fileno(), 2)
            code = start()
        except Exception:
            code = 1
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            os.dup2(out.fileno(), 1)
            os.dup2(err.fileno(), 2)
    event(service, "failed" if code else "stopped")
    return code
