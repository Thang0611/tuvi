"""S13: a 30-day card for one chart, and codes that give xu.

A card is a pack of questions with an end and a number for each day. So it is bought, returned and
refunded by the functions that are there, and only knows by itself when it is over.
"""

from alembic import op

revision = "0019_cards"
down_revision = "0018_circles"

MONEY = "PERFORM pg_advisory_xact_lock(71014)"
RETURNED = "(t.returned OR coalesce(r.state IN ('needs_review','canceled'), false))"
CARD_NOW = "g.profile_id = o.profile_id AND g.returned_at IS NULL AND g.ends_at > clock_timestamp()"


def deliver(card: bool) -> None:
    op.execute(f"""
        CREATE OR REPLACE FUNCTION tuvi.deliver_order(target uuid) RETURNS boolean
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        DECLARE o tuvi.orders;
        BEGIN
            SELECT * INTO STRICT o FROM tuvi.orders WHERE id = target;
            IF cardinality(o.sections) > 0 {"OR o.card_days IS NOT NULL" if card else ""} THEN
                PERFORM FROM tuvi.profiles WHERE id = o.profile_id AND deleted_at IS NULL FOR SHARE;
                IF NOT FOUND OR EXISTS (
                    SELECT FROM tuvi.grants g WHERE g.profile_id = o.profile_id
                        AND g.section = ANY(o.sections) AND g.returned_at IS NULL)
                THEN RETURN false; END IF;
            END IF;
            {
        f'''-- One card at a time: days that overlap would be paid for twice.
            IF o.card_days IS NOT NULL AND EXISTS (SELECT FROM tuvi.grants g WHERE {CARD_NOW})
            THEN RETURN false; END IF;'''
        if card
        else ""
    }
            INSERT INTO tuvi.grants(order_id, owner_id, profile_id, section, xu)
            SELECT o.id, o.owner_id, o.profile_id, s, o.unit_xu FROM unnest(o.sections) AS s;
            IF o.questions > 0 THEN
                INSERT INTO tuvi.grants(order_id, owner_id, profile_id, questions, xu
                    {", per_day, ends_at" if card else ""})
                VALUES (o.id, o.owner_id, o.profile_id, o.questions,
                    CASE WHEN cardinality(o.sections) = 0 THEN o.total_xu ELSE 0 END
                    {
        ''', CASE WHEN o.card_days IS NOT NULL THEN o.questions / o.card_days END,
                    clock_timestamp() + make_interval(days => o.card_days)'''
        if card
        else ""
    });
            END IF;
            IF o.tops_up > 0 THEN
                INSERT INTO tuvi.xu_entries(owner_id, kind, ref, amount)
                VALUES (o.owner_id, 'topped_up', o.id, o.tops_up);
            END IF;
            UPDATE tuvi.orders SET state = 'paid', paid_at = clock_timestamp() WHERE id = o.id;
            RETURN true;
        END;
        $$
    """)


def left(card: bool) -> None:
    """In all. What a card still gives today is for questions_today()."""
    over = "AND (g.ends_at IS NULL OR g.ends_at > clock_timestamp())" if card else ""
    op.execute(f"""
        CREATE OR REPLACE FUNCTION tuvi.questions_left(target uuid) RETURNS integer
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT CASE WHEN g.returned_at IS NULL {over} THEN g.questions - (
                SELECT count(*) FROM tuvi.turns t LEFT JOIN tuvi.readings r ON r.id = t.reading_id
                WHERE t.grant_id = g.id AND NOT {RETURNED})::integer ELSE 0 END
            FROM tuvi.grants g WHERE g.id = target AND g.questions IS NOT NULL
        $$
    """)


def cancel_refund(card: bool) -> None:
    """The same as in 0014, and a card comes back only while no other card of its chart runs."""
    bought = f"""
            IF EXISTS (SELECT FROM tuvi.grants o JOIN tuvi.grants g ON {CARD_NOW}
                WHERE o.refund_id = r.id AND o.ends_at > clock_timestamp())
            THEN RETURN 'ALREADY_OPEN'; END IF;
    """
    op.execute(f"""
        CREATE OR REPLACE FUNCTION tuvi.cancel_refund(target uuid) RETURNS text
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE r tuvi.refunds; person uuid;
        BEGIN
            {MONEY};
            SELECT * INTO r FROM tuvi.refunds WHERE id = target FOR UPDATE;
            IF NOT FOUND THEN RETURN 'NOT_FOUND'; END IF;
            IF r.state <> 'waiting' THEN RETURN 'ALREADY_SETTLED'; END IF;
            -- Somebody may have bought the same section again meanwhile.
            IF EXISTS (SELECT FROM tuvi.grants g JOIN tuvi.grants now
                ON now.profile_id = g.profile_id AND now.section = g.section
                    AND now.returned_at IS NULL WHERE g.refund_id = r.id)
            THEN RETURN 'ALREADY_OPEN'; END IF;
            {bought if card else ""}
            UPDATE tuvi.grants SET returned_at = NULL, refund_id = NULL WHERE refund_id = r.id;
            UPDATE tuvi.refunds SET state = 'canceled', finished_at = clock_timestamp()
            WHERE id = r.id;
            UPDATE tuvi.transfers SET state = r.before WHERE id = r.transfer_id;
            IF r.xu > 0 THEN
                SELECT owner_id INTO STRICT person FROM tuvi.xu_entries
                WHERE kind = 'taken_back' AND ref = r.id;
                INSERT INTO tuvi.xu_entries(owner_id, kind, ref, amount)
                VALUES (person, 'restored', r.id, r.xu);
            END IF;
            RETURN NULL;
        END;
        $$
    """)


def names_of_products(pattern: str) -> None:
    op.execute("ALTER TABLE tuvi.prices DROP CONSTRAINT prices_product_check")
    op.execute(f"""
        ALTER TABLE tuvi.prices ADD CONSTRAINT prices_product_check CHECK (product ~ '{pattern}')
    """)


def kinds(*more: str) -> None:
    op.execute("ALTER TABLE tuvi.xu_entries DROP CONSTRAINT xu_entries_kind_check")
    names = ["topped_up", "spent", "returned", "converted", "taken_back", "restored", *more]
    op.execute(f"""
        ALTER TABLE tuvi.xu_entries ADD CONSTRAINT xu_entries_kind_check
        CHECK (kind IN ({", ".join(f"'{name}'" for name in names)}))
    """)


def upgrade() -> None:
    op.execute("""
        ALTER TABLE tuvi.orders ADD COLUMN card_days integer CHECK (card_days BETWEEN 1 AND 366),
            ADD CONSTRAINT orders_card CHECK (card_days IS NULL
                OR (cardinality(sections) = 0 AND tops_up = 0 AND questions % card_days = 0
                    AND questions > 0))
    """)
    # Begins when it is granted, and that moment belongs to it. The end does not.
    op.execute("""
        ALTER TABLE tuvi.grants ADD COLUMN per_day integer CHECK (per_day > 0),
            ADD COLUMN ends_at timestamptz,
            ADD CONSTRAINT grants_card CHECK ((per_day IS NULL) = (ends_at IS NULL)
                AND (per_day IS NULL OR (questions IS NOT NULL AND ends_at > granted_at)))
    """)
    op.execute("GRANT INSERT(card_days) ON tuvi.orders TO tuvi_api")
    deliver(card=True)
    left(card=True)
    cancel_refund(card=True)
    # A day is a day in Vietnam, and an answer that failed gives its question back to the day it
    # was asked on.
    op.execute(f"""
        CREATE FUNCTION tuvi.questions_today(target uuid) RETURNS integer
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT CASE WHEN g.per_day IS NULL THEN tuvi.questions_left(g.id)
                ELSE least(tuvi.questions_left(g.id), greatest(0, g.per_day - (
                SELECT count(*) FROM tuvi.turns t LEFT JOIN tuvi.readings r ON r.id = t.reading_id
                WHERE t.grant_id = g.id AND NOT {RETURNED}
                    AND t.at >= date_trunc('day', now() AT TIME ZONE 'Asia/Ho_Chi_Minh')
                        AT TIME ZONE 'Asia/Ho_Chi_Minh')::integer)) END
            FROM tuvi.grants g WHERE g.id = target AND g.questions IS NOT NULL
        $$
    """)
    names_of_products("^[a-z0-9_]{3,20}$")
    op.execute("INSERT INTO tuvi.prices(product, xu) VALUES ('the_30_ngay', 49)")

    kinds("gifted")
    op.execute("""
        CREATE TABLE tuvi.vouchers (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            code text NOT NULL UNIQUE CHECK (code ~ '^[A-Z0-9]{6,20}$'),
            campaign text NOT NULL CHECK (length(campaign) BETWEEN 1 AND 60),
            xu integer NOT NULL CHECK (xu BETWEEN 1 AND 1000),
            uses integer NOT NULL CHECK (uses BETWEEN 1 AND 10000),
            starts_at timestamptz NOT NULL,
            ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
            made_by uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            made_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            closed_at timestamptz
        )
    """)
    op.execute("""
        CREATE TABLE tuvi.voucher_uses (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            voucher_id uuid NOT NULL REFERENCES tuvi.vouchers(id) ON DELETE RESTRICT,
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            at timestamptz NOT NULL DEFAULT clock_timestamp(),
            UNIQUE (voucher_id, owner_id)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.voucher_uses(owner_id)")
    op.execute(f"""
        CREATE FUNCTION tuvi.redeem_voucher(given text, person uuid)
        RETURNS TABLE (xu integer, refused text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE v tuvi.vouchers; made uuid;
        BEGIN
            {MONEY};
            SELECT * INTO v FROM tuvi.vouchers WHERE code = given FOR UPDATE;
            refused := CASE WHEN NOT FOUND THEN 'VOUCHER_UNKNOWN'
                -- A restored copy is paused, and it may have forgotten who used a code.
                WHEN (SELECT mode FROM tuvi.shop_settings) <> 'open' THEN 'SHOP_CLOSED'
                WHEN EXISTS (SELECT FROM tuvi.voucher_uses u
                    WHERE u.voucher_id = v.id AND u.owner_id = person) THEN 'VOUCHER_USED'
                WHEN v.closed_at IS NOT NULL OR v.ends_at <= clock_timestamp()
                    THEN 'VOUCHER_EXPIRED'
                WHEN v.starts_at > clock_timestamp() THEN 'VOUCHER_EARLY'
                WHEN (SELECT count(*) FROM tuvi.voucher_uses u WHERE u.voucher_id = v.id) >= v.uses
                    THEN 'VOUCHER_GONE' END;
            IF refused IS NULL THEN
                INSERT INTO tuvi.voucher_uses(voucher_id, owner_id) VALUES (v.id, person)
                RETURNING id INTO made;
                INSERT INTO tuvi.xu_entries(owner_id, kind, ref, amount)
                VALUES (person, 'gifted', made, v.xu);
                xu := v.xu;
            END IF;
            RETURN NEXT;
        END;
        $$
    """)
    for signature in ("questions_today(uuid)", "redeem_voucher(text,uuid)"):
        op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_api")
    op.execute("GRANT SELECT ON tuvi.vouchers, tuvi.voucher_uses TO tuvi_api, tuvi_backup")
    op.execute("""
        GRANT INSERT(code, campaign, xu, uses, starts_at, ends_at, made_by), UPDATE(closed_at)
        ON tuvi.vouchers TO tuvi_api
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.orders, tuvi.voucher_uses IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.orders WHERE card_days IS NOT NULL AND state <> 'quoted')
                OR EXISTS (SELECT FROM tuvi.voucher_uses)
            THEN RAISE EXCEPTION 'Refusing to drop cards that were sold or xu that was given';
            END IF;
        END;
        $$
    """)
    op.execute("DELETE FROM tuvi.orders WHERE card_days IS NOT NULL")
    op.execute("DROP FUNCTION tuvi.redeem_voucher(text,uuid)")
    op.execute("DROP FUNCTION tuvi.questions_today(uuid)")
    op.execute("DROP TABLE tuvi.voucher_uses, tuvi.vouchers")
    kinds()
    deliver(card=False)
    left(card=False)
    cancel_refund(card=False)
    op.execute("ALTER TABLE tuvi.grants DROP COLUMN per_day, DROP COLUMN ends_at")
    op.execute("ALTER TABLE tuvi.orders DROP COLUMN card_days")
    op.execute("ALTER TABLE tuvi.prices DISABLE TRIGGER written_once")
    op.execute("DELETE FROM tuvi.prices WHERE product = 'the_30_ngay'")
    op.execute("ALTER TABLE tuvi.prices ENABLE TRIGGER written_once")
    names_of_products("^[a-z_]{3,20}$")
