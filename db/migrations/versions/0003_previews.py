"""Guest-owned, encrypted and expiring drafts. Requires admin bootstrap db/crypto.sql."""

from alembic import op

revision = "0003_previews"
down_revision = "0002_public_content"

FUNCTIONS = (
    "save_preview(text,text,text,text,text)",
    "delete_preview(text,uuid)",
    "purge_previews()",
)


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF NOT has_function_privilege('tuvi_crypto.pgp_sym_encrypt(text,text,text)', 'EXECUTE')
            THEN RAISE EXCEPTION 'Missing preview encryption bootstrap';
            END IF;
        END;
        $$
    """)
    op.execute("""
        CREATE TABLE tuvi.previews (
            preview_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            session_hash bytea NOT NULL CHECK (octet_length(session_hash)=32),
            payload_version integer NOT NULL DEFAULT 1 CHECK (payload_version=1),
            encrypted_input bytea NOT NULL,
            encrypted_nickname bytea,
            encrypted_context bytea,
            created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
            expires_at timestamptz NOT NULL DEFAULT statement_timestamp()+interval '24 hours',
            CHECK (expires_at > created_at AND expires_at <= created_at+interval '24 hours')
        )
    """)
    op.execute("CREATE INDEX ON tuvi.previews(session_hash, expires_at)")
    op.execute("CREATE INDEX ON tuvi.previews(expires_at)")
    op.execute("""
        CREATE TABLE tuvi.expired_previews (
            preview_id uuid PRIMARY KEY,
            session_hash bytea NOT NULL CHECK (octet_length(session_hash)=32),
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX ON tuvi.expired_previews(expires_at)")
    op.execute("GRANT SELECT ON tuvi.previews, tuvi.expired_previews TO tuvi_backup")
    # Accept an incoming key only when it matches a previously issued, live session.
    # Separate rows per draft keep edits in independent tabs isolated.
    op.execute("""
        CREATE FUNCTION tuvi.save_preview(
            prior text, fresh text, birth text, nickname text, context_data text
        ) RETURNS TABLE (preview_id uuid, expires_at timestamptz, rotated boolean)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            secret text;
            opts constant text := 'cipher-algo=aes256,unicode-mode=1';
        BEGIN
            IF fresh IS NULL OR fresh !~ '^[0-9a-f]{64}$' OR birth IS NULL THEN
                RAISE EXCEPTION 'Invalid draft';
            END IF;
            rotated := NOT EXISTS (
                SELECT FROM tuvi.previews p
                WHERE p.session_hash=sha256(decode(prior,'hex'))
                  AND p.expires_at > clock_timestamp()
            );
            secret := CASE WHEN rotated THEN fresh ELSE prior END;
            INSERT INTO tuvi.previews AS p
                (session_hash,encrypted_input,encrypted_nickname,encrypted_context)
            VALUES (
                sha256(decode(secret,'hex')),
                tuvi_crypto.pgp_sym_encrypt(birth,secret,opts),
                tuvi_crypto.pgp_sym_encrypt(nickname,secret,opts),
                tuvi_crypto.pgp_sym_encrypt(context_data,secret,opts)
            ) RETURNING p.preview_id, p.expires_at INTO preview_id, expires_at;
            RETURN NEXT;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.delete_preview(secret text, target uuid) RETURNS text
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            subject bytea := sha256(decode(secret,'hex'));
            expiry timestamptz;
        BEGIN
            DELETE FROM tuvi.previews WHERE preview_id=target AND session_hash=subject
            RETURNING expires_at INTO expiry;
            IF FOUND THEN
                IF expiry <= clock_timestamp() THEN RETURN 'expired'; END IF;
                RETURN 'deleted';
            END IF;
            DELETE FROM tuvi.expired_previews WHERE preview_id=target AND session_hash=subject
            RETURNING expires_at INTO expiry;
            IF FOUND AND expiry > clock_timestamp()-interval '24 hours' THEN
                RETURN 'expired';
            END IF;
            RETURN 'missing';
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.purge_previews() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            WITH stale AS (
                DELETE FROM tuvi.previews WHERE expires_at <= statement_timestamp()
                RETURNING preview_id, session_hash, expires_at
            )
            INSERT INTO tuvi.expired_previews SELECT * FROM stale
            WHERE expires_at > statement_timestamp()-interval '24 hours';
            DELETE FROM tuvi.expired_previews
            WHERE expires_at <= statement_timestamp()-interval '24 hours';
        $$
    """)
    for signature in FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_api")


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.previews, tuvi.expired_previews IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.previews) OR EXISTS (SELECT FROM tuvi.expired_previews)
            THEN RAISE EXCEPTION 'Refusing to drop previews or expiry markers';
            END IF;
        END;
        $$
    """)
    for signature in FUNCTIONS:
        op.execute(f"DROP FUNCTION tuvi.{signature}")
    op.execute("DROP TABLE tuvi.expired_previews, tuvi.previews")
