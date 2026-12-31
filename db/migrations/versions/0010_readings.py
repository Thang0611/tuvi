"""S07 AI readings: settings, jobs with their encrypted contents and the cost ledger."""

from alembic import op

revision = "0010_readings"
down_revision = "0009_knowledge"

ACTIVE = "('queued','running','validating','retry_wait')"
CRYPTO = ("profile_encrypt(text,text)", "profile_decrypt(bytea,text)")


def upgrade() -> None:
    # Off and without a budget until the owner says otherwise.
    op.execute("""
        CREATE TABLE tuvi.ai_settings (
            id boolean PRIMARY KEY DEFAULT true CHECK (id),
            reading_enabled boolean NOT NULL DEFAULT false,
            model text NOT NULL DEFAULT 'gia-lap' CHECK (model ~ '^[a-z0-9.-]{2,60}$'),
            prompt text NOT NULL DEFAULT 'cung-1' CHECK (prompt ~ '^[a-z0-9.-]{2,60}$'),
            max_tokens integer NOT NULL DEFAULT 3000 CHECK (max_tokens BETWEEN 500 AND 16000),
            timeout_seconds integer NOT NULL DEFAULT 60 CHECK (timeout_seconds BETWEEN 10 AND 180),
            monthly_budget_cents integer NOT NULL DEFAULT 0
                CHECK (monthly_budget_cents BETWEEN 0 AND 1000000),
            daily_turns integer NOT NULL DEFAULT 3 CHECK (daily_turns BETWEEN 0 AND 100),
            revision integer NOT NULL DEFAULT 1,
            changed_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("INSERT INTO tuvi.ai_settings DEFAULT VALUES")
    # The table is the queue as well. What was sent and written is encrypted with the reading key.
    # Money is counted in millionths of a US dollar. reserved is what the job may still spend.
    op.execute(f"""
        CREATE TABLE tuvi.readings (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            -- NULL is a trial by a member of staff on a made-up chart, never on a customer's.
            profile_id uuid REFERENCES tuvi.profiles(id) ON DELETE CASCADE,
            request_key uuid NOT NULL,
            palace text NOT NULL CHECK (palace ~ '^[a-z_]{{3,20}}$'),
            fingerprint text NOT NULL CHECK (fingerprint ~ '^[a-f0-9]{{64}}$'),
            knowledge_version text NOT NULL,
            model text NOT NULL,
            -- Kept here because the list of models changes and the label may not.
            simulated boolean NOT NULL,
            prompt text NOT NULL,
            max_tokens integer NOT NULL CHECK (max_tokens > 0),
            timeout_seconds integer NOT NULL CHECK (timeout_seconds > 0),
            encrypted_pack bytea NOT NULL,
            state text NOT NULL DEFAULT 'queued' CHECK (state IN
                ('queued','running','validating','retry_wait','ready','needs_review','canceled')),
            reason text CHECK (reason IN ('failed_check','refused','cut','unavailable','budget',
                'off','consent','source_revoked','overdue')),
            reserved bigint NOT NULL CHECK (reserved >= 0),
            attempt smallint NOT NULL DEFAULT 0,
            answers smallint NOT NULL DEFAULT 0 CHECK (answers BETWEEN 0 AND 2),
            lease_token uuid,
            lease_until timestamptz,
            retry_at timestamptz,
            encrypted_draft bytea,
            encrypted_article bytea,
            problems text[] NOT NULL DEFAULT '{{}}',
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            finished_at timestamptz,
            UNIQUE (owner_id, request_key),
            CHECK ((finished_at IS NULL) = (state IN {ACTIVE})),
            CHECK (finished_at IS NULL OR reserved = 0),
            CHECK ((state = 'ready') = (encrypted_article IS NOT NULL)),
            CHECK ((state IN ('needs_review','canceled')) = (reason IS NOT NULL)),
            CHECK ((state = 'retry_wait') = (retry_at IS NOT NULL))
        )
    """)
    op.execute("CREATE INDEX ON tuvi.readings(owner_id, created_at DESC)")
    op.execute("CREATE INDEX ON tuvi.readings(profile_id, created_at DESC)")
    op.execute("CREATE INDEX ON tuvi.readings(finished_at)")
    op.execute(f"CREATE INDEX ON tuvi.readings(created_at) WHERE state IN {ACTIVE}")
    # A second click or a second browser cannot queue the same palace twice.
    op.execute(f"""
        CREATE UNIQUE INDEX readings_one_active ON tuvi.readings(profile_id, palace)
        WHERE state IN {ACTIVE}
    """)
    op.execute(f"""
        CREATE UNIQUE INDEX readings_one_trial ON tuvi.readings(owner_id)
        WHERE state IN {ACTIVE} AND profile_id IS NULL
    """)
    # One row per call to a model, written before the call at the highest price it can reach and
    # corrected afterwards. It holds no text and outlives the reading.
    op.execute("""
        CREATE TABLE tuvi.llm_calls (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            reading_id uuid REFERENCES tuvi.readings(id) ON DELETE SET NULL,
            model text NOT NULL,
            prompt text NOT NULL,
            phase text NOT NULL CHECK (phase IN ('write','repair')),
            outcome text NOT NULL DEFAULT 'sent'
                CHECK (outcome IN ('sent','done','refusal','cut','schema','error')),
            input_tokens integer CHECK (input_tokens >= 0),
            output_tokens integer CHECK (output_tokens >= 0),
            cost bigint NOT NULL CHECK (cost >= 0),
            ms integer CHECK (ms >= 0),
            at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("CREATE INDEX ON tuvi.llm_calls(at)")
    op.execute("CREATE INDEX ON tuvi.llm_calls(reading_id)")
    op.execute("""
        CREATE FUNCTION tuvi.reading_frozen() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            RAISE EXCEPTION 'A finished reading never changes';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER frozen BEFORE UPDATE ON tuvi.readings
        FOR EACH ROW WHEN (OLD.finished_at IS NOT NULL) EXECUTE FUNCTION tuvi.reading_frozen()
    """)
    # Spent this month in Vietnam plus what unfinished jobs may still spend.
    op.execute(f"""
        CREATE FUNCTION tuvi.ai_committed() RETURNS bigint
        LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
            SELECT (coalesce((SELECT sum(cost) FROM tuvi.llm_calls WHERE at >=
                    date_trunc('month', now() AT TIME ZONE 'Asia/Ho_Chi_Minh')
                        AT TIME ZONE 'Asia/Ho_Chi_Minh'), 0)
                + coalesce((SELECT sum(reserved) FROM tuvi.readings WHERE state IN {ACTIVE}), 0)
            )::bigint
        $$
    """)
    # The worker sees neither profiles nor consents. It may only ask whether to go on.
    op.execute("""
        CREATE FUNCTION tuvi.reading_allowed(target uuid, notice text) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT r.profile_id IS NULL OR (
                EXISTS (SELECT FROM tuvi.profiles p
                    WHERE p.id = r.profile_id AND p.deleted_at IS NULL)
                AND coalesce((SELECT c.granted FROM tuvi.profile_consents c
                    WHERE c.owner_id = r.owner_id AND c.purpose = 'ai_processing'
                        AND c.notice_version = notice
                    ORDER BY c.id DESC LIMIT 1), false)
            ) FROM tuvi.readings r WHERE r.id = target
        $$
    """)
    # Gives back turns and money without a worker of readings: at once when the switch goes off,
    # and after half an hour for a job nobody holds. A row somebody is writing to waits for the
    # next run, so this never blocks and never meets a deadlock.
    op.execute(f"""
        CREATE FUNCTION tuvi.end_waiting_readings() RETURNS integer
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            WITH due AS (
                SELECT r.id, r.profile_id IS NOT NULL AND NOT s.reading_enabled AS off
                FROM tuvi.readings r CROSS JOIN tuvi.ai_settings s
                WHERE r.state IN {ACTIVE} AND (
                    (r.profile_id IS NOT NULL AND NOT s.reading_enabled)
                    OR (r.created_at < clock_timestamp() - interval '30 minutes'
                        AND coalesce(r.lease_until < clock_timestamp(), true)))
                FOR UPDATE OF r SKIP LOCKED
            ), ended AS (
                UPDATE tuvi.readings r SET state = 'canceled', reserved = 0, retry_at = NULL,
                    reason = CASE WHEN due.off THEN 'off' ELSE 'overdue' END,
                    finished_at = clock_timestamp(),
                    encrypted_draft = CASE WHEN r.profile_id IS NULL THEN r.encrypted_draft END
                FROM due WHERE r.id = due.id
                RETURNING r.id
            )
            SELECT count(*)::integer FROM ended
        $$
    """)
    # Books withdrawn and a switch turned off after the backup would be back on a restored copy.
    # It opens with neither, and the runbook says how to turn them on again.
    op.execute("ALTER FUNCTION tuvi.close_restore() RENAME TO close_restore_accounts")
    op.execute("""
        CREATE FUNCTION tuvi.close_restore() RETURNS TABLE (reapplied bigint, staff_revoked bigint)
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            UPDATE tuvi.kb_channel SET release_id = NULL, revision = revision + 1,
                changed_at = clock_timestamp();
            UPDATE tuvi.ai_settings SET reading_enabled = false, revision = revision + 1,
                changed_at = clock_timestamp();
            PERFORM tuvi.end_waiting_readings();
            RETURN QUERY SELECT * FROM tuvi.close_restore_accounts();
        END;
        $$
    """)
    for signature in (
        "ai_committed()",
        "reading_allowed(uuid,text)",
        "reading_frozen()",
        "end_waiting_readings()",
        "close_restore()",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.ai_committed() TO tuvi_api, tuvi_worker")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.end_waiting_readings() TO tuvi_api, tuvi_worker")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.reading_allowed(uuid,text) TO tuvi_worker")
    for signature in CRYPTO:
        op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_worker")

    op.execute("""
        GRANT SELECT ON tuvi.ai_settings, tuvi.readings, tuvi.llm_calls
        TO tuvi_api, tuvi_worker, tuvi_backup
    """)
    op.execute("GRANT SELECT ON SEQUENCE tuvi.llm_calls_id_seq TO tuvi_backup")
    op.execute("""
        GRANT UPDATE(reading_enabled,model,prompt,max_tokens,timeout_seconds,monthly_budget_cents,
            daily_turns,revision,changed_at) ON tuvi.ai_settings TO tuvi_api
    """)
    # The API asks for a reading. Only the worker, after the check, can put an article in it.
    op.execute("""
        GRANT INSERT(owner_id,profile_id,request_key,palace,fingerprint,knowledge_version,model,
            simulated,prompt,max_tokens,timeout_seconds,encrypted_pack,reserved)
            ON tuvi.readings TO tuvi_api
    """)
    op.execute("""
        GRANT UPDATE(state,reason,reserved,attempt,answers,lease_token,lease_until,retry_at,
            encrypted_draft,encrypted_article,problems,finished_at) ON tuvi.readings TO tuvi_worker
    """)
    op.execute("""
        GRANT INSERT(reading_id,model,prompt,phase,cost),
            UPDATE(outcome,input_tokens,output_tokens,cost,ms) ON tuvi.llm_calls TO tuvi_worker
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.readings, tuvi.llm_calls IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.readings) OR EXISTS (SELECT FROM tuvi.llm_calls)
            THEN RAISE EXCEPTION 'Refusing to drop readings or the record of what they cost';
            END IF;
        END;
        $$
    """)
    for signature in CRYPTO:
        op.execute(f"REVOKE EXECUTE ON FUNCTION tuvi.{signature} FROM tuvi_worker")
    op.execute("DROP FUNCTION tuvi.close_restore()")
    op.execute("ALTER FUNCTION tuvi.close_restore_accounts() RENAME TO close_restore")
    op.execute("DROP FUNCTION tuvi.end_waiting_readings()")
    op.execute("DROP FUNCTION tuvi.reading_allowed(uuid,text)")
    op.execute("DROP FUNCTION tuvi.ai_committed()")
    op.execute("DROP TABLE tuvi.llm_calls, tuvi.readings, tuvi.ai_settings")
    op.execute("DROP FUNCTION tuvi.reading_frozen()")
