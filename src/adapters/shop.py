"""The shop in PostgreSQL: prices, orders, what is open, the wallet, and the money behind them.

Reading is done here. Everything that moves money or opens something is a function of the database,
so this file, the API and the worker cannot disagree about it.
"""

from collections.abc import Awaitable, Callable, Collection, Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters.releases import utc
from src.adapters.sepay import Incoming
from src.application.shop import (
    PRODUCTS,
    QUOTE_SECONDS,
    QUOTES_PER_HOUR,
    SECTIONS,
    XU_VND,
    Bank,
    Wish,
    named,
    refusal,
)
from src.application.vietqr import matrix, payload

_STATE = """
    CASE WHEN o.state='waiting' AND o.expires_at<clock_timestamp() THEN 'expired' ELSE o.state END
"""
# A section is open when it was bought, or when its article was there before anything was sold. One
# that was given back or refunded is closed, and so is its article. Tật Ách is never sold: it comes
# along with a chart that was bought whole.
_OPEN = """
    SELECT g.section FROM tuvi.grants g
    WHERE g.profile_id=:profile AND g.section IS NOT NULL AND g.returned_at IS NULL
    UNION
    SELECT r.palace FROM tuvi.readings r
    WHERE r.profile_id=:profile AND r.thread_id IS NULL AND r.state='ready' AND NOT EXISTS (
        SELECT FROM tuvi.grants g WHERE g.profile_id=:profile AND g.section=r.palace)
    UNION
    SELECT 'tat_ach' FROM tuvi.grants g JOIN tuvi.orders o ON o.id=g.order_id
    WHERE g.profile_id=:profile AND g.section IS NOT NULL AND g.returned_at IS NULL
        AND o.product='tron_la_so'
"""
_TRANSFER = """
    SELECT t.*, o.code AS order_code, tuvi.profile_decrypt(
            CASE WHEN :words AND t.state IN ('unknown','out') THEN t.encrypted_content END,
            :key) AS content,
        coalesce((SELECT x.amount FROM tuvi.xu_entries x
            WHERE x.kind='converted' AND x.ref=t.id), 0) AS xu,
        f.id AS refund_id, f.code AS refund_code, f.amount AS refund_amount, f.xu AS refund_xu,
        f.state AS refund_state, f.created_at AS refund_at, f.finished_at AS refund_end
    FROM tuvi.transfers t LEFT JOIN tuvi.orders o ON o.id=t.order_id
    -- Of money that came in, or the one that money going out has closed.
    LEFT JOIN LATERAL (SELECT * FROM tuvi.refunds WHERE transfer_id=t.id OR out_id=t.id
        ORDER BY created_at DESC LIMIT 1) f ON true
"""
# In front of the reference of every transfer that nobody made.
PRETENDED = "GIALAP-"
# The names of those charts of one person that are still there.
Names = Callable[[Collection[UUID]], Awaitable[Mapping[UUID, str]]]
_MONTH = """
    date_trunc('month', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') AT TIME ZONE 'Asia/Ho_Chi_Minh'
"""


def _summary(row: Row[Any], names: Mapping[UUID, str]) -> dict[str, Any]:
    profile = names.get(row.profile_id) if row.profile_id else None
    return {
        "id": str(row.id),
        "state": row.shown,
        "product": row.product,
        "product_name": PRODUCTS[row.product].name,
        "profile": None if profile is None else {"id": str(row.profile_id), "name": profile},
        "sections": named(row.sections),
        "questions": row.questions,
        "tops_up": row.tops_up,
        "card_days": row.card_days,
        "total_xu": row.total_xu,
        "total_vnd": row.total_xu * XU_VND,
        "pay": row.pay,
        "created_at": utc(row.created_at),
        "paid_at": utc(row.paid_at),
    }


def _charts(rows: Collection[Row[Any]]) -> list[UUID]:
    return [*{row.profile_id for row in rows if row.profile_id}]


def card(row: Row[Any]) -> dict[str, Any]:
    return {
        "per_day": row.per_day,
        "left_today": row.today,
        "questions_left": row.number,
        "ends_at": utc(row.ends_at),
    }


def _transfer(row: Row[Any]) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "direction": row.direction,
        "amount_vnd": row.amount,
        "reference": row.reference,
        "booked_at": utc(row.booked_at),
        "state": row.state,
        "why": row.why,
        "order_code": row.order_code,
        "content": row.content,
        "webhook": row.webhook_id is not None,
        "listed": row.api_id is not None,
        "xu": row.xu,
        "refund": row.refund_id
        and {
            "id": str(row.refund_id),
            "code": row.refund_code,
            "amount_vnd": row.refund_amount,
            "xu": row.refund_xu,
            "state": row.refund_state,
            "created_at": utc(row.refund_at),
            "finished_at": utc(row.refund_end),
        },
    }


class Shop:
    def __init__(self, db: AsyncSession, key: str) -> None:
        self.db = db
        self.key = key

    async def _one(self, sql: str, **values: Any) -> Row[Any]:
        return (await self.db.execute(text(sql), values)).one()

    async def _done(self, sql: str, **values: Any) -> None:
        """Calls a function that answers with why not, or with nothing."""
        refused = await self.db.scalar(text(f"SELECT {sql}"), values)
        if refused:
            raise refusal(refused)

    async def settings(self) -> Row[Any]:
        return await self._one("SELECT * FROM tuvi.shop_settings")

    # --- What is open

    async def opened(self, profile: UUID) -> list[str]:
        return sorted((await self.db.scalars(text(_OPEN), {"profile": profile})).all())

    async def cards(self, owner: UUID, profile: UUID | None = None) -> list[Row[Any]]:
        """Cards that still run, of one chart or of them all."""
        rows = await self.db.execute(
            text("""
                SELECT g.profile_id, g.per_day, g.ends_at, tuvi.questions_left(g.id) AS number,
                    tuvi.questions_today(g.id) AS today
                FROM tuvi.grants g
                WHERE g.owner_id=:owner AND g.returned_at IS NULL AND g.ends_at>clock_timestamp()
                    AND g.profile_id IS NOT NULL
                    AND (cast(:profile AS uuid) IS NULL OR g.profile_id=:profile)
                ORDER BY g.ends_at, g.id
            """),
            {"owner": owner, "profile": profile},
        )
        return [*rows.all()]

    async def paid(self, profile: UUID) -> int:
        """Sections and cards that were bought for this profile and would be lost with it."""
        row = await self._one(
            """
            SELECT count(*) AS n FROM tuvi.grants
            WHERE profile_id=:profile AND returned_at IS NULL
                AND (section IS NOT NULL OR ends_at>clock_timestamp())
            """,
            profile=profile,
        )
        return int(row.n)

    async def _packs(self, owner: UUID, profile: UUID | None) -> list[tuple[UUID, int]]:
        """Questions that may be asked now: of the card, which are gone tomorrow, then of the chart,
        then those for any chart. A card is for its own chart, even when that one is deleted."""
        rows = await self.db.execute(
            text("""
                SELECT id, number FROM (
                    SELECT g.id, g.granted_at, g.profile_id, g.ends_at,
                        tuvi.questions_today(g.id) AS number
                    FROM tuvi.grants g JOIN tuvi.orders o ON o.id=g.order_id
                    WHERE g.owner_id=:owner AND g.questions IS NOT NULL AND g.returned_at IS NULL
                        AND (g.profile_id=:profile OR (g.profile_id IS NULL AND g.ends_at IS NULL
                            AND cardinality(o.sections)=0))
                ) packs WHERE number>0
                ORDER BY ends_at IS NULL, profile_id IS NULL, granted_at, id
            """),
            {"owner": owner, "profile": profile},
        )
        return [(row.id, row.number) for row in rows]

    async def questions(self, owner: UUID, profile: UUID | None = None) -> int:
        """For one chart, or those that fit any chart."""
        return sum(number for _, number in await self._packs(owner, profile))

    async def charged(self, owner: UUID, profile: UUID) -> UUID:
        """The pack that the next question is taken from. Needs the lock of readings."""
        packs = await self._packs(owner, profile)
        if not packs:
            raise refusal("QUESTIONS_USED_UP")
        return packs[0][0]

    # --- Prices and orders

    async def prices(self) -> dict[str, dict[str, Any]]:
        """What each product costs now and the next price that is planned."""
        rows = await self.db.execute(
            text("""
                SELECT DISTINCT ON (p.product) p.product, p.xu, p.starts_at,
                    n.xu AS next_xu, n.starts_at AS next_at
                FROM tuvi.prices p LEFT JOIN LATERAL (
                    SELECT xu, starts_at FROM tuvi.prices
                    WHERE product=p.product AND starts_at>clock_timestamp()
                    ORDER BY starts_at LIMIT 1) n ON true
                WHERE p.starts_at<=clock_timestamp() ORDER BY p.product, p.starts_at DESC
            """)
        )
        return {
            row.product: {
                "xu": row.xu,
                "since": utc(row.starts_at),
                "next": row.next_xu and {"xu": row.next_xu, "starts_at": utc(row.next_at)},
            }
            for row in rows
        }

    async def quote(self, owner: UUID, wish: Wish, sections: list[str]) -> UUID:
        await self.db.execute(text("SELECT tuvi.purge_quotes()"))
        recent = await self.db.scalar(
            text("""
                SELECT count(*) FROM tuvi.orders WHERE owner_id=:owner AND state='quoted'
                    AND created_at>clock_timestamp()-interval '1 hour'
            """),
            {"owner": owner},
        )
        if recent is None or recent >= QUOTES_PER_HOUR:
            raise refusal("TOO_MANY_ORDERS")
        product, price = PRODUCTS[wish.product], (await self.prices())[wish.product]["xu"]
        times = len(sections) if product.per_section else 1
        ident: UUID | None = await self.db.scalar(
            text("""
                INSERT INTO tuvi.orders(owner_id,profile_id,product,product_version,sections,
                    questions,tops_up,card_days,unit_xu,total_xu,pay,expires_at)
                VALUES (:owner,:profile,:product,:version,:sections,:questions,:tops_up,:days,:unit,
                    :total,:pay,clock_timestamp()+make_interval(secs=>:seconds))
                RETURNING id
            """),
            {
                "owner": owner,
                "profile": wish.profile,
                "product": wish.product,
                "version": product.version,
                "sections": sections,
                "questions": product.questions * times,
                "tops_up": product.tops_up,
                "days": product.card_days,
                "unit": price,
                "total": price * times,
                "pay": wish.pay,
                "seconds": QUOTE_SECONDS,
            },
        )
        assert ident
        return ident

    async def confirm(self, owner: UUID, quote: UUID) -> UUID:
        row = await self._one(
            "SELECT * FROM tuvi.confirm_order(:quote,:owner)", quote=quote, owner=owner
        )
        if row.refused:
            raise refusal(row.refused)
        ident: UUID = row.order_id
        return ident

    async def cancel(self, owner: UUID, order: UUID) -> None:
        values = {"order": order, "owner": owner}
        if not await self.db.scalar(text("SELECT tuvi.cancel_order(:order,:owner)"), values):
            await self._found(owner, order)
            raise refusal("ALREADY_PAID")

    async def give_back(self, owner: UUID, grant: UUID) -> UUID:
        await self._done("tuvi.return_grant(:grant,:owner)", grant=grant, owner=owner)
        return UUID(
            str(
                (
                    await self._one("SELECT order_id FROM tuvi.grants WHERE id=:grant", grant=grant)
                ).order_id
            )
        )

    async def _found(self, owner: UUID, order: UUID) -> Row[Any]:
        row = (
            await self.db.execute(
                text(f"""
                    SELECT o.*, {_STATE} AS shown FROM tuvi.orders o
                    WHERE o.id=:order AND o.owner_id=:owner
                """),
                {"order": order, "owner": owner},
            )
        ).one_or_none()
        if row is None:
            raise refusal("NOT_FOUND")
        return row

    async def order(
        self, owner: UUID, ident: UUID, names: Names, bank: Bank, pretend: bool = False
    ) -> dict[str, Any]:
        row = await self._found(owner, ident)
        waiting = row.shown == "waiting"
        return _summary(row, await names(_charts([row]))) | {
            "code": row.code,
            "product_version": row.product_version,
            "unit_xu": row.unit_xu,
            "expires_at": utc(row.expires_at),
            "balance": await self.balance(owner),
            "payment": _instruction(bank, row.code, row.total_xu * XU_VND) | {"pretend": pretend}
            if waiting
            else None,
            "grants": await self._grants(ident),
            "received": await self._received(ident),
        }

    async def orders(self, owner: UUID, names: Names) -> list[dict[str, Any]]:
        found = await self.db.execute(
            text(f"""
                SELECT o.*, {_STATE} AS shown FROM tuvi.orders o
                WHERE o.owner_id=:owner AND o.state<>'quoted'
                ORDER BY o.created_at DESC, o.id LIMIT 50
            """),
            {"owner": owner},
        )
        rows = found.all()
        known = await names(_charts(rows))
        return [_summary(row, known) for row in rows]

    async def _grants(self, order: UUID) -> list[dict[str, Any]]:
        """returnable says what return_grant() in the database would say."""
        rows = await self.db.execute(
            text("""
                WITH mine AS (
                    SELECT g.*, tuvi.questions_left(g.id) AS number FROM tuvi.grants g
                    WHERE g.order_id=:order
                ), part AS (
                    SELECT questions/greatest(cardinality(sections),1) AS size
                    FROM tuvi.orders WHERE id=:order
                )
                SELECT g.*, g.returned_at IS NULL AND g.xu>0
                    AND (g.section IS NULL OR g.profile_id IS NOT NULL)
                    AND NOT EXISTS (SELECT FROM tuvi.readings r WHERE r.profile_id=g.profile_id
                        AND r.thread_id IS NULL AND r.palace=g.section
                        AND r.state NOT IN ('needs_review','canceled'))
                    AND coalesce(g.number=g.questions, true)
                    AND NOT EXISTS (SELECT FROM mine a, part WHERE g.section IS NOT NULL
                        AND a.questions IS NOT NULL AND a.returned_at IS NULL AND a.number<part.size)
                    AS returnable
                FROM mine g ORDER BY g.section IS NULL, g.granted_at, g.id
            """),
            {"order": order},
        )
        grants = [
            {
                "id": str(row.id),
                "section": named([row.section])[0] if row.section else None,
                "questions": row.questions,
                "questions_left": row.number,
                "ends_at": utc(row.ends_at),
                "xu": row.xu,
                "state": "refunded" if row.refund_id else "returned" if row.returned_at else "open",
                "returnable": row.returnable,
            }
            for row in rows
        ]
        places = [*SECTIONS]
        return sorted(
            grants,
            key=lambda one: places.index(one["section"]["id"]) if one["section"] else len(places),
        )

    async def _received(self, order: UUID) -> list[dict[str, Any]]:
        rows = await self.db.execute(
            text("""
                SELECT t.amount, t.booked_at, t.state, t.why, coalesce(x.amount,0) AS xu
                FROM tuvi.transfers t
                LEFT JOIN tuvi.xu_entries x ON x.kind='converted' AND x.ref=t.id
                WHERE t.order_id=:order ORDER BY t.booked_at, t.id
            """),
            {"order": order},
        )
        return [
            {
                "amount_vnd": row.amount,
                "booked_at": utc(row.booked_at),
                "outcome": row.state,
                "why": row.why,
                "xu": row.xu,
            }
            for row in rows
        ]

    # --- The wallet

    async def balance(self, owner: UUID) -> int:
        return int((await self._one("SELECT tuvi.xu_balance(:owner) AS n", owner=owner)).n)

    async def redeem(self, owner: UUID, code: str) -> int:
        """The xu that a code gives. The caller counts the tries."""
        row = await self._one(
            "SELECT * FROM tuvi.redeem_voucher(:code,:owner)", code=code, owner=owner
        )
        if row.refused:
            raise refusal(row.refused)
        return int(row.xu)

    async def wallet(self, owner: UUID, names: Names) -> dict[str, Any]:
        rows = await self.db.execute(
            text("""
                SELECT x.id, x.kind, x.amount, x.at, CASE
                    WHEN x.kind IN ('topped_up','spent') THEN x.ref
                    WHEN x.kind='returned' THEN (SELECT order_id FROM tuvi.grants WHERE id=x.ref)
                    WHEN x.kind='converted' THEN
                        (SELECT order_id FROM tuvi.transfers WHERE id=x.ref)
                    WHEN x.kind='gifted' THEN NULL
                    ELSE (SELECT t.order_id FROM tuvi.refunds f
                        JOIN tuvi.transfers t ON t.id=f.transfer_id WHERE f.id=x.ref)
                    END AS order_id
                FROM tuvi.xu_entries x WHERE x.owner_id=:owner ORDER BY x.id DESC LIMIT 50
            """),
            {"owner": owner},
        )
        cards = await self.cards(owner)
        known = await names(_charts(cards))
        return {
            "mode": (await self.settings()).mode,
            "cards": [
                {"profile": {"id": str(row.profile_id), "name": known[row.profile_id]}} | card(row)
                for row in cards
                if row.profile_id in known
            ],
            "balance": await self.balance(owner),
            "questions_left": await self.questions(owner),
            "entries": [
                {
                    "id": row.id,
                    "kind": row.kind,
                    "amount": row.amount,
                    "at": utc(row.at),
                    "order_id": row.order_id and str(row.order_id),
                }
                for row in rows
            ],
        }

    # --- Money

    async def book(self, one: Incoming) -> None:
        await self.db.execute(
            text("""
                SELECT FROM tuvi.book_transfer(:webhook,:api,:way,:amount,:reference,:moment,
                    :codes,:words,:key)
            """),
            {**one._asdict(), "key": self.key},
        )

    async def pretend(self, owner: UUID, order: UUID) -> None:
        """The customer says it is paid, and it counts as if the bank had said so. Asked for twice it
        is one transfer. No money is behind it: PRETENDED in the reference tells it from real one."""
        row = await self._found(owner, order)
        if row.state == "paid":
            return
        if row.state != "waiting" or row.code is None:
            raise refusal("ORDER_CLOSED")
        amount = row.total_xu * XU_VND
        reference, moment = f"{PRETENDED}{row.code}", datetime.now(UTC)
        await self.book(
            Incoming(
                None, order, "in", amount, reference, moment, [row.code], "Chuyển khoản giả lập"
            )
        )

    # --- Staff

    async def board(self, bank: Bank) -> dict[str, Any]:
        config, prices = await self.settings(), await self.prices()
        pending = await self._one("""
            SELECT (SELECT count(*) FROM tuvi.transfers WHERE state='unknown') AS unknown_transfers,
                (SELECT count(*) FROM tuvi.transfers WHERE state='out') AS unknown_out,
                (SELECT count(*) FROM tuvi.refunds WHERE state='waiting') AS open_refunds,
                (SELECT count(*) FROM tuvi.orders WHERE state='waiting'
                    AND expires_at>clock_timestamp()) AS waiting_orders
        """)
        month = await self._one(f"""
            SELECT (SELECT coalesce(sum(amount),0)::bigint FROM tuvi.transfers
                    WHERE direction='in' AND booked_at>={_MONTH}) AS received_vnd,
                (SELECT coalesce(sum(amount),0)::bigint FROM tuvi.refunds
                    WHERE state='done' AND finished_at>={_MONTH}) AS refunded_vnd,
                (SELECT count(*) FROM tuvi.orders
                    WHERE state='paid' AND paid_at>={_MONTH}) AS paid_orders,
                coalesce(sum(amount) FILTER (WHERE kind='converted'),0)::bigint AS converted_xu,
                -coalesce(sum(amount) FILTER (WHERE kind='spent'),0)::bigint AS spent_xu,
                coalesce(sum(amount) FILTER (WHERE kind='returned'),0)::bigint AS returned_xu
            FROM tuvi.xu_entries WHERE at>={_MONTH}
        """)
        last = await self._one("SELECT max(received_at) AS at FROM tuvi.transfers")
        return {
            "settings": {
                "mode": config.mode,
                "revision": config.revision,
                "changed_at": utc(config.changed_at),
            },
            "test": True,
            "prices": [
                {"product": ident, "name": product.name, **prices[ident]}
                for ident, product in PRODUCTS.items()
            ],
            "pending": dict(pending._mapping),
            "month": dict(month._mapping),
            "bank": {
                "bank": bank.name,
                "account_end": bank.account[-4:],
                "last_transfer_at": utc(last.at),
                "listed_at": utc(config.listed_at),
            },
        }

    async def switch(self, mode: str, revision: int) -> None:
        changed = await self.db.scalar(
            text("""
                UPDATE tuvi.shop_settings SET mode=:mode, revision=revision+1,
                    changed_at=clock_timestamp(), key_mark=sha256(:key)
                WHERE revision=:revision RETURNING revision
            """),
            {"mode": mode, "revision": revision, "key": self.key.encode()},
        )
        if changed is None:
            raise refusal("SETTINGS_CHANGED")

    async def set_price(self, product: str, xu: int, starts_at: datetime | None) -> None:
        made = await self.db.scalar(
            text("""
                INSERT INTO tuvi.prices(product,xu,starts_at)
                VALUES (:product,:xu,coalesce(:starts_at,clock_timestamp()))
                ON CONFLICT (product,starts_at) DO NOTHING RETURNING id
            """),
            {"product": product, "xu": xu, "starts_at": starts_at},
        )
        if made is None:
            raise refusal("PRICE_EXISTS")

    async def vouchers(self) -> list[dict[str, Any]]:
        rows = await self.db.execute(
            text("""
                SELECT v.*, (SELECT count(*) FROM tuvi.voucher_uses u WHERE u.voucher_id=v.id)
                    AS used
                FROM tuvi.vouchers v ORDER BY v.made_at DESC, v.id LIMIT 100
            """)
        )
        return [
            {
                "id": str(row.id),
                "code": row.code,
                "campaign": row.campaign,
                "xu": row.xu,
                "uses": row.uses,
                "used": row.used,
                "starts_at": utc(row.starts_at),
                "ends_at": utc(row.ends_at),
                "closed_at": utc(row.closed_at),
            }
            for row in rows
        ]

    async def make_voucher(self, person: UUID, **what: Any) -> None:
        made = await self.db.scalar(
            text("""
                INSERT INTO tuvi.vouchers(code,campaign,xu,uses,starts_at,ends_at,made_by)
                VALUES (:code,:campaign,:xu,:uses,coalesce(:starts_at,clock_timestamp()),:ends_at,
                    :person)
                ON CONFLICT (code) DO NOTHING RETURNING id
            """),
            {**what, "person": person},
        )
        if made is None:
            raise refusal("VOUCHER_EXISTS")

    async def close_voucher(self, ident: UUID) -> str:
        """Nobody gets xu from it any more. Who had them keeps them."""
        code: str | None = await self.db.scalar(
            text("""
                UPDATE tuvi.vouchers SET closed_at=coalesce(closed_at,clock_timestamp())
                WHERE id=:id RETURNING code
            """),
            {"id": ident},
        )
        if code is None:
            raise refusal("NOT_FOUND")
        return code

    async def sales(self, code: str | None) -> list[dict[str, Any]]:
        """Orders as staff see them: no buyer, no chart, no words of a bank."""
        rows = (
            await self.db.execute(
                text(f"""
                    SELECT o.*, {_STATE} AS shown, g.opened, g.returned, g.delivered
                    FROM tuvi.orders o CROSS JOIN LATERAL (
                        SELECT count(*) AS opened, count(g.returned_at) AS returned,
                            count(*) FILTER (WHERE EXISTS (SELECT FROM tuvi.readings r
                                WHERE r.profile_id=g.profile_id AND r.thread_id IS NULL
                                    AND r.palace=g.section AND r.state='ready')) AS delivered
                        FROM tuvi.grants g WHERE g.order_id=o.id AND g.section IS NOT NULL) g
                    WHERE o.state<>'quoted' AND (cast(:code AS text) IS NULL OR o.code=:code
                        OR o.id IN (SELECT t.order_id FROM tuvi.refunds f
                            JOIN tuvi.transfers t ON t.id=f.transfer_id WHERE f.code=:code))
                    ORDER BY o.created_at DESC, o.id LIMIT 50
                """),
                {"code": code},
            )
        ).all()
        moved = await self._transfers("WHERE t.order_id=ANY(:orders)", orders=[r.id for r in rows])
        return [
            {
                "id": str(row.id),
                "code": row.code,
                "state": row.shown,
                "product": row.product,
                "product_name": PRODUCTS[row.product].name,
                "pay": row.pay,
                "total_xu": row.total_xu,
                "total_vnd": row.total_xu * XU_VND,
                "opened": row.opened,
                "delivered": row.delivered,
                "returned": row.returned,
                "created_at": utc(row.created_at),
                "expires_at": utc(row.expires_at),
                "paid_at": utc(row.paid_at),
                "transfers": [_transfer(one) for one in moved if one.order_id == row.id],
            }
            for row in rows
        ]

    async def _transfers(
        self, which: str, words: bool = False, **values: Any
    ) -> Collection[Row[Any]]:
        sql = f"{_TRANSFER} {which} ORDER BY t.booked_at DESC, t.id LIMIT 100"
        found = await self.db.execute(text(sql), {"words": words, "key": self.key, **values})
        return found.all()

    async def transfers(self, state: str | None, words: bool) -> dict[str, Any]:
        which = "WHERE (cast(:state AS text) IS NULL OR t.state=:state)"
        total = await self._one(f"SELECT count(*) AS n FROM tuvi.transfers t {which}", state=state)
        rows = await self._transfers(which, words, state=state)
        return {"items": [_transfer(row) for row in rows], "total": total.n}

    async def transfer(self, ident: UUID) -> dict[str, Any]:
        (row,) = await self._transfers("WHERE t.id=:id", words=True, id=ident)
        return _transfer(row)

    async def settle(self, ident: UUID, code: str | None) -> None:
        await self._done("tuvi.settle_transfer(:id,:code)", id=ident, code=code)

    async def refund(self, ident: UUID, person: UUID) -> None:
        row = await self._one(
            "SELECT * FROM tuvi.open_refund(:id,:person)", id=ident, person=person
        )
        if row.refused:
            raise refusal(row.refused)

    async def cancel_refund(self, ident: UUID) -> UUID:
        await self._done("tuvi.cancel_refund(:id)", id=ident)
        row = await self._one("SELECT transfer_id FROM tuvi.refunds WHERE id=:id", id=ident)
        transfer: UUID = row.transfer_id
        return transfer


def _instruction(bank: Bank, code: str, amount: int) -> dict[str, Any]:
    return {
        "bank": bank.name,
        "account_number": bank.account,
        "account_holder": bank.holder,
        "amount_vnd": amount,
        "content": code,
        "qr": list(matrix(payload(bank.bin, bank.account, amount, code))),
    }


async def selling(db: AsyncSession, key: str, enabled: bool) -> Shop | None:
    """The shop, when what people read has to be bought. Nothing while all is free."""
    if not enabled:
        return None
    shop = Shop(db, key)
    return None if (await shop.settings()).mode == "off" else shop
