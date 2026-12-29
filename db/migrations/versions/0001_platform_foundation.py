"""Grant access to the revision marker only. Bootstrap owns role lifecycle."""

from alembic import op

revision = "0001_platform_foundation"
down_revision = None


def upgrade() -> None:
    op.execute("GRANT USAGE ON SCHEMA tuvi TO tuvi_api, tuvi_worker, tuvi_backup")
    op.execute("GRANT SELECT ON tuvi.alembic_version TO tuvi_api, tuvi_worker, tuvi_backup")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON tuvi.alembic_version FROM tuvi_api, tuvi_worker, tuvi_backup")
    op.execute("REVOKE USAGE ON SCHEMA tuvi FROM tuvi_api, tuvi_worker, tuvi_backup")
