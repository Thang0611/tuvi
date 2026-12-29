"""Online migrations run only under the dedicated owner."""

import os

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url

url = make_url(os.environ["MIGRATION_DATABASE_URL"])
if (url.drivername, url.database, url.username) != ("postgresql+psycopg", "tuvi", "tuvi_migrator"):
    raise RuntimeError("Invalid migration target")

engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
with engine.begin() as connection:
    target = connection.exec_driver_sql("SELECT current_database(), current_user").one()
    if target != ("tuvi", "tuvi_migrator"):
        raise RuntimeError("Unexpected migration session")
    # Serialize runners before Alembic checks for its version table.
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(74501, 1)")
    context.configure(connection=connection, version_table_schema="tuvi")
    context.run_migrations()
