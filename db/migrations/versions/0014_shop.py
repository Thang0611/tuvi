"""S09 shop: prices, orders, what an order opens, the xu ledger, bank transfers and refunds.

Nothing here can be written by the API or a worker directly, except a quote and the switch. Money
moves through the functions below, one at a time, so the API and the reconciling worker follow the
same rules and no member of staff can touch a balance.
"""

from alembic import op

revision = "0014_shop"
down_revision = "0013_threads"

# One at a time. There are few payments, and two that meet would otherwise need five row locks.
MONEY = "PERFORM pg_advisory_xact_lock(71014)"
# The same letters as the code of a ticket: the ones people do not mix up.
CODE = "[2-9A-HJ-NP-Z]{8}"
SECTION = "'^[a-z_]{3,20}$'"
# A reading that took nothing from its reader.
RETURNED = "(t.returned OR coalesce(r.state IN ('needs_review','canceled'), false))"

TABLES = (
    "shop_settings",
    "prices",
    "orders",
    "grants",
    "transfers",
    "refunds",
    "xu_entries",
)


def tables() -> None:
    # off: nothing is sold and nothing needs paying for. paused: what was bought still works, but no
    # new order is taken. Payments for old ones are booked in all three.
    op.execute("""
        CREATE TABLE tuvi.shop_settings (
            id boolean PRIMARY KEY DEFAULT true CHECK (id),
            mode text NOT NULL DEFAULT 'off' CHECK (mode IN ('off','paused','open')),
            revision integer NOT NULL DEFAULT 1,
            changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            -- When the gateway's own list was last read to its end.
            listed_at timestamptz,
            -- SHA-256 of the key of the shop, from the first time somebody opens it. The worker that
            -- talks to the AI has the same role as the one that books money, but not this key.
            key_mark bytea CHECK (octet_length(key_mark) = 32)
        )
    """)
    op.execute("INSERT INTO tuvi.shop_settings DEFAULT VALUES")
    # One xu is 1,000 dong, so one number is the price in both. A price is never changed: a later
    # one takes over from its day on.
    op.execute(f"""
        CREATE TABLE tuvi.prices (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            product text NOT NULL CHECK (product ~ {SECTION}),
            xu integer NOT NULL CHECK (xu BETWEEN 1 AND 10000),
            starts_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            UNIQUE (product, starts_at)
        )
    """)
    # Chosen from what two other sites asked on 2027-01-01, see D07 in docs/tuvi/decisions.md.
    op.execute("""
        INSERT INTO tuvi.prices(product, xu) VALUES
            ('tron_la_so', 9), ('mot_phan', 15), ('cau_hoi', 20),
            ('nap_nho', 50), ('nap_vua', 100), ('nap_lon', 300)
    """)
    # A quote is an order nobody has confirmed. What it opens and costs is fixed from here on.
    op.execute(f"""
        CREATE TABLE tuvi.orders (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            -- Gone with the profile. What was paid stays.
            profile_id uuid REFERENCES tuvi.profiles(id) ON DELETE SET NULL,
            code text UNIQUE CHECK (code ~ '^TVA{CODE}$'),
            product text NOT NULL,
            product_version integer NOT NULL CHECK (product_version > 0),
            sections text[] NOT NULL DEFAULT '{{}}',
            questions integer NOT NULL DEFAULT 0 CHECK (questions BETWEEN 0 AND 1000),
            tops_up integer NOT NULL DEFAULT 0 CHECK (tops_up BETWEEN 0 AND 100000),
            unit_xu integer NOT NULL CHECK (unit_xu > 0),
            total_xu integer NOT NULL CHECK (total_xu BETWEEN 1 AND 100000),
            pay text NOT NULL CHECK (pay IN ('bank','xu')),
            state text NOT NULL DEFAULT 'quoted'
                CHECK (state IN ('quoted','waiting','paid','canceled')),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            -- Of the quote, and after that of the instruction to pay. Money that comes later still
            -- buys what was ordered.
            expires_at timestamptz NOT NULL,
            paid_at timestamptz,
            CHECK ((state = 'paid') = (paid_at IS NOT NULL)),
            CHECK (state = 'quoted' OR (code IS NOT NULL) = (pay = 'bank')),
            CHECK (cardinality(sections) + questions + tops_up > 0),
            -- Questions that come along belong to the sections in equal parts.
            CHECK (cardinality(sections) = 0 OR questions % cardinality(sections) = 0),
            CHECK (tops_up = 0 OR (pay = 'bank' AND cardinality(sections) + questions = 0))
        )
    """)
    op.execute("CREATE INDEX ON tuvi.orders(owner_id, created_at DESC)")
    op.execute("CREATE INDEX ON tuvi.orders(profile_id)")
    op.execute("CREATE INDEX ON tuvi.orders(created_at) WHERE state = 'quoted'")
    # Money in and out of the bank account. The gateway tells the same one twice, with two numbers
    # of its own. What the bank wrote holds the name of whoever paid, so it is encrypted.
    op.execute("""
        CREATE TABLE tuvi.transfers (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            webhook_id bigint UNIQUE,
            api_id uuid UNIQUE,
            direction text NOT NULL CHECK (direction IN ('in','out')),
            amount bigint NOT NULL CHECK (amount > 0),
            reference text NOT NULL,
            booked_at timestamptz NOT NULL,
            encrypted_content bytea NOT NULL,
            order_id uuid REFERENCES tuvi.orders(id) ON DELETE RESTRICT,
            state text NOT NULL CHECK (state IN
                ('unknown','paid','converted','refunding','refunded','out','ignored')),
            why text CHECK (why IN ('on_time','late','short','over','second','conflict','tiny','twin')),
            received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK (webhook_id IS NOT NULL OR api_id IS NOT NULL),
            CHECK (direction = 'out' OR state <> 'out'),
            CHECK (state NOT IN ('paid','converted') OR order_id IS NOT NULL)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.transfers(booked_at DESC)")
    op.execute("CREATE INDEX ON tuvi.transfers(order_id)")
    op.execute("CREATE INDEX ON tuvi.transfers(state, received_at) WHERE state = 'unknown'")
    # Real money going back for one transfer. Done only when it was seen leaving the account.
    op.execute(f"""
        CREATE TABLE tuvi.refunds (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            code text NOT NULL UNIQUE CHECK (code ~ '^TVR{CODE}$'),
            transfer_id uuid NOT NULL REFERENCES tuvi.transfers(id) ON DELETE RESTRICT,
            amount bigint NOT NULL CHECK (amount > 0),
            xu integer NOT NULL DEFAULT 0 CHECK (xu >= 0),
            before text NOT NULL CHECK (before IN ('unknown','ignored','paid','converted')),
            asked_by uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            state text NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting','done','canceled')),
            out_id uuid UNIQUE REFERENCES tuvi.transfers(id) ON DELETE RESTRICT,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            finished_at timestamptz,
            CHECK ((state = 'done') = (out_id IS NOT NULL)),
            CHECK ((state = 'waiting') = (finished_at IS NULL))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX refunds_one_open ON tuvi.refunds(transfer_id) WHERE state <> 'canceled'
    """)
    # What somebody may read or ask. A section stays open for good. Questions are counted in turns.
    op.execute(f"""
        CREATE TABLE tuvi.grants (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            order_id uuid NOT NULL REFERENCES tuvi.orders(id) ON DELETE RESTRICT,
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            profile_id uuid REFERENCES tuvi.profiles(id) ON DELETE SET NULL,
            section text CHECK (section ~ {SECTION}),
            questions integer CHECK (questions > 0),
            -- What comes back when nothing was delivered. 0 for what came along for free.
            xu integer NOT NULL CHECK (xu >= 0),
            granted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            returned_at timestamptz,
            refund_id uuid REFERENCES tuvi.refunds(id) ON DELETE RESTRICT,
            CHECK ((section IS NULL) <> (questions IS NULL)),
            CHECK (refund_id IS NULL OR returned_at IS NOT NULL)
        )
    """)
    op.execute("CREATE INDEX ON tuvi.grants(order_id)")
    op.execute("CREATE INDEX ON tuvi.grants(owner_id)")
    op.execute("""
        CREATE UNIQUE INDEX grants_one_open ON tuvi.grants(profile_id, section)
        WHERE returned_at IS NULL AND section IS NOT NULL
    """)
    # Each thing moves xu once: ref is the order, the grant, the transfer or the refund behind it.
    op.execute("""
        CREATE TABLE tuvi.xu_entries (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES tuvi.accounts(id) ON DELETE RESTRICT,
            kind text NOT NULL CHECK (kind IN
                ('topped_up','spent','returned','converted','taken_back','restored')),
            ref uuid NOT NULL,
            amount integer NOT NULL,
            at timestamptz NOT NULL DEFAULT clock_timestamp(),
            UNIQUE (kind, ref),
            CHECK (amount <> 0 AND (amount < 0) = (kind IN ('spent','taken_back')))
        )
    """)
    op.execute("CREATE INDEX ON tuvi.xu_entries(owner_id, id DESC)")
    op.execute("""
        ALTER TABLE tuvi.turns ADD grant_id uuid REFERENCES tuvi.grants(id) ON DELETE RESTRICT
    """)
    op.execute("CREATE INDEX ON tuvi.turns(grant_id) WHERE grant_id IS NOT NULL")


def rules() -> None:
    op.execute("""
        CREATE FUNCTION tuvi.written_once() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            RAISE EXCEPTION 'The ledger and the prices are only ever added to';
        END;
        $$
    """)
    for table in ("xu_entries", "prices"):
        op.execute(f"""
            CREATE TRIGGER written_once BEFORE UPDATE OR DELETE ON tuvi.{table}
            FOR EACH STATEMENT EXECUTE FUNCTION tuvi.written_once()
        """)
    op.execute("""
        CREATE FUNCTION tuvi.xu_balance(person uuid) RETURNS integer
        LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
            SELECT coalesce(sum(amount), 0)::integer FROM tuvi.xu_entries WHERE owner_id = person
        $$
    """)
    # The functions below look first. This is for the one that forgets.
    op.execute("""
        CREATE FUNCTION tuvi.never_below_zero() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            IF tuvi.xu_balance(NEW.owner_id) < 0 THEN
                RAISE EXCEPTION 'Nobody can spend xu they do not have';
            END IF;
            RETURN NULL;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER never_below_zero AFTER INSERT ON tuvi.xu_entries
        FOR EACH ROW WHEN (NEW.amount < 0) EXECUTE FUNCTION tuvi.never_below_zero()
    """)


def buying() -> None:
    # Codes are drawn here, so nobody can choose one.
    op.execute("""
        CREATE FUNCTION tuvi.pay_code(prefix text) RETURNS text
        LANGUAGE sql VOLATILE SET search_path = pg_catalog, pg_temp AS $$
            SELECT prefix || string_agg(
                substr('23456789ABCDEFGHJKLMNPQRSTUVWXYZ', get_byte(bytes, i) % 32 + 1, 1), '')
            FROM (SELECT uuid_send(gen_random_uuid()) AS bytes) drawn,
                -- The bytes of a random uuid that are random in every bit.
                unnest(ARRAY[0,1,2,3,4,5,10,11]) AS i
        $$
    """)
    # False when something in the order was opened by another one, or its profile is gone.
    op.execute("""
        CREATE FUNCTION tuvi.deliver_order(target uuid) RETURNS boolean
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        DECLARE o tuvi.orders;
        BEGIN
            SELECT * INTO STRICT o FROM tuvi.orders WHERE id = target;
            IF cardinality(o.sections) > 0 THEN
                PERFORM FROM tuvi.profiles WHERE id = o.profile_id AND deleted_at IS NULL FOR SHARE;
                IF NOT FOUND OR EXISTS (
                    SELECT FROM tuvi.grants g WHERE g.profile_id = o.profile_id
                        AND g.section = ANY(o.sections) AND g.returned_at IS NULL)
                THEN RETURN false; END IF;
            END IF;
            INSERT INTO tuvi.grants(order_id, owner_id, profile_id, section, xu)
            SELECT o.id, o.owner_id, o.profile_id, s, o.unit_xu FROM unnest(o.sections) AS s;
            IF o.questions > 0 THEN
                INSERT INTO tuvi.grants(order_id, owner_id, profile_id, questions, xu)
                VALUES (o.id, o.owner_id, o.profile_id, o.questions,
                    CASE WHEN cardinality(o.sections) = 0 THEN o.total_xu ELSE 0 END);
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
    # Answers with the order, or with why not. Confirming twice, or the same thing from a second
    # tab, gives the order that is there.
    op.execute(f"""
        CREATE FUNCTION tuvi.confirm_order(target uuid, person uuid)
        RETURNS TABLE (order_id uuid, refused text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE o tuvi.orders; twin uuid;
        BEGIN
            {MONEY};
            SELECT * INTO o FROM tuvi.orders WHERE id = target AND owner_id = person FOR UPDATE;
            IF NOT FOUND THEN RETURN QUERY SELECT NULL::uuid, 'NOT_FOUND'; RETURN; END IF;
            IF o.state <> 'quoted' THEN RETURN QUERY SELECT o.id, NULL::text; RETURN; END IF;
            IF (SELECT mode FROM tuvi.shop_settings) <> 'open' THEN
                RETURN QUERY SELECT NULL::uuid, 'SHOP_CLOSED'; RETURN;
            END IF;
            IF o.expires_at < clock_timestamp() THEN
                RETURN QUERY SELECT NULL::uuid, 'QUOTE_EXPIRED'; RETURN;
            END IF;
            IF o.pay = 'bank' THEN
                SELECT w.id INTO twin FROM tuvi.orders w
                WHERE w.owner_id = person AND w.state = 'waiting' AND w.product = o.product
                    AND w.profile_id IS NOT DISTINCT FROM o.profile_id
                    AND w.sections = o.sections AND w.total_xu = o.total_xu
                    AND w.expires_at > clock_timestamp()
                ORDER BY w.created_at DESC LIMIT 1;
                IF FOUND THEN
                    DELETE FROM tuvi.orders WHERE id = o.id;
                    RETURN QUERY SELECT twin, NULL::text; RETURN;
                END IF;
                IF (SELECT count(*) FROM tuvi.orders w WHERE w.owner_id = person
                    AND w.state = 'waiting' AND w.expires_at > clock_timestamp()) >= 10
                THEN RETURN QUERY SELECT NULL::uuid, 'TOO_MANY_ORDERS'; RETURN; END IF;
                UPDATE tuvi.orders SET state = 'waiting', code = tuvi.pay_code('TVA'),
                    created_at = clock_timestamp(),
                    expires_at = clock_timestamp() + interval '24 hours'
                WHERE id = o.id;
                RETURN QUERY SELECT o.id, NULL::text; RETURN;
            END IF;
            IF tuvi.xu_balance(person) < o.total_xu THEN
                RETURN QUERY SELECT NULL::uuid, 'XU_SHORT'; RETURN;
            END IF;
            IF NOT tuvi.deliver_order(o.id) THEN
                RETURN QUERY SELECT NULL::uuid, 'ALREADY_OPEN'; RETURN;
            END IF;
            INSERT INTO tuvi.xu_entries(owner_id, kind, ref, amount)
            VALUES (person, 'spent', o.id, -o.total_xu);
            RETURN QUERY SELECT o.id, NULL::text;
        END;
        $$
    """)
    op.execute(f"""
        CREATE FUNCTION tuvi.cancel_order(target uuid, person uuid) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            {MONEY};
            UPDATE tuvi.orders SET state = 'canceled'
            WHERE id = target AND owner_id = person AND state = 'waiting';
            RETURN FOUND OR EXISTS (SELECT FROM tuvi.orders
                WHERE id = target AND owner_id = person AND state = 'canceled');
        END;
        $$
    """)
    # Xu for what was never delivered, whenever its owner asks. A section takes its part of the
    # questions that came along with it, so those cannot be used up before everything goes back.
    op.execute(f"""
        CREATE FUNCTION tuvi.return_grant(target uuid, person uuid) RETURNS text
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE g tuvi.grants; along tuvi.grants; part integer;
        BEGIN
            -- The lock of readings first: nothing may be asked for meanwhile.
            PERFORM pg_advisory_xact_lock(71007);
            {MONEY};
            SELECT * INTO g FROM tuvi.grants WHERE id = target AND owner_id = person FOR UPDATE;
            IF NOT FOUND THEN RETURN 'NOT_FOUND'; END IF;
            IF g.refund_id IS NOT NULL THEN RETURN 'DELIVERED'; END IF;
            IF g.returned_at IS NOT NULL THEN RETURN NULL; END IF;
            IF g.xu = 0 OR g.section IS NOT NULL AND g.profile_id IS NULL THEN
                RETURN 'DELIVERED';
            END IF;
            IF EXISTS (SELECT FROM tuvi.readings r WHERE r.profile_id = g.profile_id
                AND r.thread_id IS NULL AND r.palace = g.section
                AND r.state NOT IN ('ready','needs_review','canceled'))
            THEN RETURN 'READING_RUNNING'; END IF;
            IF EXISTS (SELECT FROM tuvi.readings r WHERE r.profile_id = g.profile_id
                    AND r.thread_id IS NULL AND r.palace = g.section AND r.state = 'ready')
                OR g.questions > tuvi.questions_left(g.id)
            THEN RETURN 'DELIVERED'; END IF;
            SELECT * INTO along FROM tuvi.grants a WHERE g.section IS NOT NULL
                AND a.order_id = g.order_id AND a.questions IS NOT NULL AND a.returned_at IS NULL;
            IF FOUND THEN
                SELECT o.questions / cardinality(o.sections) INTO STRICT part
                FROM tuvi.orders o WHERE o.id = g.order_id;
                IF tuvi.questions_left(along.id) < part THEN RETURN 'QUESTIONS_USED'; END IF;
                IF along.questions = part THEN
                    UPDATE tuvi.grants SET returned_at = clock_timestamp() WHERE id = along.id;
                ELSE
                    UPDATE tuvi.grants SET questions = questions - part WHERE id = along.id;
                END IF;
            END IF;
            UPDATE tuvi.grants SET returned_at = clock_timestamp() WHERE id = g.id;
            INSERT INTO tuvi.xu_entries(owner_id, kind, ref, amount)
            VALUES (person, 'returned', g.id, g.xu);
            RETURN NULL;
        END;
        $$
    """)
    op.execute(f"""
        CREATE FUNCTION tuvi.questions_left(target uuid) RETURNS integer
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT CASE WHEN g.returned_at IS NULL THEN g.questions - (
                SELECT count(*) FROM tuvi.turns t LEFT JOIN tuvi.readings r ON r.id = t.reading_id
                WHERE t.grant_id = g.id AND NOT {RETURNED})::integer ELSE 0 END
            FROM tuvi.grants g WHERE g.id = target AND g.questions IS NOT NULL
        $$
    """)
    # Quotes nobody confirmed.
    op.execute("""
        CREATE FUNCTION tuvi.purge_quotes() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            DELETE FROM tuvi.orders
            WHERE state = 'quoted' AND expires_at < clock_timestamp() - interval '1 hour'
        $$
    """)


def banking() -> None:
    # What a transfer with the code of an order does. Money never gets stuck: what cannot buy the
    # order becomes xu of the person who placed it.
    op.execute("""
        CREATE FUNCTION tuvi.settle_in(target uuid, payment text) RETURNS boolean
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        DECLARE t tuvi.transfers; o tuvi.orders; reason text; worth integer;
        BEGIN
            SELECT * INTO STRICT t FROM tuvi.transfers WHERE id = target;
            SELECT * INTO o FROM tuvi.orders WHERE code = payment FOR UPDATE;
            IF NOT FOUND THEN RETURN false; END IF;
            reason := CASE WHEN o.state = 'paid' THEN 'second'
                WHEN t.amount < o.total_xu * 1000::bigint THEN 'short'
                WHEN t.amount > o.total_xu * 1000::bigint THEN 'over' END;
            IF reason IS NULL THEN
                IF tuvi.deliver_order(o.id) THEN
                    UPDATE tuvi.transfers SET state = 'paid', order_id = o.id,
                        why = CASE WHEN o.state = 'waiting' AND t.booked_at <= o.expires_at
                            THEN 'on_time' ELSE 'late' END
                    WHERE id = t.id;
                    RETURN true;
                END IF;
                reason := 'conflict';
            END IF;
            worth := least(t.amount / 1000, 1000000);
            IF worth = 0 THEN
                UPDATE tuvi.transfers SET state = 'ignored', order_id = o.id, why = 'tiny'
                WHERE id = t.id;
                RETURN true;
            END IF;
            INSERT INTO tuvi.xu_entries(owner_id, kind, ref, amount)
            VALUES (o.owner_id, 'converted', t.id, worth);
            UPDATE tuvi.transfers SET state = 'converted', order_id = o.id, why = reason
            WHERE id = t.id;
            RETURN true;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.settle_out(target uuid, payment text) RETURNS boolean
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        DECLARE refund tuvi.refunds;
        BEGIN
            SELECT r.* INTO refund FROM tuvi.refunds r JOIN tuvi.transfers t ON t.id = target
            WHERE r.code = payment AND r.state = 'waiting' AND r.amount = t.amount FOR UPDATE OF r;
            IF NOT FOUND THEN RETURN false; END IF;
            UPDATE tuvi.refunds SET state = 'done', out_id = target, finished_at = clock_timestamp()
            WHERE id = refund.id;
            -- Both of them. Money out that stays 'out' has closed no refund, and staff see it.
            UPDATE tuvi.transfers SET state = 'refunded' WHERE id IN (refund.transfer_id, target);
            RETURN true;
        END;
        $$
    """)
    op.execute("""
        CREATE FUNCTION tuvi.only_with_key(key text) RETURNS void
        LANGUAGE plpgsql STABLE SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.shop_settings WHERE key_mark IS NOT NULL
                AND key_mark IS DISTINCT FROM sha256(convert_to(key, 'UTF8')))
            THEN RAISE EXCEPTION 'Not the key of this shop';
            END IF;
        END;
        $$
    """)
    # The gateway's message and its list number the same transfer differently. Each transfer is told
    # at most once by either, so one that is known from the other side only is the same one.
    op.execute(f"""
        CREATE FUNCTION tuvi.book_transfer(webhook bigint, api uuid, way text, sum bigint,
            ref text, moment timestamptz, codes text[], words text, key text)
        RETURNS TABLE (transfer_id uuid, outcome text, fresh boolean)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE known uuid; payment text;
        BEGIN
            PERFORM tuvi.only_with_key(key);
            {MONEY};
            SELECT t.id INTO known FROM tuvi.transfers t
            WHERE t.webhook_id = webhook OR t.api_id = api LIMIT 1;
            IF known IS NULL THEN
                SELECT t.id INTO known FROM tuvi.transfers t
                WHERE t.direction = way AND t.amount = sum AND t.reference = ref
                    AND t.booked_at = moment
                    AND CASE WHEN webhook IS NULL THEN t.api_id IS NULL
                        ELSE t.webhook_id IS NULL END
                    -- Two people may pay the same in one second, and a bank may give no reference.
                    AND NOT EXISTS (SELECT FROM tuvi.orders o
                        WHERE o.code = ANY(codes) AND o.id <> t.order_id)
                ORDER BY t.received_at LIMIT 1 FOR UPDATE;
                IF known IS NOT NULL THEN
                    UPDATE tuvi.transfers t SET webhook_id = coalesce(t.webhook_id, webhook),
                        api_id = coalesce(t.api_id, api) WHERE t.id = known;
                END IF;
            END IF;
            fresh := known IS NULL;
            IF fresh THEN
                INSERT INTO tuvi.transfers(webhook_id, api_id, direction, amount, reference,
                    booked_at, encrypted_content, state)
                VALUES (webhook, api, way, sum, ref, moment, tuvi.profile_encrypt(words, key),
                    CASE way WHEN 'in' THEN 'unknown' ELSE 'out' END)
                RETURNING id INTO known;
                -- The same order and the same money, told by the other side in other words: most
                -- likely one transfer, and nobody gets it twice without a look.
                IF EXISTS (SELECT FROM tuvi.transfers t JOIN tuvi.orders o ON o.id = t.order_id
                    WHERE o.code = ANY(codes) AND t.direction = way AND t.amount = sum
                        AND CASE WHEN webhook IS NULL THEN t.api_id IS NULL
                            ELSE t.webhook_id IS NULL END)
                THEN
                    UPDATE tuvi.transfers t SET why = 'twin' WHERE t.id = known;
                    codes := '{{}}';
                END IF;
            ELSIF NOT EXISTS (SELECT FROM tuvi.transfers t
                WHERE t.id = known AND t.state IN ('unknown','out') AND t.why IS NULL)
            THEN
                -- Settled already, or somebody has to look first. Otherwise one side may know the
                -- code that the other one left out.
                codes := '{{}}';
            END IF;
            FOREACH payment IN ARRAY codes LOOP
                EXIT WHEN CASE way WHEN 'in' THEN tuvi.settle_in(known, payment)
                    ELSE tuvi.settle_out(known, payment) END;
            END LOOP;
            RETURN QUERY SELECT t.id, t.state, fresh FROM tuvi.transfers t WHERE t.id = known;
        END;
        $$
    """)

    op.execute("""
        CREATE FUNCTION tuvi.bank_listed(key text) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT tuvi.only_with_key(key);
            UPDATE tuvi.shop_settings SET listed_at = clock_timestamp()
        $$
    """)
    # Up to when every transfer is in the books for sure. Before the first order there is nothing to
    # miss. Nothing when nobody has ordered yet.
    op.execute("""
        CREATE FUNCTION tuvi.bank_known_until() RETURNS timestamptz
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
            SELECT coalesce(listed_at,
                (SELECT min(created_at) FROM tuvi.orders WHERE state <> 'quoted'))
            FROM tuvi.shop_settings
        $$
    """)


def staff() -> None:
    # Money whose text named no order: staff find out which one it was for, or that it was for none.
    op.execute(f"""
        CREATE FUNCTION tuvi.settle_transfer(target uuid, payment text) RETURNS text
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE t tuvi.transfers;
        BEGIN
            {MONEY};
            SELECT * INTO t FROM tuvi.transfers WHERE id = target FOR UPDATE;
            IF NOT FOUND THEN RETURN 'NOT_FOUND'; END IF;
            -- Whoever ignored one by mistake can still find its order.
            IF NOT (t.state IN ('unknown','out') OR t.state = 'ignored' AND payment IS NOT NULL)
            THEN RETURN 'ALREADY_SETTLED'; END IF;
            IF payment IS NULL THEN
                UPDATE tuvi.transfers SET state = 'ignored' WHERE id = t.id;
            ELSIF NOT (CASE t.direction WHEN 'in' THEN tuvi.settle_in(t.id, payment)
                ELSE tuvi.settle_out(t.id, payment) END)
            THEN RETURN 'CODE_UNKNOWN';
            END IF;
            RETURN NULL;
        END;
        $$
    """)
    # Closes what the transfer opened, or takes its xu back, and says how much money goes back.
    op.execute(f"""
        CREATE FUNCTION tuvi.open_refund(target uuid, person uuid)
        RETURNS TABLE (refund_id uuid, refused text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        DECLARE t tuvi.transfers; o tuvi.orders; worth integer := 0; back bigint; made uuid;
        BEGIN
            {MONEY};
            SELECT * INTO t FROM tuvi.transfers WHERE id = target FOR UPDATE;
            IF NOT FOUND OR t.direction <> 'in' THEN
                RETURN QUERY SELECT NULL::uuid, 'NOT_FOUND'; RETURN;
            END IF;
            IF t.state NOT IN ('unknown','ignored','paid','converted') THEN
                RETURN QUERY SELECT NULL::uuid, 'ALREADY_SETTLED'; RETURN;
            END IF;
            back := t.amount;
            SELECT * INTO o FROM tuvi.orders WHERE id = t.order_id;
            IF t.state = 'converted' THEN
                SELECT amount INTO STRICT worth FROM tuvi.xu_entries
                WHERE kind = 'converted' AND ref = t.id;
            ELSIF t.state = 'paid' THEN
                worth := o.tops_up;
                -- What came back as xu already is not paid out a second time.
                SELECT back - 1000 * coalesce(sum(g.xu), 0) INTO back FROM tuvi.grants g
                WHERE g.order_id = o.id AND g.returned_at IS NOT NULL;
            END IF;
            IF back <= 0 THEN
                RETURN QUERY SELECT NULL::uuid, 'NOTHING_LEFT'; RETURN;
            END IF;
            IF worth > 0 AND tuvi.xu_balance(o.owner_id) < worth THEN
                RETURN QUERY SELECT NULL::uuid, 'XU_SPENT'; RETURN;
            END IF;
            INSERT INTO tuvi.refunds(code, transfer_id, amount, xu, before, asked_by)
            VALUES (tuvi.pay_code('TVR'), t.id, back, worth, t.state, person)
            RETURNING id INTO made;
            IF worth > 0 THEN
                INSERT INTO tuvi.xu_entries(owner_id, kind, ref, amount)
                VALUES (o.owner_id, 'taken_back', made, -worth);
            END IF;
            IF t.state = 'paid' THEN
                UPDATE tuvi.grants g SET returned_at = clock_timestamp(), refund_id = made
                WHERE g.order_id = o.id AND g.returned_at IS NULL;
            END IF;
            UPDATE tuvi.transfers SET state = 'refunding' WHERE id = t.id;
            RETURN QUERY SELECT made, NULL::text;
        END;
        $$
    """)
    op.execute(f"""
        CREATE FUNCTION tuvi.cancel_refund(target uuid) RETURNS text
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


def restoring(shop: bool) -> None:
    """Orders and payments after the backup are missing from a restored copy, so it sells nothing
    until somebody has compared it with the bank."""
    closed = """
            UPDATE tuvi.shop_settings SET mode = 'paused', revision = revision + 1,
                changed_at = clock_timestamp() WHERE mode = 'open';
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
            {closed if shop else ""}
            PERFORM tuvi.end_waiting_readings();
            DELETE FROM tuvi.threads t WHERE EXISTS (
                SELECT FROM pg_temp.deletion_journal j WHERE j.id = t.id);
            -- No list says which drafts were deleted after the backup.
            DELETE FROM tuvi.ticket_shares WHERE profile_id IS NULL;
            RETURN QUERY SELECT * FROM tuvi.close_restore_accounts();
        END;
        $$
    """)


# Only the other functions may call these.
INNER = (
    "written_once()",
    "never_below_zero()",
    "pay_code(text)",
    "deliver_order(uuid)",
    "settle_in(uuid,text)",
    "settle_out(uuid,text)",
    "only_with_key(text)",
)
FOR_API = (
    "xu_balance(uuid)",
    "confirm_order(uuid,uuid)",
    "cancel_order(uuid,uuid)",
    "return_grant(uuid,uuid)",
    "questions_left(uuid)",
    "purge_quotes()",
    "settle_transfer(uuid,text)",
    "open_refund(uuid,uuid)",
    "cancel_refund(uuid)",
)
BOOK = "book_transfer(bigint,uuid,text,bigint,text,timestamptz,text[],text,text)"
LISTED = "bank_listed(text)"
UNTIL = "bank_known_until()"


def rights() -> None:
    for signature in (*INNER, *FOR_API, BOOK, LISTED, UNTIL):
        op.execute(f"REVOKE ALL ON FUNCTION tuvi.{signature} FROM PUBLIC")
    for signature in (*FOR_API, BOOK):
        op.execute(f"GRANT EXECUTE ON FUNCTION tuvi.{signature} TO tuvi_api")
    op.execute(f"""
        GRANT EXECUTE ON FUNCTION tuvi.{BOOK}, tuvi.{LISTED}, tuvi.{UNTIL} TO tuvi_worker
    """)
    names = ", ".join(f"tuvi.{table}" for table in TABLES)
    op.execute(f"GRANT SELECT ON {names} TO tuvi_api, tuvi_backup")
    op.execute("""
        GRANT SELECT ON SEQUENCE tuvi.prices_id_seq, tuvi.xu_entries_id_seq TO tuvi_backup
    """)
    op.execute("""
        GRANT UPDATE(mode, revision, changed_at, key_mark) ON tuvi.shop_settings TO tuvi_api
    """)
    op.execute("GRANT INSERT(product, xu, starts_at) ON tuvi.prices TO tuvi_api")
    op.execute("""
        GRANT INSERT(owner_id, profile_id, product, product_version, sections, questions, tops_up,
            unit_xu, total_xu, pay, expires_at) ON tuvi.orders TO tuvi_api
    """)
    op.execute("GRANT INSERT(grant_id) ON tuvi.turns TO tuvi_api")


def upgrade() -> None:
    tables()
    rules()
    buying()
    banking()
    staff()
    restoring(shop=True)
    rights()


def downgrade() -> None:
    op.execute("LOCK TABLE tuvi.orders, tuvi.transfers IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT FROM tuvi.orders) OR EXISTS (SELECT FROM tuvi.transfers)
            THEN RAISE EXCEPTION 'Refusing to drop what people ordered and paid';
            END IF;
        END;
        $$
    """)
    restoring(shop=False)
    for signature in (*FOR_API, BOOK, LISTED, UNTIL):
        if signature != "xu_balance(uuid)":
            op.execute(f"DROP FUNCTION tuvi.{signature}")
    op.execute("ALTER TABLE tuvi.turns DROP grant_id")
    op.execute("""
        DROP TABLE tuvi.xu_entries, tuvi.grants, tuvi.refunds, tuvi.transfers, tuvi.orders,
            tuvi.prices, tuvi.shop_settings
    """)
    for signature in (*reversed(INNER), "xu_balance(uuid)"):
        op.execute(f"DROP FUNCTION tuvi.{signature}")
