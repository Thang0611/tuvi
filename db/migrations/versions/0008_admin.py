"""S06 staff roles, rule releases, usage counters, backup records and the audit trail."""

from alembic import op

revision = "0008_admin"
down_revision = "0007_real_charts"

TABLES = (
    "staff_roles",
    "staff_totp",
    "staff_mfa",
    "audit_log",
    "rule_releases",
    "rule_checks",
    "rule_approvals",
    "rule_channel",
    "usage_counters",
    "backup_runs",
)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tuvi.staff_roles (
            account_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE CASCADE,
            role text NOT NULL
                CHECK (role IN ('editor','reviewer','support','finance','admin')),
            granted_by uuid REFERENCES tuvi.accounts(id) ON DELETE SET NULL,
            granted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (account_id, role)
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.staff_totp (
            account_id uuid PRIMARY KEY REFERENCES tuvi.accounts(id) ON DELETE CASCADE,
            encrypted_secret bytea NOT NULL,
            confirmed_at timestamptz,
            last_step bigint NOT NULL DEFAULT 0
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.staff_mfa (
            token_hash bytea PRIMARY KEY
                REFERENCES tuvi.account_sessions(token_hash) ON DELETE CASCADE,
            expires_at timestamptz NOT NULL
        )
    """)
    # No foreign key to accounts: a record must outlive the account it describes.
    op.execute("""
        CREATE TABLE tuvi.audit_log (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            at timestamptz NOT NULL DEFAULT clock_timestamp(),
            actor uuid,
            action text NOT NULL CHECK (action ~ '^[a-z_.]{3,60}$'),
            object text NOT NULL CHECK (length(object) BETWEEN 1 AND 200),
            reason text NOT NULL DEFAULT '' CHECK (length(reason) <= 500),
            request_id text NOT NULL DEFAULT '' CHECK (length(request_id) <= 64)
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.rule_releases (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            version text NOT NULL UNIQUE
                CHECK (version ~ '^[A-Za-z0-9][A-Za-z0-9._-]{2,59}$'),
            document jsonb NOT NULL,
            digest text NOT NULL CHECK (digest ~ '^[a-f0-9]{64}$'),
            source text NOT NULL CHECK (length(source) BETWEEN 1 AND 500),
            build text NOT NULL CHECK (build ~ '^[a-f0-9]{40}$'),
            author uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            published_at timestamptz,
            stable_at timestamptz
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.rule_checks (
            release_id uuid PRIMARY KEY REFERENCES tuvi.rule_releases(id) ON DELETE CASCADE,
            digest text NOT NULL,
            state text NOT NULL DEFAULT 'queued'
                CHECK (state IN ('queued','running','passed','failed')),
            build text,
            baseline text,
            total integer NOT NULL DEFAULT 0 CHECK (total >= 0),
            done integer NOT NULL DEFAULT 0 CHECK (done >= 0 AND done <= total),
            report jsonb NOT NULL DEFAULT '{"failures": [], "changed": 0, "impact": {}, "approved": 0}',
            queued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            finished_at timestamptz
        )
    """)
    op.execute("""
        CREATE INDEX ON tuvi.rule_checks(queued_at) WHERE state IN ('queued','running')
    """)
    op.execute("""
        CREATE TABLE tuvi.rule_approvals (
            release_id uuid PRIMARY KEY REFERENCES tuvi.rule_releases(id) ON DELETE CASCADE,
            digest text NOT NULL,
            baseline text NOT NULL,
            approver uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 500),
            approved_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    # The author check also lives in the database, so no code path can skip it.
    op.execute("""
        CREATE FUNCTION tuvi.check_rule_approval() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT FROM tuvi.rule_releases r
                WHERE r.id = NEW.release_id AND r.digest = NEW.digest
                    AND r.author <> NEW.approver
            ) THEN RAISE EXCEPTION 'Approval needs another person and the same document'
                USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER rule_approvals_guard BEFORE INSERT OR UPDATE ON tuvi.rule_approvals
        FOR EACH ROW EXECUTE FUNCTION tuvi.check_rule_approval()
    """)
    # One row. NULL means the rule set built into the running code.
    op.execute("""
        CREATE TABLE tuvi.rule_channel (
            id boolean PRIMARY KEY DEFAULT true CHECK (id),
            stable uuid REFERENCES tuvi.rule_releases(id) ON DELETE RESTRICT,
            candidate uuid REFERENCES tuvi.rule_releases(id) ON DELETE RESTRICT,
            percent integer NOT NULL DEFAULT 0 CHECK (percent BETWEEN 0 AND 99),
            revision integer NOT NULL DEFAULT 1,
            changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK ((candidate IS NULL) = (percent = 0)),
            CHECK (candidate IS DISTINCT FROM stable OR candidate IS NULL)
        )
    """)
    op.execute("INSERT INTO tuvi.rule_channel DEFAULT VALUES")
    op.execute("""
        CREATE TABLE tuvi.usage_counters (
            hour timestamptz NOT NULL,
            kind text NOT NULL CHECK (kind IN ('request','event')),
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
            version text NOT NULL CHECK (length(version) BETWEEN 1 AND 100),
            outcome text NOT NULL CHECK (length(outcome) BETWEEN 1 AND 20),
            bucket integer NOT NULL,
            n bigint NOT NULL CHECK (n > 0),
            PRIMARY KEY (hour, kind, name, version, outcome, bucket)
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.backup_runs (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            kind text NOT NULL CHECK (kind IN ('backup','drill','restore')),
            started_at timestamptz NOT NULL,
            finished_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            ok boolean NOT NULL,
            bytes bigint NOT NULL DEFAULT 0 CHECK (bytes >= 0),
            detail text NOT NULL DEFAULT '' CHECK (detail ~ '^[A-Za-z0-9 _.:=,-]{0,200}$')
        )
    """)
    op.execute("CREATE INDEX ON tuvi.backup_runs(kind, finished_at DESC)")

    # The API reads the trail and appends to it. Nobody but the owner role can rewrite it.
    op.execute("GRANT SELECT, INSERT ON tuvi.audit_log TO tuvi_api")
    op.execute("GRANT SELECT, INSERT, DELETE ON tuvi.staff_roles TO tuvi_api")
    # Row locks need one updatable column. The role and its holder stay immutable.
    op.execute("GRANT UPDATE(granted_at) ON tuvi.staff_roles TO tuvi_api")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON tuvi.staff_totp, tuvi.staff_mfa TO tuvi_api"
    )
    op.execute("GRANT SELECT, INSERT ON tuvi.rule_releases, tuvi.rule_approvals TO tuvi_api")
    op.execute("GRANT UPDATE(published_at,stable_at) ON tuvi.rule_releases TO tuvi_api")
    op.execute("GRANT UPDATE ON tuvi.rule_approvals TO tuvi_api")
    op.execute("GRANT SELECT, INSERT, UPDATE ON tuvi.rule_checks, tuvi.usage_counters TO tuvi_api")
    op.execute("GRANT SELECT, UPDATE ON tuvi.rule_channel TO tuvi_api")
    op.execute("GRANT SELECT ON tuvi.backup_runs TO tuvi_api")
    op.execute("GRANT SELECT ON tuvi.rule_releases, tuvi.rule_channel TO tuvi_worker")
    op.execute("GRANT SELECT, UPDATE ON tuvi.rule_checks TO tuvi_worker")
    for table in TABLES:
        op.execute(f"GRANT SELECT ON tuvi.{table} TO tuvi_backup")
    for sequence in ("audit_log_id_seq", "backup_runs_id_seq"):
        op.execute(f"GRANT SELECT ON SEQUENCE tuvi.{sequence} TO tuvi_backup")

    op.execute("""
        CREATE FUNCTION tuvi.record_backup_run(
            run_kind text, started timestamptz, succeeded boolean, size bigint, note text
        ) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            INSERT INTO tuvi.backup_runs(kind,started_at,ok,bytes,detail)
            VALUES (run_kind,started,succeeded,size,note)
        $$
    """)
    # Run on a restored copy, with a table deletion_journal(id,owner_id,requested_at) loaded
    # from the list kept outside the database, before anyone may connect.
    op.execute("""
        CREATE FUNCTION tuvi.close_restore() RETURNS TABLE (reapplied bigint, staff_revoked bigint)
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            INSERT INTO tuvi.profile_deletions(id,owner_id,requested_at,completed_at)
            SELECT j.id, j.owner_id, j.requested_at, clock_timestamp()
            FROM pg_temp.deletion_journal j JOIN tuvi.accounts a ON a.id = j.owner_id
            ON CONFLICT (id) DO NOTHING;
            WITH gone AS (
                DELETE FROM tuvi.profiles p
                WHERE p.deleted_at IS NOT NULL
                    OR EXISTS (SELECT FROM tuvi.profile_deletions d WHERE d.id = p.id)
                    OR EXISTS (SELECT FROM pg_temp.deletion_journal j WHERE j.id = p.id)
                RETURNING p.id
            ) SELECT count(*) INTO reapplied FROM gone;
            UPDATE tuvi.profile_deletions SET completed_at = clock_timestamp()
            WHERE completed_at IS NULL;
            -- Sessions, codes and staff rights revoked after the backup must not come back.
            DELETE FROM tuvi.account_sessions;
            DELETE FROM tuvi.account_challenges;
            DELETE FROM tuvi.staff_totp;
            -- A consent withdrawn after the backup would be back. Ask again instead. Storage stays:
            -- the profile itself is what the customer asked to keep.
            INSERT INTO tuvi.profile_consents(owner_id,purpose,notice_version,granted)
            SELECT c.owner_id, c.purpose, c.notice_version, false FROM (
                SELECT DISTINCT ON (owner_id,notice_version,purpose) *
                FROM tuvi.profile_consents ORDER BY owner_id, notice_version, purpose, id DESC
            ) c WHERE c.granted AND c.purpose <> 'profile_storage';
            -- Backups leave this table out because it holds plaintext codes. Put it back empty.
            CREATE TABLE IF NOT EXISTS tuvi.account_test_mail (
                account_id uuid NOT NULL,
                purpose text NOT NULL,
                code text NOT NULL CHECK (code ~ '^[a-f0-9]{32}$'),
                expires_at timestamptz NOT NULL,
                PRIMARY KEY (account_id,purpose),
                FOREIGN KEY (account_id,purpose)
                    REFERENCES tuvi.account_challenges(account_id,purpose) ON DELETE CASCADE
            );
            ALTER TABLE tuvi.account_test_mail OWNER TO tuvi_migrator;
            GRANT INSERT ON tuvi.account_test_mail TO tuvi_api;
            WITH gone AS (DELETE FROM tuvi.staff_roles RETURNING account_id)
            SELECT count(*) INTO staff_revoked FROM gone;
            RETURN NEXT;
        END;
        $$
    """)
    signature = "record_backup_run(text,timestamptz,boolean,bigint,text)"
    op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_backup")
    op.execute("REVOKE ALL ON FUNCTION tuvi.close_restore() FROM PUBLIC")
    op.execute("REVOKE ALL ON FUNCTION tuvi.check_rule_approval() FROM PUBLIC")


def downgrade() -> None:
    op.execute("""
        LOCK TABLE tuvi.staff_roles, tuvi.rule_releases, tuvi.audit_log IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.staff_roles) OR EXISTS (SELECT FROM tuvi.rule_releases)
                OR EXISTS (SELECT FROM tuvi.audit_log)
            THEN RAISE EXCEPTION 'Refusing to drop staff, rule releases or the audit trail';
            END IF;
        END;
        $$
    """)
    op.execute("DROP FUNCTION tuvi.close_restore()")
    op.execute("DROP FUNCTION tuvi.record_backup_run(text,timestamptz,boolean,bigint,text)")
    op.execute("DROP TABLE " + ", ".join(f"tuvi.{table}" for table in TABLES))
    op.execute("DROP FUNCTION tuvi.check_rule_approval()")
