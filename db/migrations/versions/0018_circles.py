"""S15 and S17 circles: 2 to 5 seats, each holding a profile that its own keeper agreed to compare.

The words a customer typed to name an open seat are encrypted like the rest of their private data.
Of an invitation only the hash of its token is kept.
"""

from alembic import op

revision = "0018_circles"
down_revision = "0017_library"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE tuvi.circles (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            context text NOT NULL CHECK (context IN
                ('tinh_yeu','doi_tac','quan_ly','dong_nghiep','gia_dinh','ban_be')),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            closed_at timestamptz,
            closed_reason text CHECK (closed_reason IN ('owner','restore')),
            CHECK ((closed_at IS NULL) = (closed_reason IS NULL))
        )
    """)
    # A purged profile leaves its seat empty, which reads as withdrawn.
    op.execute("""
        CREATE TABLE tuvi.circle_members (
            circle_id uuid NOT NULL REFERENCES tuvi.circles(id) ON DELETE CASCADE,
            seat smallint NOT NULL CHECK (seat BETWEEN 1 AND 5),
            profile_id uuid REFERENCES tuvi.profiles(id) ON DELETE SET NULL,
            owner_id uuid REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            role text NOT NULL CHECK (role ~ '^[a-z_]{1,20}$'),
            label bytea,
            invite_hash bytea UNIQUE CHECK (length(invite_hash) = 32),
            invite_expires_at timestamptz,
            state text NOT NULL CHECK (state IN ('invited','accepted','declined','withdrawn')),
            notice_version text,
            decided_at timestamptz,
            PRIMARY KEY (circle_id, seat),
            CHECK (invite_hash IS NULL OR (state = 'invited' AND invite_expires_at IS NOT NULL)),
            CHECK (state <> 'accepted'
                OR (owner_id IS NOT NULL AND notice_version IS NOT NULL AND decided_at IS NOT NULL))
        )
    """)
    # Two seats of one circle never hold the same profile, even when two answers race.
    op.execute("""
        CREATE UNIQUE INDEX circle_members_once ON tuvi.circle_members(circle_id, profile_id)
        WHERE profile_id IS NOT NULL
    """)
    op.execute("CREATE INDEX ON tuvi.circles(owner_id, created_at DESC)")
    op.execute("CREATE INDEX ON tuvi.circle_members(owner_id)")
    op.execute("CREATE INDEX ON tuvi.circle_members(profile_id)")
    op.execute("GRANT SELECT, INSERT, DELETE ON tuvi.circles TO tuvi_api")
    op.execute("GRANT UPDATE(closed_at, closed_reason) ON tuvi.circles TO tuvi_api")
    op.execute("GRANT SELECT, INSERT ON tuvi.circle_members TO tuvi_api")
    op.execute("""
        GRANT UPDATE(profile_id, owner_id, role, label, invite_hash, invite_expires_at, state,
            notice_version, decided_at) ON tuvi.circle_members TO tuvi_api
    """)
    op.execute("GRANT SELECT ON tuvi.circles, tuvi.circle_members TO tuvi_backup")


def downgrade() -> None:
    op.execute("DROP TABLE tuvi.circle_members, tuvi.circles")
