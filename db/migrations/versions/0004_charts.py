"""Encrypted snapshots and per-session request keys, scoped to the lifetime of a draft."""

from alembic import op

revision = "0004_charts"
down_revision = "0003_previews"
FUNCTIONS = (
    "lock_chart_preview(text,uuid,uuid)",
    "save_chart(text,uuid,text)",
    "read_chart(text,uuid)",
)


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF NOT has_function_privilege('tuvi_crypto.pgp_sym_decrypt(bytea,text)', 'EXECUTE')
            THEN RAISE EXCEPTION 'Missing chart decryption bootstrap';
            END IF;
        END;
        $$
    """)
    op.execute("""
        ALTER TABLE tuvi.previews
        ADD CONSTRAINT previews_owner UNIQUE (preview_id, session_hash)
    """)
    op.execute("""
        CREATE TABLE tuvi.chart_versions (
            chart_version_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            preview_id uuid NOT NULL UNIQUE,
            session_hash bytea NOT NULL,
            rules_version text NOT NULL CHECK (length(rules_version) BETWEEN 1 AND 100),
            calendar_version text NOT NULL CHECK (length(calendar_version) BETWEEN 1 AND 100),
            encrypted_facts bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
            UNIQUE (preview_id, session_hash),
            FOREIGN KEY (preview_id, session_hash)
                REFERENCES tuvi.previews(preview_id, session_hash) ON DELETE CASCADE
        )
    """)
    # Claim a key before building. A failed build cannot commit a dangling claim.
    op.execute("""
        CREATE TABLE tuvi.chart_requests (
            session_hash bytea NOT NULL,
            idempotency_key uuid NOT NULL,
            preview_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
            PRIMARY KEY (session_hash, idempotency_key),
            FOREIGN KEY (preview_id, session_hash)
                REFERENCES tuvi.chart_versions(preview_id, session_hash) ON DELETE CASCADE
                DEFERRABLE INITIALLY DEFERRED
        )
    """)
    op.execute("CREATE INDEX ON tuvi.chart_requests(preview_id)")
    op.execute("GRANT SELECT ON tuvi.chart_versions, tuvi.chart_requests TO tuvi_backup")
    op.execute("""
        CREATE FUNCTION tuvi.lock_chart_preview(secret text, target uuid, request_key uuid)
        RETURNS TABLE (state text, draft text, existing_id uuid)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            subject bytea := sha256(decode(secret,'hex'));
            expiry timestamptz;
            payload bytea;
        BEGIN
            SELECT p.expires_at, p.encrypted_input INTO expiry, payload
            FROM tuvi.previews p WHERE p.preview_id=target AND p.session_hash=subject
            FOR UPDATE;
            IF NOT FOUND THEN
                SELECT p.expires_at INTO expiry FROM tuvi.expired_previews p
                WHERE p.preview_id=target AND p.session_hash=subject
                  AND p.expires_at > clock_timestamp()-interval '24 hours';
                state := CASE WHEN FOUND THEN 'expired' ELSE 'missing' END;
            ELSIF expiry <= clock_timestamp() THEN
                state := 'expired';
            ELSE
                INSERT INTO tuvi.chart_requests(session_hash, idempotency_key, preview_id)
                VALUES (subject, request_key, target) ON CONFLICT DO NOTHING;
                IF NOT FOUND AND NOT EXISTS (
                    SELECT FROM tuvi.chart_requests r WHERE r.session_hash=subject
                    AND r.idempotency_key=request_key AND r.preview_id=target
                ) THEN
                    state := 'conflict';
                ELSE
                    SELECT c.chart_version_id INTO existing_id FROM tuvi.chart_versions c
                    WHERE c.preview_id=target AND c.session_hash=subject;
                    draft := tuvi_crypto.pgp_sym_decrypt(payload, secret);
                    state := 'ready';
                END IF;
            END IF;
            RETURN NEXT;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.save_chart(secret text, target uuid, facts text)
        RETURNS uuid
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            subject bytea := sha256(decode(secret,'hex'));
            expiry timestamptz;
            result jsonb;
            snapshot jsonb := facts::jsonb;
            ident uuid;
        BEGIN
            SELECT p.expires_at, tuvi_crypto.pgp_sym_decrypt(p.encrypted_input, secret)::jsonb
                ->'result' INTO expiry, result
            FROM tuvi.previews p WHERE p.preview_id=target AND p.session_hash=subject FOR UPDATE;
            IF NOT FOUND OR NOT EXISTS (
                SELECT FROM tuvi.chart_requests r
                WHERE r.preview_id=target AND r.session_hash=subject
            ) OR result->'can_create' IS DISTINCT FROM 'true'::jsonb
              OR snapshot->'is_example' IS DISTINCT FROM 'true'::jsonb
              OR snapshot->>'rules_version' IS DISTINCT FROM result->>'rules_version'
              OR snapshot->>'calendar_version' IS DISTINCT FROM result->>'calendar_version'
            THEN RAISE EXCEPTION 'Invalid chart request';
            END IF;
            IF expiry <= clock_timestamp() THEN RETURN NULL; END IF;
            INSERT INTO tuvi.chart_versions
                (preview_id, session_hash, rules_version, calendar_version, encrypted_facts)
            VALUES (target, subject, result->>'rules_version', result->>'calendar_version',
                    tuvi_crypto.pgp_sym_encrypt(facts,secret,'cipher-algo=aes256,unicode-mode=1'))
            RETURNING chart_version_id INTO ident;
            RETURN ident;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.read_chart(secret text, target uuid)
        RETURNS TABLE (state text, facts text, rules_version text, calendar_version text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            expiry timestamptz;
            payload bytea;
        BEGIN
            SELECT p.expires_at, c.encrypted_facts, c.rules_version, c.calendar_version
            INTO expiry, payload, rules_version, calendar_version
            FROM tuvi.chart_versions c JOIN tuvi.previews p USING (preview_id,session_hash)
            WHERE c.chart_version_id=target AND c.session_hash=sha256(decode(secret,'hex'))
            FOR SHARE OF p;
            IF NOT FOUND THEN
                state := 'missing';
            ELSIF expiry <= clock_timestamp() THEN
                state := 'expired';
            ELSE
                facts := tuvi_crypto.pgp_sym_decrypt(payload,secret);
                state := 'ready';
            END IF;
            RETURN NEXT;
        END;
        $$
    """)
    for signature in FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_api")


def downgrade() -> None:
    op.execute("""
        LOCK TABLE tuvi.previews, tuvi.chart_versions, tuvi.chart_requests
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.chart_versions) OR EXISTS (SELECT FROM tuvi.chart_requests)
            THEN RAISE EXCEPTION 'Refusing to drop chart snapshots or request keys';
            END IF;
        END;
        $$
    """)
    for signature in FUNCTIONS:
        op.execute(f"DROP FUNCTION tuvi.{signature}")
    op.execute("DROP TABLE tuvi.chart_requests, tuvi.chart_versions")
    op.execute("ALTER TABLE tuvi.previews DROP CONSTRAINT previews_owner")
