"""Consume the durable deletion queue, and end readings nobody will write, in the worker's role."""

import os
import re
from pathlib import Path

import psycopg

from apps.worker.runtime import Settings, event


class ProfilePurge:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.host = os.getenv("DB_HOST", "postgres")
        secret = Path(os.getenv("SECRETS_DIR", "/run/secrets")) / "worker"
        raw = secret.read_bytes()
        if not re.fullmatch(rb"[a-f0-9]{64}\n?", raw) or not re.fullmatch(
            r"[a-zA-Z0-9./_-]+", self.host
        ):
            raise ValueError("Invalid profile worker connection settings")
        self._password = raw.decode("ascii").strip()

    def run(self) -> None:
        try:
            with psycopg.connect(
                host=self.host,
                dbname="tuvi",
                user="tuvi_worker",
                password=self._password,
                connect_timeout=2,
                # What was purged stays purged when the second statement fails.
                autocommit=True,
                options="-c statement_timeout=1500",
            ) as connection:
                for done, statement in (
                    ("profiles_purged", "SELECT tuvi.purge_profile_batch()"),
                    ("readings_ended", "SELECT tuvi.end_waiting_readings()"),
                ):
                    row = connection.execute(statement).fetchone()
                    if row and row[0]:
                        event("worker", done, self.settings)
        except psycopg.Error, OSError:
            event("worker", "profile_purge_unavailable", self.settings)
