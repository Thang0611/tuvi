"""S07 knowledge library: imported packs, releases, revoked sources and the expert status."""

from alembic import op

revision = "0009_knowledge"
down_revision = "0008_admin"

TABLES = (
    "kb_sources",
    "kb_packs",
    "kb_units",
    "kb_expert_reviews",
    "kb_releases",
    "kb_release_packs",
    "kb_channel",
)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tuvi.kb_sources (
            id text PRIMARY KEY CHECK (id ~ '^[a-z0-9-]{2,40}$'),
            title text NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
            revoked_at timestamptz,
            revoked_reason text NOT NULL DEFAULT '' CHECK (length(revoked_reason) <= 500)
        )
    """)
    # One import of one source. A corrected profile or a better reader makes a new pack.
    op.execute("""
        CREATE TABLE tuvi.kb_packs (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            source_id text NOT NULL REFERENCES tuvi.kb_sources(id) ON DELETE RESTRICT,
            digest text NOT NULL UNIQUE CHECK (digest ~ '^[a-f0-9]{64}$'),
            checker text NOT NULL CHECK (length(checker) BETWEEN 1 AND 40),
            profile jsonb NOT NULL,
            summary jsonb NOT NULL,
            imported_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            UNIQUE (id, source_id)
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.kb_units (
            pack_id uuid NOT NULL REFERENCES tuvi.kb_packs(id) ON DELETE CASCADE,
            position integer NOT NULL CHECK (position >= 0),
            id text NOT NULL CHECK (id ~ '^[a-f0-9]{20}$'),
            body jsonb NOT NULL,
            usable boolean NOT NULL GENERATED ALWAYS AS (body->'problems' = '[]'::jsonb) STORED,
            PRIMARY KEY (pack_id, position),
            UNIQUE (pack_id, id)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.kb_units(id)")
    # The unit ID is the hash of its content, so a verdict follows the statement into a later
    # pack and never sticks to changed words. The last row counts.
    op.execute("""
        CREATE TABLE tuvi.kb_expert_reviews (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            unit_id text NOT NULL CHECK (unit_id ~ '^[a-f0-9]{20}$'),
            verdict text NOT NULL CHECK (verdict IN ('verified','rejected')),
            reviewer text NOT NULL CHECK (length(btrim(reviewer)) BETWEEN 2 AND 200),
            reference text NOT NULL CHECK (length(btrim(reference)) BETWEEN 5 AND 500),
            reviewed_on date NOT NULL,
            recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("CREATE INDEX ON tuvi.kb_expert_reviews(unit_id, id DESC)")
    # No author means it was published with the command on the server.
    op.execute("""
        CREATE TABLE tuvi.kb_releases (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            version text NOT NULL UNIQUE CHECK (version ~ '^[A-Za-z0-9][A-Za-z0-9._-]{2,59}$'),
            reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 500),
            author uuid REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    # The two-column reference and the primary key allow one pack per source.
    op.execute("""
        CREATE TABLE tuvi.kb_release_packs (
            release_id uuid NOT NULL REFERENCES tuvi.kb_releases(id) ON DELETE CASCADE,
            source_id text NOT NULL,
            pack_id uuid NOT NULL,
            PRIMARY KEY (release_id, source_id),
            FOREIGN KEY (pack_id, source_id)
                REFERENCES tuvi.kb_packs(id, source_id) ON DELETE RESTRICT
        )
    """)
    # One row. NULL means no knowledge is served. Every change of what readers get, including a
    # revoked source and an expert verdict, raises the revision, so a cached copy can tell.
    op.execute("""
        CREATE TABLE tuvi.kb_channel (
            id boolean PRIMARY KEY DEFAULT true CHECK (id),
            release_id uuid REFERENCES tuvi.kb_releases(id) ON DELETE RESTRICT,
            revision integer NOT NULL DEFAULT 1,
            changed_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("INSERT INTO tuvi.kb_channel DEFAULT VALUES")
    op.execute("""
        CREATE FUNCTION tuvi.kb_frozen() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            RAISE EXCEPTION 'Knowledge is replaced by a new import, never edited';
        END;
        $$
    """)
    for table in ("kb_packs", "kb_units", "kb_expert_reviews", "kb_releases", "kb_release_packs"):
        op.execute(f"""
            CREATE TRIGGER frozen BEFORE UPDATE ON tuvi.{table}
            FOR EACH STATEMENT EXECUTE FUNCTION tuvi.kb_frozen()
        """)

    # Which of these statements may no longer be shown. The source is part of the hash, so a
    # statement belongs to one source however many packs hold it.
    op.execute("""
        CREATE FUNCTION tuvi.kb_withdrawn(units text[]) RETURNS SETOF text
        LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
            SELECT DISTINCT given.id FROM unnest(units) AS given(id)
            WHERE 'rejected' = (SELECT r.verdict FROM tuvi.kb_expert_reviews r
                    WHERE r.unit_id = given.id ORDER BY r.id DESC LIMIT 1)
                OR EXISTS (SELECT FROM tuvi.kb_units u
                    JOIN tuvi.kb_packs p ON p.id = u.pack_id
                    JOIN tuvi.kb_sources s ON s.id = p.source_id
                    WHERE u.id = given.id AND s.revoked_at IS NOT NULL)
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.kb_withdrawn(text[]) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.kb_withdrawn(text[]) TO tuvi_api, tuvi_worker")

    # Imports and expert verdicts need the migrator password, which only the server owner has.
    for table in TABLES:
        op.execute(f"GRANT SELECT ON tuvi.{table} TO tuvi_api, tuvi_backup")
    # The worker asks what was withdrawn. What is being served is not its business.
    op.execute("""
        GRANT SELECT ON tuvi.kb_sources, tuvi.kb_packs, tuvi.kb_units, tuvi.kb_expert_reviews
        TO tuvi_worker
    """)
    op.execute("GRANT SELECT ON SEQUENCE tuvi.kb_expert_reviews_id_seq TO tuvi_backup")
    op.execute("GRANT INSERT ON tuvi.kb_releases, tuvi.kb_release_packs TO tuvi_api")
    op.execute("GRANT UPDATE(revoked_at,revoked_reason) ON tuvi.kb_sources TO tuvi_api")
    op.execute("GRANT UPDATE(release_id,revision,changed_at) ON tuvi.kb_channel TO tuvi_api")


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.kb_packs, tuvi.kb_expert_reviews IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.kb_packs) OR EXISTS (SELECT FROM tuvi.kb_expert_reviews)
            THEN RAISE EXCEPTION 'Refusing to drop imported knowledge or expert verdicts';
            END IF;
        END;
        $$
    """)
    op.execute("DROP FUNCTION tuvi.kb_withdrawn(text[])")
    op.execute("DROP TABLE " + ", ".join(f"tuvi.{table}" for table in TABLES))
    op.execute("DROP FUNCTION tuvi.kb_frozen()")
