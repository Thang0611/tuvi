"""S07 second reader: a model that reads an article before anyone else, and what it said."""

from alembic import op

revision = "0011_second_reader"
down_revision = "0010_readings"

ACTIVE = "('queued','running','validating','retry_wait')"
ENDING = """
    CREATE OR REPLACE FUNCTION tuvi.end_waiting_readings() RETURNS integer
    LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        WITH due AS (
            SELECT r.id, r.profile_id IS NOT NULL AND NOT s.reading_enabled AS off
            FROM tuvi.readings r CROSS JOIN tuvi.ai_settings s
            WHERE r.state IN {active} AND (
                (r.profile_id IS NOT NULL AND NOT s.reading_enabled)
                OR (r.created_at < clock_timestamp() - interval '30 minutes'
                    AND coalesce(r.lease_until < clock_timestamp(), true)))
            FOR UPDATE OF r SKIP LOCKED
        ), ended AS (
            UPDATE tuvi.readings r SET state = 'canceled', reserved = 0, retry_at = NULL,
                reason = CASE WHEN due.off THEN 'off' ELSE 'overdue' END,
                finished_at = clock_timestamp(),
                {kept}
            FROM due WHERE r.id = due.id
            RETURNING r.id
        )
        SELECT count(*)::integer FROM ended
    $$
"""
DRAFT = "encrypted_draft = CASE WHEN r.profile_id IS NULL THEN r.encrypted_draft END"
REVIEW = "encrypted_review = CASE WHEN r.profile_id IS NULL THEN r.encrypted_review END"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE tuvi.ai_settings
            ADD reader text NOT NULL DEFAULT 'gia-lap' CHECK (reader ~ '^[a-z0-9.-]{2,60}$'),
            ALTER prompt SET DEFAULT 'cung-2'
    """)
    # The first prompt is gone from the program. It never wrote for a customer.
    op.execute("UPDATE tuvi.ai_settings SET prompt = 'cung-2' WHERE prompt = 'cung-1'")
    # NULL for readings from before. What a reader said quotes the article, so it is encrypted and
    # leaves with the draft.
    op.execute("ALTER TABLE tuvi.readings ADD reader text, ADD encrypted_review bytea")
    op.execute("""
        ALTER TABLE tuvi.llm_calls DROP CONSTRAINT llm_calls_phase_check,
            ADD CONSTRAINT llm_calls_phase_check CHECK (phase IN ('write','repair','reread'))
    """)
    op.execute(ENDING.format(active=ACTIVE, kept=f"{DRAFT}, {REVIEW}"))
    op.execute("GRANT UPDATE(reader) ON tuvi.ai_settings TO tuvi_api")
    op.execute("GRANT INSERT(reader) ON tuvi.readings TO tuvi_api")
    op.execute("GRANT UPDATE(encrypted_review) ON tuvi.readings TO tuvi_worker")


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.readings, tuvi.llm_calls IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.readings WHERE reader IS NOT NULL)
                OR EXISTS (SELECT FROM tuvi.llm_calls WHERE phase = 'reread')
            THEN RAISE EXCEPTION 'Refusing to drop who read these articles and what it cost';
            END IF;
        END;
        $$
    """)
    op.execute(ENDING.format(active=ACTIVE, kept=DRAFT))
    op.execute("""
        ALTER TABLE tuvi.llm_calls DROP CONSTRAINT llm_calls_phase_check,
            ADD CONSTRAINT llm_calls_phase_check CHECK (phase IN ('write','repair'))
    """)
    op.execute("ALTER TABLE tuvi.readings DROP encrypted_review, DROP reader")
    op.execute("ALTER TABLE tuvi.ai_settings DROP reader, ALTER prompt SET DEFAULT 'cung-1'")
