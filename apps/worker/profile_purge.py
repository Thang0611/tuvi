"""Consume the durable deletion queue with the worker's restricted database role."""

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
            r"[a-zA-Z0-9.-]+", self.host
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
                options="-c statement_timeout=1500",
            ) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT tuvi.purge_profile_batch()")
                    row = cursor.fetchone()
            if row and row[0]:
                event("worker", "profiles_purged", self.settings)
        except psycopg.Error, OSError:
            event("worker", "profile_purge_unavailable", self.settings)
