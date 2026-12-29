"""Append-only public content and decisions. No default publications."""

from alembic import op

revision = "0002_public_content"
down_revision = "0001_platform_foundation"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tuvi.content_versions (
            slug text NOT NULL CHECK (slug IN (
                'default', 'gioi-thieu', 'huong-dan', 'cau-hoi', 'lien-he', 'don-vi',
                'dieu-khoan', 'rieng-tu', 'bang-gia', 'giao-nhan', 'hoan-tien'
            )),
            version integer NOT NULL CHECK (version > 0),
            payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (slug, version)
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.content_reviews (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            slug text NOT NULL,
            version integer NOT NULL,
            decision text NOT NULL CHECK (decision IN ('publish', 'withdraw')),
            reviewer text NOT NULL CHECK (reviewer ~ '[^[:space:]]'),
            reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            FOREIGN KEY (slug, version) REFERENCES tuvi.content_versions (slug, version)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.content_reviews (slug, id DESC)")
    op.execute("""
        CREATE FUNCTION tuvi.reject_content_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Content and reviews are append-only';
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.reject_content_change() FROM PUBLIC")
    for table in ("content_versions", "content_reviews"):
        op.execute(f"""
            CREATE TRIGGER immutable_content BEFORE UPDATE OR DELETE OR TRUNCATE
            ON tuvi.{table} FOR EACH STATEMENT EXECUTE FUNCTION tuvi.reject_content_change()
        """)
    # IDs order decisions even if concurrent transactions commit in reverse.
    # Pick the last decision before filtering so withdrawal hides all prior versions.
    op.execute("""
        CREATE VIEW tuvi.published_content WITH (security_barrier = true) AS
        SELECT v.slug, v.version, v.payload
        FROM (
            SELECT DISTINCT ON (slug) slug, version, decision
            FROM tuvi.content_reviews
            ORDER BY slug, id DESC
        ) AS current_review JOIN tuvi.content_versions AS v USING (slug, version)
        WHERE current_review.decision = 'publish'
    """)
    op.execute("GRANT SELECT ON tuvi.published_content TO tuvi_api, tuvi_backup")
    op.execute("GRANT SELECT ON tuvi.content_versions, tuvi.content_reviews TO tuvi_backup")
    op.execute("GRANT SELECT ON SEQUENCE tuvi.content_reviews_id_seq TO tuvi_backup")


def downgrade() -> None:
    # The migration runs in one transaction. Keep concurrent writers out until commit.
    op.execute("LOCK TABLE tuvi.content_versions, tuvi.content_reviews IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.content_versions)
               OR EXISTS (SELECT FROM tuvi.content_reviews) THEN
                RAISE EXCEPTION 'Refusing to drop stored content or review history';
            END IF;
        END;
        $$
    """)
    op.execute("DROP VIEW tuvi.published_content")
    op.execute("DROP TABLE tuvi.content_reviews")
    op.execute("DROP TABLE tuvi.content_versions")
    op.execute("DROP FUNCTION tuvi.reject_content_change()")
