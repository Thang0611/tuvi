"""S10 reports: one PDF of a chart that was bought whole, and the mail that says it is there.

A report is a frozen copy of what code prints, and links to articles that the queue of readings
writes. It calls no AI and moves no money. The file is kept apart, so that it can go after a while
and be built again from the same words.
"""

from alembic import op

revision = "0015_reports"
down_revision = "0014_shop"

CODE = "[2-9A-HJ-NP-Z]{8}"
ACTIVE = "('queued','running','validating','retry_wait')"
OPEN_JOBS = "('writing','building')"
UNSENT = "('held','queued','sending')"
# An article of a report may wait a day for its turn. Somebody waits in front of every other one.
ENDING = """
    CREATE OR REPLACE FUNCTION tuvi.end_waiting_readings() RETURNS integer
    LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        WITH due AS (
            SELECT r.id, r.profile_id IS NOT NULL AND NOT {enabled} AS off
            FROM tuvi.readings r CROSS JOIN tuvi.ai_settings s
            WHERE r.state IN {active} AND (
                (r.profile_id IS NOT NULL AND NOT {enabled})
                OR (r.created_at < clock_timestamp() - {patience}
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
HALF_AN_HOUR = "interval '30 minutes'"
BY_KIND = "CASE WHEN r.batch THEN interval '1 day' ELSE interval '30 minutes' END"

FOR_WORKER = ("report_allowed(uuid,text)", "report_again(uuid,text,text)")


def ending(patience: str) -> None:
    op.execute(ENDING.format(enabled=OF_ITS_KIND, active=ACTIVE, patience=patience))


def tables() -> None:
    # Drawn with the rights of whoever adds the row, who may not draw the code of a payment.
    op.execute("""
        CREATE FUNCTION tuvi.report_code() RETURNS text
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT tuvi.pay_code('TVP')
        $$
    """)
    op.execute("ALTER TABLE tuvi.readings ADD batch boolean NOT NULL DEFAULT false")
    # mark is an HMAC over everything code prints and the list of sections: asked for twice, the
    # same content is the same report.
    op.execute(f"""
        CREATE TABLE tuvi.reports (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            profile_id uuid NOT NULL REFERENCES tuvi.profiles(id) ON DELETE CASCADE,
            code text NOT NULL UNIQUE DEFAULT tuvi.report_code() CHECK (code ~ '^TVP{CODE}$'),
            mark text NOT NULL CHECK (mark ~ '^[a-f0-9]{{64}}$'),
            year smallint NOT NULL CHECK (year BETWEEN 1900 AND 2100),
            template text NOT NULL CHECK (template ~ '^[a-z0-9.-]{{2,60}}$'),
            encrypted_content bytea NOT NULL,
            state text NOT NULL DEFAULT 'writing' CHECK (state IN
                ('writing','building','ready','expired','failed','canceled')),
            -- section: one of them could not be written. build: the file could not be made.
            -- damaged: the file is not what was made. replaced: a newer one took its place.
            reason text CHECK (reason IN
                ('section','build','damaged','source_revoked','consent','returned','replaced')),
            attempt smallint NOT NULL DEFAULT 0 CHECK (attempt >= 0),
            lease_token uuid,
            lease_until timestamptz,
            -- When a worker should look again.
            next_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            -- When somebody last asked for it. Lateness counts from here.
            began_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            finished_at timestamptz,
            CHECK ((finished_at IS NULL) = (state IN {OPEN_JOBS})),
            CHECK ((state = 'building') = (lease_token IS NOT NULL)),
            CHECK ((lease_token IS NULL) = (lease_until IS NULL)),
            CHECK (reason IS NOT NULL OR state NOT IN ('failed','canceled')),
            CHECK (reason IS NULL OR state IN ('failed','canceled','expired'))
        )
    """)
    op.execute("CREATE INDEX ON tuvi.reports(owner_id, created_at DESC)")
    op.execute(f"CREATE INDEX ON tuvi.reports(next_at) WHERE state IN {OPEN_JOBS}")
    op.execute("""
        CREATE UNIQUE INDEX reports_one_of_a_kind ON tuvi.reports(profile_id, mark)
        WHERE state <> 'canceled'
    """)
    # Sections with an article. What the others are left out for is in the content.
    op.execute("""
        CREATE TABLE tuvi.report_parts (
            report_id uuid NOT NULL REFERENCES tuvi.reports(id) ON DELETE CASCADE,
            section text NOT NULL CHECK (section ~ '^[a-z_]{3,20}$'),
            place smallint NOT NULL CHECK (place BETWEEN 1 AND 40),
            reading_id uuid NOT NULL REFERENCES tuvi.readings(id) ON DELETE CASCADE,
            tries smallint NOT NULL DEFAULT 1 CHECK (tries BETWEEN 1 AND 20),
            PRIMARY KEY (report_id, section),
            UNIQUE (report_id, place)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.report_parts(reading_id)")
    # Base64 in an encrypted text: the database has no right to encrypt bytes, and giving it one
    # takes an administrator. units: every statement of a book that is printed, as a JSON list.
    op.execute("""
        CREATE TABLE tuvi.report_files (
            report_id uuid PRIMARY KEY REFERENCES tuvi.reports(id) ON DELETE CASCADE,
            encrypted_file bytea NOT NULL CHECK (octet_length(encrypted_file) <= 3145728),
            encrypted_units bytea NOT NULL,
            sha256 bytea NOT NULL CHECK (octet_length(sha256) = 32),
            bytes integer NOT NULL CHECK (bytes BETWEEN 1 AND 2097152),
            pages smallint NOT NULL CHECK (pages BETWEEN 1 AND 400),
            built_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            expires_at timestamptz NOT NULL DEFAULT clock_timestamp() + interval '30 days'
        )
    """)
    op.execute("CREATE INDEX ON tuvi.report_files(expires_at)")
    # held: the report is not there yet. The address is encrypted with a key that only the worker of
    # mail has, and goes as soon as the mail is dealt with.
    op.execute(f"""
        CREATE TABLE tuvi.mails (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            report_id uuid NOT NULL REFERENCES tuvi.reports(id) ON DELETE CASCADE,
            kind text NOT NULL DEFAULT 'report_ready' CHECK (kind IN ('report_ready')),
            encrypted_to bytea,
            state text NOT NULL DEFAULT 'held' CHECK (state IN
                ('held','queued','sending','sent','failed','canceled')),
            -- rejected: the mail server will not have it. unavailable: it never answered.
            -- gone: there is nothing to tell any more. restored: left from before a restore.
            why text CHECK (why IN ('rejected','unavailable','gone','restored')),
            attempt smallint NOT NULL DEFAULT 0 CHECK (attempt >= 0),
            lease_token uuid,
            lease_until timestamptz,
            next_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            finished_at timestamptz,
            CHECK ((finished_at IS NULL) = (state IN {UNSENT})),
            CHECK ((encrypted_to IS NOT NULL) = (state IN {UNSENT})),
            CHECK ((state = 'sending') = (lease_token IS NOT NULL)),
            CHECK ((lease_token IS NULL) = (lease_until IS NULL)),
            CHECK ((why IS NOT NULL) = (state IN ('failed','canceled')))
        )
    """)
    op.execute("CREATE INDEX ON tuvi.mails(report_id, created_at DESC)")
    op.execute("CREATE INDEX ON tuvi.mails(next_at) WHERE state IN ('queued','sending')")
    op.execute(
        f"CREATE UNIQUE INDEX mails_one_unsent ON tuvi.mails(report_id) WHERE state IN {UNSENT}"
    )


def rules() -> None:
    # Why a report may not be built, sent or handed over, or nothing. The API and both workers ask
    # this same question. A section is open as in _OPEN of src/adapters/shop.py.
    op.execute("""
        CREATE FUNCTION tuvi.report_allowed(target uuid, notice text) RETURNS text
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT CASE
                WHEN b.id IS NULL OR NOT EXISTS (SELECT FROM tuvi.profiles p
                    WHERE p.id = b.profile_id AND p.deleted_at IS NULL) THEN 'deleted'
                WHEN NOT coalesce((SELECT c.granted FROM tuvi.profile_consents c
                    WHERE c.owner_id = b.owner_id AND c.purpose = 'ai_processing'
                        AND c.notice_version = notice
                    ORDER BY c.id DESC LIMIT 1), false) THEN 'consent'
                WHEN NOT EXISTS (SELECT FROM tuvi.grants g JOIN tuvi.orders o ON o.id = g.order_id
                    WHERE g.profile_id = b.profile_id AND g.section IS NOT NULL
                        AND g.returned_at IS NULL AND o.product = 'tron_la_so')
                    OR EXISTS (SELECT FROM tuvi.report_parts t WHERE t.report_id = b.id
                        AND NOT EXISTS (SELECT FROM tuvi.grants g
                            WHERE g.profile_id = b.profile_id AND g.section = t.section
                                AND g.returned_at IS NULL)
                        AND (EXISTS (SELECT FROM tuvi.grants g
                                WHERE g.profile_id = b.profile_id AND g.section = t.section)
                            OR NOT EXISTS (SELECT FROM tuvi.readings r
                                WHERE r.profile_id = b.profile_id AND r.thread_id IS NULL
                                    AND r.palace = t.section AND r.state = 'ready')))
                THEN 'returned'
            END FROM (SELECT target AS id) asked LEFT JOIN tuvi.reports b ON b.id = asked.id
        $$
    """)
    # Another try at a section that ended without an article: the one somebody asked for meanwhile,
    # or a copy of the last. False when nothing can be asked for now. The worker of reports opens no
    # profile, so it cannot put a pack together, and has no other way to start a job.
    op.execute(f"""
        CREATE FUNCTION tuvi.report_again(target uuid, part text, notice text) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE last tuvi.readings; other uuid;
        BEGIN
            PERFORM pg_advisory_xact_lock(71007);
            PERFORM FROM tuvi.reports WHERE id = target AND state IN {OPEN_JOBS} FOR UPDATE;
            IF NOT FOUND OR tuvi.report_allowed(target, notice) IS NOT NULL THEN
                RETURN false;
            END IF;
            SELECT r.* INTO last FROM tuvi.report_parts t JOIN tuvi.readings r ON r.id = t.reading_id
            WHERE t.report_id = target AND t.section = part;
            IF NOT FOUND THEN RETURN false; END IF;
            IF last.finished_at IS NULL OR last.state = 'ready' THEN RETURN true; END IF;
            SELECT r.id INTO other FROM tuvi.readings r
            WHERE r.profile_id = last.profile_id AND r.thread_id IS NULL AND r.palace = last.palace
                AND (r.state = 'ready' OR r.state IN {ACTIVE})
            ORDER BY r.state = 'ready' DESC, r.created_at DESC LIMIT 1;
            IF NOT FOUND THEN
                IF NOT (SELECT reading_enabled FROM tuvi.ai_settings) THEN RETURN false; END IF;
                -- Nothing is reserved. The worker of readings looks at the budget before each call.
                INSERT INTO tuvi.readings(owner_id, profile_id, request_key, palace, fingerprint,
                    knowledge_version, model, reader, simulated, prompt, max_tokens,
                    timeout_seconds, encrypted_pack, reserved, batch)
                VALUES (last.owner_id, last.profile_id, gen_random_uuid(), last.palace,
                    last.fingerprint, last.knowledge_version, last.model, last.reader,
                    last.simulated, last.prompt, last.max_tokens, last.timeout_seconds,
                    last.encrypted_pack, 0, true)
                RETURNING id INTO other;
            END IF;
            UPDATE tuvi.report_parts SET reading_id = other, tries = tries + 1
            WHERE report_id = target AND section = part;
            RETURN true;
        END;
        $$
    """)


def restoring(mail: bool) -> None:
    """A mail that waited when the backup was made has gone out since. One for a report that was not
    there yet may have too, but so has its file, and it will be built again."""
    unsent = """
            UPDATE tuvi.mails SET state = 'canceled', why = 'restored', encrypted_to = NULL,
                lease_token = NULL, lease_until = NULL, finished_at = clock_timestamp()
            WHERE state IN ('queued','sending');
    """
    op.execute(f"""
        CREATE OR REPLACE FUNCTION tuvi.close_restore()
        RETURNS TABLE (reapplied bigint, staff_revoked bigint)
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            UPDATE tuvi.kb_channel SET release_id = NULL, revision = revision + 1,
                changed_at = clock_timestamp();
            UPDATE tuvi.ai_settings SET reading_enabled = false, chat_enabled = false,
                revision = revision + 1, changed_at = clock_timestamp();
            UPDATE tuvi.shop_settings SET mode = 'paused', revision = revision + 1,
                changed_at = clock_timestamp() WHERE mode = 'open';
            {unsent if mail else ""}
            PERFORM tuvi.end_waiting_readings();
            DELETE FROM tuvi.threads t WHERE EXISTS (
                SELECT FROM pg_temp.deletion_journal j WHERE j.id = t.id);
            -- No list says which drafts were deleted after the backup.
            DELETE FROM tuvi.ticket_shares WHERE profile_id IS NULL;
            RETURN QUERY SELECT * FROM tuvi.close_restore_accounts();
        END;
        $$
    """)


def rights() -> None:
    for signature in FOR_WORKER:
        op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_worker")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.report_allowed(uuid,text) TO tuvi_api")
    op.execute("REVOKE ALL ON FUNCTION tuvi.report_code() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuvi.report_code() TO tuvi_api")
    op.execute("""
        GRANT SELECT ON tuvi.reports, tuvi.report_parts, tuvi.report_files, tuvi.mails
        TO tuvi_api, tuvi_worker, tuvi_backup
    """)
    op.execute("GRANT INSERT(batch) ON tuvi.readings TO tuvi_api")
    # The API asks for a report, asks again and takes one back. Only the worker can make a file, so
    # only the worker can make a report ready.
    op.execute("""
        GRANT INSERT(owner_id,profile_id,mark,year,template,encrypted_content),
            UPDATE(state,reason,attempt,lease_token,lease_until,next_at,began_at,finished_at)
            ON tuvi.reports TO tuvi_api
    """)
    op.execute("""
        GRANT INSERT(report_id,section,place,reading_id), UPDATE(reading_id,tries)
            ON tuvi.report_parts TO tuvi_api
    """)
    op.execute("GRANT DELETE ON tuvi.report_files TO tuvi_api")
    op.execute("""
        GRANT INSERT(owner_id,report_id,kind,encrypted_to,state),
            UPDATE(state,why,encrypted_to,lease_token,lease_until,finished_at)
            ON tuvi.mails TO tuvi_api
    """)
    op.execute("""
        GRANT UPDATE(state,reason,attempt,lease_token,lease_until,next_at,finished_at)
            ON tuvi.reports TO tuvi_worker
    """)
    op.execute("""
        GRANT INSERT(report_id,encrypted_file,encrypted_units,sha256,bytes,pages), DELETE
            ON tuvi.report_files TO tuvi_worker
    """)
    op.execute("""
        GRANT UPDATE(state,why,attempt,encrypted_to,lease_token,lease_until,next_at,finished_at)
            ON tuvi.mails TO tuvi_worker
    """)


def upgrade() -> None:
    tables()
    rules()
    ending(BY_KIND)
    restoring(mail=True)
    rights()


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.reports IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.reports)
            THEN RAISE EXCEPTION 'Refusing to drop reports people were given';
            END IF;
        END;
        $$
    """)
    restoring(mail=False)
    ending(HALF_AN_HOUR)
    for signature in FOR_WORKER:
        op.execute(f"DROP FUNCTION tuvi.{signature}")
    op.execute("DROP TABLE tuvi.mails, tuvi.report_files, tuvi.report_parts, tuvi.reports")
    op.execute("DROP FUNCTION tuvi.report_code()")
    op.execute("ALTER TABLE tuvi.readings DROP batch")
