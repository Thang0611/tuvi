"""S11 library: one pinned chart for each account, and links that show a cut-down copy for a while.

A label of a group is written by the customer and may name a relative, so it stays with the other
private data of the profile and is not a column here.
"""

from alembic import op

revision = "0017_library"
down_revision = "0016_report_rights"


def upgrade() -> None:
    op.execute("ALTER TABLE tuvi.profiles ADD COLUMN pinned_at timestamptz")
    # Two tabs that pin at the same time cannot leave two pins behind.
    op.execute("""
        CREATE UNIQUE INDEX profiles_one_pin ON tuvi.profiles(owner_id)
        WHERE pinned_at IS NOT NULL AND deleted_at IS NULL
    """)
    op.execute("GRANT UPDATE(pinned_at) ON tuvi.profiles TO tuvi_api")
    # encrypted_data is exactly what the owner saw before making the link, so a later change of the
    # profile shows nothing new. The token itself is not kept.
    op.execute("""
        CREATE TABLE tuvi.shares (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            profile_id uuid NOT NULL REFERENCES tuvi.profiles(id) ON DELETE CASCADE,
            token_hash bytea NOT NULL UNIQUE CHECK (length(token_hash) = 32),
            encrypted_data bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            expires_at timestamptz NOT NULL,
            CHECK (expires_at > created_at AND expires_at <= created_at + interval '31 days')
        )
    """)
    op.execute("CREATE INDEX ON tuvi.shares(owner_id, created_at DESC)")
    op.execute("CREATE INDEX ON tuvi.shares(profile_id)")
    op.execute("CREATE INDEX ON tuvi.shares(expires_at)")
    op.execute("GRANT SELECT, INSERT, DELETE ON tuvi.shares TO tuvi_api")
    op.execute("GRANT SELECT ON tuvi.shares TO tuvi_backup")


def downgrade() -> None:
    op.execute("DROP TABLE tuvi.shares")
    op.execute("DROP INDEX tuvi.profiles_one_pin")
    op.execute("ALTER TABLE tuvi.profiles DROP COLUMN pinned_at")
