"""S09 staff routes: the switch of the shop, prices, orders, transfers and refunds.

No route changes a balance or marks anything as paid. Settling runs the same rules as a payment that
arrives with its code, and a refund is done when the money was seen leaving.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api.admin import ADMIN, Area, fields, whole
from apps.api.profiles import object_id
from apps.api.settings import Settings
from src.adapters.shop import Shop
from src.application.shop import (
    Bank,
    mode_of,
    pay_code,
    price_from,
    product_of,
    refusal,
    voucher_code,
)
from src.application.staff import PERMISSIONS, reason

SALES = ADMIN + "/sales"
TRANSFERS = ADMIN + "/transfers"
VOUCHERS = ADMIN + "/vouchers"
STATES = frozenset({"unknown", "paid", "converted", "refunding", "refunded", "out", "ignored"})


def _only(request: Request, name: str) -> str | None:
    """The one thing that may be asked for in the address."""
    items = request.query_params.multi_items()
    if len(items) > 1 or any(given != name for given, _ in items):
        raise ValueError("Unexpected query")
    return items[0][1] if items else None


def router(settings: Settings, key: str, bank: Bank) -> APIRouter:
    area = Area(settings)
    routes, member, record = area.routes(), area.member, area.record

    @routes.get(SALES, operation_id="readSales")
    async def board(request: Request) -> JSONResponse:
        _only(request, "")
        async with member(request, "orders:read") as (db, _):
            return JSONResponse(await Shop(db, key).board(bank))

    @routes.put(SALES, operation_id="setSales")
    async def switch(request: Request) -> JSONResponse:
        data = await fields(request, {"mode", "revision", "reason"})
        mode, why = mode_of(data["mode"]), reason(data["reason"])
        revision = whole(data["revision"], 1, 2**31 - 1)
        async with member(request, "sales:manage") as (db, person):
            shop = Shop(db, key)
            await shop.switch(mode, revision)
            await record(db, request, person, "sales.mode", mode, why)
            return JSONResponse(await shop.board(bank))

    @routes.post(ADMIN + "/prices", operation_id="setPrice")
    async def price(request: Request) -> JSONResponse:
        data = await fields(request, {"product", "xu", "starts_at", "reason"})
        product, xu = product_of(data["product"]), whole(data["xu"], 1, 10_000)
        starts_at, why = price_from(data["starts_at"], datetime.now(UTC)), reason(data["reason"])
        async with member(request, "sales:manage") as (db, person):
            shop = Shop(db, key)
            await shop.set_price(product, xu, starts_at)
            begins = starts_at.isoformat() if starts_at else "now"
            await record(db, request, person, "sales.price", f"{product} {xu} {begins}", why)
            return JSONResponse(await shop.board(bank), 201)

    @routes.get(VOUCHERS, operation_id="listVouchers")
    async def vouchers(request: Request) -> JSONResponse:
        _only(request, "")
        async with member(request, "orders:read") as (db, _):
            return JSONResponse({"items": await Shop(db, key).vouchers()})

    @routes.post(VOUCHERS, operation_id="makeVoucher")
    async def make(request: Request) -> JSONResponse:
        names = {"code", "campaign", "xu", "uses", "starts_at", "ends_at", "reason"}
        data = await fields(request, names)
        code, campaign = voucher_code(data["code"]), reason(data["campaign"])
        xu, uses = whole(data["xu"], 1, 1000), whole(data["uses"], 1, 10_000)
        now, why = datetime.now(UTC), reason(data["reason"])
        starts_at, ends_at = price_from(data["starts_at"], now), price_from(data["ends_at"], now)
        if ends_at is None or ends_at <= (starts_at or now) or len(campaign) > 60:
            raise refusal("VALIDATION_ERROR")
        async with member(request, "sales:manage") as (db, person):
            shop = Shop(db, key)
            await shop.make_voucher(
                person.id,
                code=code,
                campaign=campaign,
                xu=xu,
                uses=uses,
                starts_at=starts_at,
                ends_at=ends_at,
            )
            await record(db, request, person, "voucher.make", f"{code} {xu} x{uses}", why)
            return JSONResponse({"items": await shop.vouchers()}, 201)

    @routes.post(VOUCHERS + "/{id}/close", operation_id="closeVoucher")
    async def close(request: Request, id: str) -> JSONResponse:
        ident, data = object_id(id), await fields(request, {"reason"})
        why = reason(data["reason"])
        async with member(request, "sales:manage") as (db, person):
            shop = Shop(db, key)
            code = await shop.close_voucher(ident)
            await record(db, request, person, "voucher.close", code, why)
            return JSONResponse({"items": await shop.vouchers()})

    @routes.get(ADMIN + "/orders", operation_id="listSalesOrders")
    async def orders(request: Request) -> JSONResponse:
        given = _only(request, "code")
        code = None if given is None else pay_code(given)
        async with member(request, "orders:read") as (db, _):
            return JSONResponse({"items": await Shop(db, key).sales(code)})

    @routes.get(TRANSFERS, operation_id="listTransfers")
    async def transfers(request: Request) -> JSONResponse:
        state = _only(request, "state")
        if state is not None and state not in STATES:
            raise ValueError("Unknown state")
        async with member(request, "orders:read") as (db, person):
            # What a bank wrote may name whoever paid.
            words = bool(person.roles & PERMISSIONS["orders:refund"])
            found = await Shop(db, key).transfers(state, words)
            read = sum(one["content"] is not None for one in found["items"])
            if read:
                await record(db, request, person, "transfers.read", str(read), "")
            return JSONResponse(found)

    @routes.post(TRANSFERS + "/{id}/settle", operation_id="settleTransfer")
    async def settle(request: Request, id: str) -> JSONResponse:
        ident, data = object_id(id), await fields(request, {"code", "reason"})
        code = None if data["code"] is None else pay_code(data["code"])
        why = reason(data["reason"])
        async with member(request, "orders:refund") as (db, person):
            shop = Shop(db, key)
            await shop.settle(ident, code)
            await record(db, request, person, "transfer.settle", f"{ident} {code or 'none'}", why)
            return JSONResponse(await shop.transfer(ident))

    @routes.post(TRANSFERS + "/{id}/refund", operation_id="refundTransfer")
    async def refund(request: Request, id: str) -> JSONResponse:
        ident, data = object_id(id), await fields(request, {"reason"})
        why = reason(data["reason"])
        async with member(request, "orders:refund") as (db, person):
            shop = Shop(db, key)
            await shop.refund(ident, person.id)
            await record(db, request, person, "refund.open", str(ident), why)
            return JSONResponse(await shop.transfer(ident))

    @routes.post(ADMIN + "/refunds/{id}/cancel", operation_id="cancelRefund")
    async def cancel(request: Request, id: str) -> JSONResponse:
        ident, data = object_id(id), await fields(request, {"reason"})
        why = reason(data["reason"])
        async with member(request, "orders:refund") as (db, person):
            shop = Shop(db, key)
            transfer = await shop.cancel_refund(ident)
            await record(db, request, person, "refund.cancel", str(transfer), why)
            return JSONResponse(await shop.transfer(transfer))

    return routes
