"""S05 encrypted synthetic profiles, consent history and durable deletion receipts."""

from alembic import op

revision = "0006_profiles"
down_revision = "0005_accounts"

API_FUNCTIONS = (
    "profile_claim_source(text,uuid)",
    "profile_encrypt(text,text)",
    "profile_decrypt(bytea,text)",
)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tuvi.profiles (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            encrypted_data bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            deleted_at timestamptz
        )
    """)
    op.execute("CREATE INDEX ON tuvi.profiles(owner_id, created_at DESC, id)")
    op.execute("""
        CREATE TABLE tuvi.profile_claims (
            preview_id uuid PRIMARY KEY REFERENCES tuvi.previews(preview_id) ON DELETE CASCADE,
            profile_id uuid UNIQUE REFERENCES tuvi.profiles(id) ON DELETE SET NULL
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.profile_consents (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            purpose text NOT NULL CHECK (purpose IN ('profile_storage','ai_processing','marketing')),
            notice_version text NOT NULL CHECK (length(notice_version) BETWEEN 1 AND 100),
            granted boolean NOT NULL,
            chosen_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("""
        CREATE INDEX ON tuvi.profile_consents(owner_id, notice_version, purpose, id DESC)
    """)
    op.execute("""
        CREATE TABLE tuvi.profile_deletions (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            requested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            completed_at timestamptz
        )
    """)
    op.execute("CREATE INDEX ON tuvi.profile_deletions(owner_id)")
    op.execute("""
        CREATE INDEX ON tuvi.profile_deletions(requested_at, id) WHERE completed_at IS NULL
    """)
    op.execute("""
        CREATE FUNCTION tuvi.profile_claim_source(secret text, target uuid)
        RETURNS TABLE (draft text, chart_id uuid, facts text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            expiry timestamptz;
            payload bytea;
        BEGIN
            SELECT p.expires_at, p.encrypted_input
            INTO expiry, payload
            FROM tuvi.previews p
            WHERE p.preview_id = target AND p.session_hash = sha256(decode(secret,'hex'))
            FOR UPDATE OF p;
            IF NOT FOUND OR expiry <= clock_timestamp() THEN RETURN; END IF;

            draft := tuvi_crypto.pgp_sym_decrypt(payload, secret);
            SELECT c.chart_version_id, tuvi_crypto.pgp_sym_decrypt(c.encrypted_facts, secret)
            INTO chart_id, facts
            FROM tuvi.chart_versions c WHERE c.preview_id = target;
            RETURN NEXT;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.profile_encrypt(data text, secret text) RETURNS bytea
        LANGUAGE sql STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT tuvi_crypto.pgp_sym_encrypt(data, secret, 'cipher-algo=aes256,unicode-mode=1')
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.profile_decrypt(data bytea, secret text) RETURNS text
        LANGUAGE sql STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT tuvi_crypto.pgp_sym_decrypt(data, secret)
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.purge_profile_batch() RETURNS integer
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            WITH pending AS (
                SELECT d.id, d.owner_id
                FROM tuvi.profile_deletions d
                WHERE d.completed_at IS NULL
                ORDER BY d.requested_at, d.id
                LIMIT 25 FOR UPDATE SKIP LOCKED
            ), purged AS (
                DELETE FROM tuvi.profiles p USING pending
                WHERE p.id = pending.id AND p.owner_id = pending.owner_id
                    AND p.deleted_at IS NOT NULL
                RETURNING p.id
            ), completed AS (
                UPDATE tuvi.profile_deletions d SET completed_at = clock_timestamp()
                FROM purged WHERE d.id = purged.id
                RETURNING d.id
            )
            SELECT count(*)::integer FROM completed
        $$
    """)
    for signature in API_FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_api")
    op.execute("REVOKE ALL ON FUNCTION tuvi.purge_profile_batch() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.purge_profile_batch() TO tuvi_worker")
    op.execute("""
        GRANT SELECT, INSERT ON tuvi.profiles, tuvi.profile_claims, tuvi.profile_consents,
            tuvi.profile_deletions TO tuvi_api
    """)
    op.execute("GRANT UPDATE(encrypted_data, deleted_at) ON tuvi.profiles TO tuvi_api")
    op.execute("""
        GRANT SELECT ON tuvi.profiles, tuvi.profile_claims, tuvi.profile_consents,
            tuvi.profile_deletions TO tuvi_backup
    """)
    op.execute("GRANT SELECT ON SEQUENCE tuvi.profile_consents_id_seq TO tuvi_backup")


def downgrade() -> None:
    op.execute("""
        LOCK TABLE tuvi.profiles, tuvi.profile_claims, tuvi.profile_consents, tuvi.profile_deletions
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.profiles)
                OR EXISTS (SELECT FROM tuvi.profile_claims)
                OR EXISTS (SELECT FROM tuvi.profile_consents)
                OR EXISTS (SELECT FROM tuvi.profile_deletions)
            THEN RAISE EXCEPTION 'Refusing to drop profile data, choices or deletion receipts';
            END IF;
        END;
        $$
    """)
    op.execute("DROP FUNCTION tuvi.purge_profile_batch()")
    for signature in API_FUNCTIONS:
        op.execute(f"DROP FUNCTION tuvi.{signature}")
    op.execute(
        "DROP TABLE tuvi.profile_deletions, tuvi.profile_consents, tuvi.profile_claims, tuvi.profiles"
    )
