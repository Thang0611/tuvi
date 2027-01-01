"""FR-18. Which account a Google account signs in to. Only `sub` is kept, no address and no token."""

from alembic import op

revision = "0020_google"
down_revision = "0019_cards"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tuvi.google_identities (
            sub text PRIMARY KEY CHECK (sub ~ '^[!-~]{1,255}$'),
            account_id uuid NOT NULL UNIQUE REFERENCES tuvi.accounts(id) ON DELETE CASCADE,
            linked_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("GRANT SELECT, INSERT, DELETE ON tuvi.google_identities TO tuvi_api")
    op.execute("GRANT SELECT ON tuvi.google_identities TO tuvi_backup")


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.google_identities IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.google_identities) THEN
                RAISE EXCEPTION 'Refusing to drop the way some people sign in';
            END IF;
        END;
        $$
    """)
    op.execute("DROP TABLE tuvi.google_identities")
