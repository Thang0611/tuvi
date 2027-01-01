"""FR-18. Codes to verify an address and to set a new password go out by mail, in the queue that
tells of reports. What a letter carries, address and code, is encrypted with the key of the worker
of mail, and goes as soon as the letter is dealt with."""

from alembic import op

revision = "0022_code_letters"
down_revision = "0021_real_addresses"

PURGE = """
    CREATE OR REPLACE FUNCTION tuvi.purge_account_state() RETURNS void
    LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        {letters}
        DELETE FROM tuvi.accounts
        WHERE verified_at IS NULL AND created_at < clock_timestamp()-interval '24 hours';
        DELETE FROM tuvi.account_sessions WHERE expires_at <= clock_timestamp();
        DELETE FROM tuvi.account_challenges WHERE expires_at <= clock_timestamp();
        DELETE FROM tuvi.account_attempts WHERE expires_at <= clock_timestamp();
    $$
"""
# An account that nobody verified cannot go while a letter to it is still there.
LETTERS = """
        DELETE FROM tuvi.mails WHERE report_id IS NULL
            AND (created_at < clock_timestamp()-interval '1 hour' OR owner_id IN (
                SELECT id FROM tuvi.accounts WHERE verified_at IS NULL
                    AND created_at < clock_timestamp()-interval '24 hours'));
"""


def upgrade() -> None:
    op.execute("""
        ALTER TABLE tuvi.mails ALTER report_id DROP NOT NULL,
            DROP CONSTRAINT mails_kind_check,
            ADD CONSTRAINT mails_kind_check CHECK (kind IN ('report_ready','verify','reset')),
            ADD CONSTRAINT mails_report_check
                CHECK ((report_id IS NULL) = (kind <> 'report_ready'))
    """)
    op.execute("CREATE INDEX mails_codes ON tuvi.mails(owner_id, kind) WHERE report_id IS NULL")
    op.execute(PURGE.format(letters=LETTERS))


def downgrade() -> None:
    op.execute(PURGE.format(letters=""))
    op.execute("DELETE FROM tuvi.mails WHERE report_id IS NULL")
    op.execute("DROP INDEX tuvi.mails_codes")
    op.execute("""
        ALTER TABLE tuvi.mails DROP CONSTRAINT mails_report_check,
            DROP CONSTRAINT mails_kind_check,
            ADD CONSTRAINT mails_kind_check CHECK (kind IN ('report_ready')),
            ALTER report_id SET NOT NULL
    """)
