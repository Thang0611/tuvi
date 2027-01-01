"""FR-18. An account may have a real address. Who may have one is up to ACCOUNT_EMAILS."""

from alembic import op

revision = "0021_real_addresses"
down_revision = "0020_google"


def upgrade() -> None:
    op.execute("ALTER TABLE tuvi.accounts DROP CONSTRAINT accounts_email_check")
    op.execute("""
        ALTER TABLE tuvi.accounts ADD CONSTRAINT accounts_email_check CHECK (
            email ~ ('^[a-z0-9][a-z0-9._+-]{0,63}'
                '@([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?[.])+[a-z]{2,63}$')
            AND email NOT LIKE '%..%'
            AND length(email) <= 254
        )
    """)


def downgrade() -> None:
    # Fails where somebody has a real address, and nothing is changed then.
    op.execute("ALTER TABLE tuvi.accounts DROP CONSTRAINT accounts_email_check")
    op.execute("""
        ALTER TABLE tuvi.accounts ADD CONSTRAINT accounts_email_check CHECK (
            email ~ '^[a-z0-9][a-z0-9._+-]{0,63}@example[.]test$'
            AND email NOT LIKE '%..%'
        )
    """)
