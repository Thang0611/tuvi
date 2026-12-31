"""S08 questions about a chart: conversations, their own switch, and turns that outlive a text."""

from alembic import op

revision = "0013_threads"
down_revision = "0012_tickets"

ACTIVE = "('queued','running','validating','retry_wait')"
REASONS = (
    "'failed_check','refused','cut','unavailable','budget','off','consent','source_revoked',"
    "'overdue'"
)
# The question was answered by code: the books say nothing about it, or nobody should. Whether people
# have to answer it is never in clear, see filed() in src/application/chat.py.
OUTSIDE = "'not_in_books','not_told','not_about_chart'"
ENDING = """
    CREATE OR REPLACE FUNCTION tuvi.end_waiting_readings() RETURNS integer
    LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        WITH due AS (
            SELECT r.id, r.profile_id IS NOT NULL AND NOT {enabled} AS off
            FROM tuvi.readings r CROSS JOIN tuvi.ai_settings s
            WHERE r.state IN {active} AND (
                (r.profile_id IS NOT NULL AND NOT {enabled})
                OR (r.created_at < clock_timestamp() - interval '30 minutes'
                    AND coalesce(r.lease_until < clock_timestamp(), true)))
            FOR UPDATE OF r SKIP LOCKED
        ), ended AS (
            UPDATE tuvi.readings r SET state = 'canceled', reserved = 0, retry_at = NULL,
                reason = CASE WHEN due.off THEN 'off' ELSE 'overdue' END,
                finished_at = clock_timestamp(),
                encrypted_draft = CASE WHEN r.profile_id IS NULL THEN r.encrypted_draft END,
                encrypted_review = CASE WHEN r.profile_id IS NULL THEN r.encrypted_review END
            FROM due WHERE r.id = due.id
            RETURNING r.id
        )
        SELECT count(*)::integer FROM ended
    $$
"""
OF_ITS_KIND = "(CASE WHEN r.thread_id IS NULL THEN s.reading_enabled ELSE s.chat_enabled END)"


def one_active(only: str = "") -> None:
    """A second click or a second browser cannot queue the same palace twice."""
    op.execute("DROP INDEX tuvi.readings_one_active")
    op.execute(f"""
        CREATE UNIQUE INDEX readings_one_active ON tuvi.readings(profile_id, palace)
        WHERE state IN {ACTIVE}{only}
    """)


def upgrade() -> None:
    op.execute("""
        ALTER TABLE tuvi.ai_settings
            ADD chat_enabled boolean NOT NULL DEFAULT false,
            ADD daily_questions integer NOT NULL DEFAULT 10
                CHECK (daily_questions BETWEEN 0 AND 100)
    """)
    # One conversation for a profile, whose birth never changes. What was said is in readings.
    op.execute("""
        CREATE TABLE tuvi.threads (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            profile_id uuid NOT NULL UNIQUE REFERENCES tuvi.profiles(id) ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    # A question is a reading that belongs to a conversation. The question itself is in the pack.
    op.execute(f"""
        ALTER TABLE tuvi.readings
            ADD thread_id uuid REFERENCES tuvi.threads(id) ON DELETE CASCADE,
            ADD CHECK (thread_id IS NULL OR profile_id IS NOT NULL),
            DROP CONSTRAINT readings_reason_check,
            ADD CONSTRAINT readings_reason_check CHECK (reason IN ({REASONS},{OUTSIDE}))
    """)
    # Nobody knows what a question is about before a model has read it. Then the worker keeps the
    # statements of that subject and drops the others.
    op.execute("""
        ALTER TABLE tuvi.readings ALTER palace DROP NOT NULL,
            ADD CONSTRAINT readings_palace_known CHECK (
                palace IS NOT NULL OR (thread_id IS NOT NULL AND state <> 'ready'))
    """)
    op.execute("""
        ALTER TABLE tuvi.llm_calls DROP CONSTRAINT llm_calls_phase_check,
            ADD CONSTRAINT llm_calls_phase_check
                CHECK (phase IN ('write','repair','reread','sort'))
    """)
    # What an article rests on is chosen before a model sees it and never changes afterwards.
    op.execute("""
        CREATE FUNCTION tuvi.reading_settled() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            RAISE EXCEPTION 'What a reading rests on never changes';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER reading_settled BEFORE UPDATE OF palace, encrypted_pack ON tuvi.readings
        FOR EACH ROW WHEN (OLD.palace IS NOT NULL) EXECUTE FUNCTION tuvi.reading_settled()
    """)
    op.execute("CREATE INDEX ON tuvi.readings(thread_id, created_at DESC)")
    one_active(" AND thread_id IS NULL")
    op.execute(f"""
        CREATE UNIQUE INDEX readings_one_question ON tuvi.readings(thread_id)
        WHERE state IN {ACTIVE} AND thread_id IS NOT NULL
    """)
    # A turn stays taken when its text is deleted. Otherwise deleting would buy new ones. returned
    # keeps what only the deleted text could tell: that nothing was delivered for it.
    op.execute("""
        CREATE TABLE tuvi.turns (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE CASCADE,
            kind text NOT NULL CHECK (kind IN ('reading','question')),
            reading_id uuid REFERENCES tuvi.readings(id) ON DELETE SET NULL,
            returned boolean NOT NULL DEFAULT false,
            at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("CREATE INDEX ON tuvi.turns(owner_id, kind, at)")
    op.execute("CREATE INDEX ON tuvi.turns(reading_id)")
    op.execute("""
        INSERT INTO tuvi.turns(owner_id, kind, reading_id, at)
        SELECT owner_id, 'reading', id, created_at FROM tuvi.readings
        WHERE profile_id IS NOT NULL ORDER BY created_at, id
    """)
    op.execute("""
        CREATE FUNCTION tuvi.turn_returned() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            UPDATE tuvi.turns SET returned = true WHERE reading_id = OLD.id;
            RETURN OLD;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER turn_returned BEFORE DELETE ON tuvi.readings
        FOR EACH ROW WHEN (OLD.state <> 'ready')
        EXECUTE FUNCTION tuvi.turn_returned()
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.turn_returned() FROM PUBLIC")
    op.execute(ENDING.format(active=ACTIVE, enabled=OF_ITS_KIND))
    # Gone for good, and written in the list that is kept outside the database, so a restored copy
    # forgets it too.
    op.execute("""
        CREATE FUNCTION tuvi.delete_thread(target uuid, person uuid) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            PERFORM FROM tuvi.threads t JOIN tuvi.profiles p ON p.id = t.profile_id
            WHERE t.id = target AND p.owner_id = person AND p.deleted_at IS NULL FOR UPDATE OF t;
            IF NOT FOUND THEN RETURN false; END IF;
            DELETE FROM tuvi.threads WHERE id = target;
            INSERT INTO tuvi.profile_deletions(id, owner_id, completed_at)
            VALUES (target, person, clock_timestamp());
            RETURN true;
        END;
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION tuvi.close_restore()
        RETURNS TABLE (reapplied bigint, staff_revoked bigint)
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            UPDATE tuvi.kb_channel SET release_id = NULL, revision = revision + 1,
                changed_at = clock_timestamp();
            UPDATE tuvi.ai_settings SET reading_enabled = false, chat_enabled = false,
                revision = revision + 1, changed_at = clock_timestamp();
            PERFORM tuvi.end_waiting_readings();
            DELETE FROM tuvi.threads t WHERE EXISTS (
                SELECT FROM pg_temp.deletion_journal j WHERE j.id = t.id);
            -- No list says which drafts were deleted after the backup.
            DELETE FROM tuvi.ticket_shares WHERE profile_id IS NULL;
            RETURN QUERY SELECT * FROM tuvi.close_restore_accounts();
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.delete_thread(uuid,uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.delete_thread(uuid,uuid) TO tuvi_api")
    op.execute("GRANT UPDATE(chat_enabled, daily_questions) ON tuvi.ai_settings TO tuvi_api")
    op.execute("GRANT SELECT, INSERT(profile_id) ON tuvi.threads TO tuvi_api")
    op.execute("GRANT INSERT(thread_id) ON tuvi.readings TO tuvi_api")
    op.execute("GRANT UPDATE(palace, encrypted_pack) ON tuvi.readings TO tuvi_worker")
    op.execute("GRANT SELECT, INSERT(owner_id, kind, reading_id) ON tuvi.turns TO tuvi_api")
    op.execute("GRANT SELECT ON tuvi.threads, tuvi.turns TO tuvi_backup")
    op.execute("GRANT SELECT ON SEQUENCE tuvi.turns_id_seq TO tuvi_backup")


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.readings, tuvi.threads, tuvi.turns IN ACCESS EXCLUSIVE MODE")
    op.execute(f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.threads)
                OR EXISTS (SELECT FROM tuvi.readings WHERE reason IN ({OUTSIDE}))
                OR EXISTS (SELECT FROM tuvi.llm_calls WHERE phase = 'sort')
            THEN RAISE EXCEPTION 'Refusing to drop what people asked about their charts';
            END IF;
        END;
        $$
    """)
    op.execute("DROP FUNCTION tuvi.delete_thread(uuid,uuid)")
    op.execute("""
        CREATE OR REPLACE FUNCTION tuvi.close_restore()
        RETURNS TABLE (reapplied bigint, staff_revoked bigint)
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
    op.execute(ENDING.format(active=ACTIVE, enabled="s.reading_enabled"))
    op.execute("DROP TRIGGER reading_settled ON tuvi.readings")
    op.execute("DROP FUNCTION tuvi.reading_settled()")
    op.execute("DROP TRIGGER turn_returned ON tuvi.readings")
    op.execute("DROP FUNCTION tuvi.turn_returned()")
    op.execute("DROP TABLE tuvi.turns")
    op.execute("DROP INDEX tuvi.readings_one_question")
    one_active()
    op.execute(f"""
        ALTER TABLE tuvi.readings DROP CONSTRAINT readings_palace_known,
            ALTER palace SET NOT NULL, DROP thread_id,
            DROP CONSTRAINT readings_reason_check,
            ADD CONSTRAINT readings_reason_check CHECK (reason IN ({REASONS}))
    """)
    op.execute("""
        ALTER TABLE tuvi.llm_calls DROP CONSTRAINT llm_calls_phase_check,
            ADD CONSTRAINT llm_calls_phase_check CHECK (phase IN ('write','repair','reread'))
    """)
    op.execute("REVOKE UPDATE(palace, encrypted_pack) ON tuvi.readings FROM tuvi_worker")
    op.execute("DROP TABLE tuvi.threads")
    op.execute("ALTER TABLE tuvi.ai_settings DROP chat_enabled, DROP daily_questions")
