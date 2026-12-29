"""Run the foundation migration with credentials scoped to Alembic."""

import os
import re
import subprocess
import sys
from pathlib import Path

from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]


def upgrade(secret: Path = Path("/run/secrets/migrator"), *, socket: str | None = None) -> None:
    raw = secret.read_bytes()
    if not re.fullmatch(rb"[0-9a-fA-F]{64}\n?", raw):
        raise ValueError("Invalid migrator secret")
    url = URL.create(
        "postgresql+psycopg",
        username="tuvi_migrator",
        password=raw.rstrip(b"\n").decode("ascii"),
        host="postgres" if socket is None else None,
        database="tuvi",
        query={"host": socket, "port": "5432"} if socket else {},
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env["MIGRATION_DATABASE_URL"] = url.render_as_string(hide_password=False)
    subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "db/alembic.ini", "upgrade", "head"],
        cwd=ROOT,
        env=env,
        check=True,
    )


if __name__ == "__main__":
    upgrade()
