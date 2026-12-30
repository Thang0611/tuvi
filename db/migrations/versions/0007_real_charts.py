"""Store calculated charts, not only the synthetic example.

save_chart used to require is_example = true in the snapshot. The owner lifted that block for
the development phase on 2026-12-30, so the flag must only be a boolean. Version checks,
session ownership and the request-key requirement are unchanged.
"""

from alembic import op

revision = "0007_real_charts"
down_revision = "0006_profiles"

_SAVE_CHART = """
    CREATE OR REPLACE FUNCTION tuvi.save_chart(secret text, target uuid, facts text)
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
          OR {example_check}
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
"""


def upgrade() -> None:
    op.execute(
        _SAVE_CHART.format(
            example_check="jsonb_typeof(snapshot->'is_example') IS DISTINCT FROM 'boolean'"
        )
    )


def downgrade() -> None:
    op.execute(
        _SAVE_CHART.format(example_check="snapshot->'is_example' IS DISTINCT FROM 'true'::jsonb")
    )
