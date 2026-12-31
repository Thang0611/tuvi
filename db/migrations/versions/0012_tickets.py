"""S08 tickets: reports from guests and account holders, and the answers to them."""

from alembic import op

revision = "0012_tickets"
down_revision = "0011_second_reader"


def upgrade() -> None:
    # The code of a ticket is not here, only its mark and the four characters staff see. Every text
    # is encrypted. What the thing was made with stays in clear after the texts are erased.
    op.execute("""
        CREATE TABLE tuvi.tickets (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            request_hash bytea NOT NULL UNIQUE CHECK (octet_length(request_hash) = 32),
            report_mark bytea NOT NULL CHECK (octet_length(report_mark) = 32),
            code_hash bytea NOT NULL UNIQUE CHECK (octet_length(code_hash) = 32),
            code_start text NOT NULL CHECK (code_start ~ '^[2-9A-HJ-NP-Z]{4}$'),
            -- Only to count what one sender sent. Gone after an hour.
            sender bytea CHECK (octet_length(sender) = 32),
            kind text NOT NULL CHECK (kind IN ('useful','wrong_fact','unclear','worrying',
                'chart_wrong','site','privacy','other')),
            state text NOT NULL CHECK (state IN ('open','in_progress','answered','closed')),
            encrypted_message bytea,
            encrypted_answer bytea,
            rules_version text,
            palace text,
            knowledge_version text,
            prompt text,
            model text,
            reader text,
            revision integer NOT NULL DEFAULT 1 CHECK (revision > 0),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("CREATE INDEX ON tuvi.tickets(created_at DESC, id)")
    op.execute("CREATE INDEX ON tuvi.tickets(updated_at)")
    # What the sender chose to add. It goes when the profile or the reading it came from goes.
    op.execute("""
        CREATE TABLE tuvi.ticket_shares (
            ticket_id uuid PRIMARY KEY REFERENCES tuvi.tickets(id) ON DELETE CASCADE,
            kind text NOT NULL CHECK (kind IN ('excerpt','birth')),
            reading_id uuid REFERENCES tuvi.readings(id) ON DELETE CASCADE,
            profile_id uuid REFERENCES tuvi.profiles(id) ON DELETE CASCADE,
            -- No reference: a draft that merely expires leaves its report whole, one that is deleted
            -- takes the birth data along.
            chart_mark bytea CHECK (octet_length(chart_mark) = 32),
            encrypted_data bytea NOT NULL,
            CHECK (kind = 'birth' OR (reading_id IS NOT NULL AND profile_id IS NOT NULL))
        )
    """)
    op.execute("CREATE INDEX ON tuvi.ticket_shares(reading_id)")
    op.execute("CREATE INDEX ON tuvi.ticket_shares(profile_id)")
    op.execute("CREATE INDEX ON tuvi.ticket_shares(chart_mark)")
    op.execute("""
        CREATE FUNCTION tuvi.delete_draft_shares(secret text, target uuid) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            -- A ticket about this draft that is being filed right now holds the draft. Wait for it.
            SELECT FROM tuvi.previews
            WHERE preview_id = target AND session_hash = sha256(decode(secret,'hex')) FOR UPDATE;
            DELETE FROM tuvi.ticket_shares s USING tuvi.chart_versions c
            WHERE c.preview_id = target AND c.session_hash = sha256(decode(secret,'hex'))
                AND s.chart_mark = sha256(uuid_send(c.chart_version_id))
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.delete_draft_shares(text,uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.delete_draft_shares(text,uuid) TO tuvi_api")
    # A draft that somebody saves as a profile hands over what was shared of it: that goes with the
    # profile from then on.
    op.execute("""
        CREATE FUNCTION tuvi.keep_draft_shares() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            UPDATE tuvi.ticket_shares s SET profile_id = NEW.profile_id
            FROM tuvi.chart_versions c
            WHERE c.preview_id = NEW.preview_id
                AND s.chart_mark = sha256(uuid_send(c.chart_version_id));
            RETURN NULL;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.keep_draft_shares() FROM PUBLIC")
    op.execute("""
        CREATE TRIGGER keep_draft_shares AFTER INSERT ON tuvi.profile_claims
        FOR EACH ROW EXECUTE FUNCTION tuvi.keep_draft_shares()
    """)
    # The API may not delete, so a function with one purpose does it. It keeps the date of the last
    # update: that is when somebody last worked on the ticket. Lookups are counted in a table that
    # is otherwise swept only where accounts are on.
    op.execute("""
        CREATE FUNCTION tuvi.purge_tickets() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            UPDATE tuvi.tickets SET sender = NULL
            WHERE sender IS NOT NULL AND created_at < clock_timestamp() - interval '1 hour';
            DELETE FROM tuvi.ticket_shares s USING tuvi.tickets t
            WHERE t.id = s.ticket_id AND t.updated_at < clock_timestamp() - interval '90 days';
            UPDATE tuvi.tickets SET encrypted_message = NULL, encrypted_answer = NULL
            WHERE updated_at < clock_timestamp() - interval '90 days'
                AND (encrypted_message IS NOT NULL OR encrypted_answer IS NOT NULL);
            DELETE FROM tuvi.account_attempts
            WHERE scope = 'ticket_lookup' AND expires_at <= clock_timestamp();
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tuvi.purge_tickets() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.purge_tickets() TO tuvi_api")
    op.execute("""
        GRANT SELECT, INSERT(request_hash, report_mark, code_hash, code_start, sender, kind, state,
                encrypted_message, rules_version, palace, knowledge_version, prompt, model, reader),
            UPDATE(state, encrypted_answer, revision, updated_at)
        ON tuvi.tickets TO tuvi_api
    """)
    op.execute("GRANT SELECT, INSERT ON tuvi.ticket_shares TO tuvi_api")
    op.execute("GRANT SELECT ON tuvi.tickets, tuvi.ticket_shares TO tuvi_backup")


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.tickets IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.tickets)
            THEN RAISE EXCEPTION 'Refusing to drop the tickets people sent';
            END IF;
        END;
        $$
    """)
    op.execute("DROP TRIGGER keep_draft_shares ON tuvi.profile_claims")
    op.execute("DROP FUNCTION tuvi.keep_draft_shares()")
    op.execute("DROP FUNCTION tuvi.purge_tickets()")
    op.execute("DROP FUNCTION tuvi.delete_draft_shares(text,uuid)")
    op.execute("DROP TABLE tuvi.ticket_shares, tuvi.tickets")
