"""S10 reports: also for a chart whose sections were bought one by one.

Which sections a chart can have depends on the books, so whether all of them are open is for the API
to say when somebody asks for a report. Afterwards the database only looks whether the sections in
that report are still open and something is still paid for. That no longer asks for one product.
"""

from alembic import op

revision = "0016_report_rights"
down_revision = "0015_reports"

ANY_SECTION = """NOT EXISTS (SELECT FROM tuvi.grants g
                    WHERE g.profile_id = b.profile_id AND g.section IS NOT NULL
                        AND g.returned_at IS NULL)"""
BOUGHT_WHOLE = """NOT EXISTS (SELECT FROM tuvi.grants g JOIN tuvi.orders o ON o.id = g.order_id
                    WHERE g.profile_id = b.profile_id AND g.section IS NOT NULL
                        AND g.returned_at IS NULL AND o.product = 'tron_la_so')"""


def allowed(nothing_paid: str) -> None:
    """Keeps the rights that 0015 gave. A section is open as in _OPEN of src/adapters/shop.py."""
    op.execute(f"""
        CREATE OR REPLACE FUNCTION tuvi.report_allowed(target uuid, notice text) RETURNS text
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT CASE
                WHEN b.id IS NULL OR NOT EXISTS (SELECT FROM tuvi.profiles p
                    WHERE p.id = b.profile_id AND p.deleted_at IS NULL) THEN 'deleted'
                WHEN NOT coalesce((SELECT c.granted FROM tuvi.profile_consents c
                    WHERE c.owner_id = b.owner_id AND c.purpose = 'ai_processing'
                        AND c.notice_version = notice
                    ORDER BY c.id DESC LIMIT 1), false) THEN 'consent'
                WHEN {nothing_paid}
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


def upgrade() -> None:
    allowed(ANY_SECTION)


def downgrade() -> None:
    allowed(BOUGHT_WHOLE)
