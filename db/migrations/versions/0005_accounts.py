"""S05 local/test account identities, sessions and private synthetic mail."""

from alembic import op

revision = "0005_accounts"
down_revision = "0004_charts"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tuvi.accounts (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            email text NOT NULL UNIQUE CHECK (
                email ~ '^[a-z0-9][a-z0-9._+-]{0,63}@example[.]test$'
                AND email NOT LIKE '%..%'
            ),
            password_salt bytea NOT NULL CHECK (octet_length(password_salt)=16),
            password_digest bytea NOT NULL CHECK (octet_length(password_digest)=32),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            verified_at timestamptz
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.account_sessions (
            token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash)=32),
            account_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE CASCADE,
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX ON tuvi.account_sessions(account_id)")
    op.execute("CREATE INDEX ON tuvi.account_sessions(expires_at)")
    op.execute("""
        CREATE TABLE tuvi.account_challenges (
            account_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE CASCADE,
            purpose text NOT NULL CHECK (purpose IN ('verify','reset')),
            code_hash bytea NOT NULL CHECK (octet_length(code_hash)=32),
            expires_at timestamptz NOT NULL,
            PRIMARY KEY (account_id,purpose)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.account_challenges(expires_at)")
    op.execute("""
        CREATE TABLE tuvi.account_test_mail (
            account_id uuid NOT NULL,
            purpose text NOT NULL,
            code text NOT NULL CHECK (code ~ '^[a-f0-9]{32}$'),
            expires_at timestamptz NOT NULL,
            PRIMARY KEY (account_id,purpose),
            FOREIGN KEY (account_id,purpose)
                REFERENCES tuvi.account_challenges(account_id,purpose) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.account_attempts (
            scope text NOT NULL,
            subject bytea NOT NULL CHECK (octet_length(subject)=32),
            tries integer NOT NULL CHECK (tries>0),
            expires_at timestamptz NOT NULL,
            PRIMARY KEY (scope,subject)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.account_attempts(expires_at)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON tuvi.accounts TO tuvi_api")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON tuvi.account_sessions TO tuvi_api")
    op.execute("GRANT SELECT, INSERT, DELETE ON tuvi.account_challenges TO tuvi_api")
    op.execute("GRANT INSERT ON tuvi.account_test_mail TO tuvi_api")
    op.execute("GRANT SELECT, INSERT, UPDATE ON tuvi.account_attempts TO tuvi_api")
    # pg_dump locks every table it dumps, so one unreadable table fails the whole backup.
    # account_test_mail holds plaintext codes: no grant, and backups exclude it by name.
    op.execute("""
        GRANT SELECT ON tuvi.accounts, tuvi.account_sessions, tuvi.account_challenges,
            tuvi.account_attempts TO tuvi_backup
    """)
    op.execute("""
        CREATE FUNCTION tuvi.purge_account_state() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            DELETE FROM tuvi.accounts
            WHERE verified_at IS NULL AND created_at < clock_timestamp()-interval '24 hours';
            DELETE FROM tuvi.account_sessions WHERE expires_at <= clock_timestamp();
            DELETE FROM tuvi.account_challenges WHERE expires_at <= clock_timestamp();
            DELETE FROM tuvi.account_attempts WHERE expires_at <= clock_timestamp();
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.purge_account_state() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.purge_account_state() TO tuvi_api")


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.accounts IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.accounts) THEN
                RAISE EXCEPTION 'Refusing to drop nonempty accounts';
            END IF;
        END;
        $$
    """)
    op.execute("DROP FUNCTION tuvi.purge_account_state()")
    op.execute("""
        DROP TABLE tuvi.account_test_mail, tuvi.account_challenges, tuvi.account_sessions,
                   tuvi.account_attempts, tuvi.accounts
    """)
