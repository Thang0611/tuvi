"""S09 routes of the shop: prices for everybody, orders and the wallet for their owner, and the one
route the payment gateway calls. Test mode only, no real money. With SHOP_PRETEND a button of the
customer takes the place of that route."""

import asyncio
import time
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from apps.api import preview
from apps.api.observability import failure
from apps.api.profiles import Owner, ProfileRoute, chart_of, json_body, object_id
from apps.api.readings import consent, counted, prompt_set
from apps.api.settings import Settings
from src.adapters.accounts import attempt
from src.adapters.database import Database
from src.adapters.knowledge import Shelf
from src.adapters.profiles import Profiles
from src.adapters.readings import Readings
from src.adapters.sepay import Refused, received
from src.adapters.shop import Shop
from src.adapters.writers import available
from src.application.essay import ESSAY
from src.application.profiles import ProfileError, invalid
from src.application.reading import SILENT, ReadingError, reading_key
from src.application.report import PRODUCT
from src.application.shop import (
    PRODUCTS,
    SECTIONS,
    TYPICAL,
    XU_VND,
    Bank,
    Wish,
    named,
    refusal,
    shop_key,
    voucher_code,
)

CATALOGUE = "/v1/products"
QUOTES = "/v1/quotes"
ORDERS = "/v1/orders"
GRANTS = "/v1/grants"
WALLET = "/v1/wallet"
WEBHOOK = "/v1/payments/webhook"
CARD = "the_30_ngay"
# Codes one person may try in 15 minutes.
VOUCHER_TRIES = 10
# What the gateway sends is under 1 KB.
_MESSAGE = 8192
# Said only where reports are made.
WITH_REPORT = {
    PRODUCT: " Có kèm báo cáo PDF để tải về.",
    "mot_phan": " Mua lẻ đến khi đủ mọi phần thì cũng có báo cáo PDF.",
}


def router(
    settings: Settings, profile_key: str, webhook_secret: str, shelf: Shelf, bank: Bank
) -> APIRouter:
    owner = Owner(settings, profile_key)
    routes, store = owner.routes(), owner.store
    key, readings_key = shop_key(profile_key), reading_key(profile_key)
    models = available(settings.environment, settings.writer_enabled)
    reports, pretend = settings.reports_enabled, settings.shop_pretend

    async def shown(request: Request, ident: UUID) -> JSONResponse:
        """Makes its own transaction: whoever changed an order lets go of the books first."""
        async with store(request) as profiles:
            shop = Shop(profiles.session, key)
            return JSONResponse(
                await shop.order(profiles.owner, ident, profiles.names, bank, pretend)
            )

    async def deliverable(profiles: Profiles, kind: str) -> None:
        """Nothing is sold that could not be written today."""
        if not await consent(profiles):
            raise ReadingError(403, "CONSENT_REQUIRED")
        readings = Readings(profiles.session, readings_key, models)
        state = await readings.state(await readings.settings(), kind)
        if state != "on":
            raise ReadingError(503, "AI_OFF" if state == "off" else "AI_BUDGET_REACHED")

    @routes.post(QUOTES, operation_id="createQuote")
    async def quote(request: Request) -> JSONResponse:
        data = await json_body(request, {"product", "profile_id", "section", "pay"})
        profile = None if data["profile_id"] is None else object_id(data["profile_id"])
        wish = Wish.of(data, profile)
        async with store(request) as profiles:
            shop, sections = Shop(profiles.session, key), []
            if (await shop.settings()).mode != "open":
                raise refusal("SHOP_CLOSED")
            if wish.product == CARD and profile:
                await profiles.read(profile)
                await deliverable(profiles, "question")
                if await shop.cards(profiles.owner, profile):
                    raise refusal("ALREADY_OPEN")
            elif profile:
                chart = chart_of(request, await profiles.read(profile))
                await deliverable(profiles, "reading")
                if PRODUCTS[wish.product].questions:
                    await deliverable(profiles, "question")
                counts = await counted(profiles.session, shelf, chart)
                sections = wish.scope(counts, await shop.opened(profile))
            elif PRODUCTS[wish.product].questions:
                await deliverable(profiles, "question")
            ident = await shop.quote(profiles.owner, wish, sections)
            order = await shop.order(profiles.owner, ident, profiles.names, bank, pretend)
            return JSONResponse(order, 201)

    @routes.post(ORDERS, operation_id="confirmQuote")
    async def confirm(request: Request) -> JSONResponse:
        ident = object_id((await json_body(request, {"quote_id"}))["quote_id"])
        async with store(request) as profiles:
            order = await Shop(profiles.session, key).confirm(profiles.owner, ident)
        return await shown(request, order)

    @routes.get(ORDERS, operation_id="listOrders")
    async def listed(request: Request) -> JSONResponse:
        async with store(request) as profiles:
            shop = Shop(profiles.session, key)
            return JSONResponse({"items": await shop.orders(profiles.owner, profiles.names)})

    @routes.get(ORDERS + "/{id}", operation_id="readOrder")
    async def read(request: Request, id: str) -> JSONResponse:
        return await shown(request, object_id(id))

    @routes.post(ORDERS + "/{id}/cancel", operation_id="cancelOrder")
    async def cancel(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request) as profiles:
            await Shop(profiles.session, key).cancel(profiles.owner, ident)
        return await shown(request, ident)

    if pretend:

        @routes.post(ORDERS + "/{id}/pretend-payment", operation_id="pretendPayment")
        async def pay(request: Request, id: str) -> JSONResponse:
            ident = object_id(id)
            await json_body(request, set())
            async with store(request) as profiles:
                await Shop(profiles.session, key).pretend(profiles.owner, ident)
            return await shown(request, ident)

    @routes.post(GRANTS + "/{id}/return", operation_id="returnGrant")
    async def give_back(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request) as profiles:
            order = await Shop(profiles.session, key).give_back(profiles.owner, ident)
        return await shown(request, order)

    @routes.get(WALLET, operation_id="readWallet")
    async def wallet(request: Request) -> JSONResponse:
        async with store(request) as profiles:
            shop = Shop(profiles.session, key)
            return JSONResponse(await shop.wallet(profiles.owner, profiles.names))

    @routes.post(WALLET + "/vouchers", operation_id="redeemVoucher")
    async def redeem(request: Request) -> JSONResponse:
        code = voucher_code((await json_body(request, {"code"}))["code"])
        # Counted in a transaction of its own: a refusal undoes the other one.
        async with store(request) as profiles:
            tried = await attempt(profiles.session, "voucher", str(profiles.owner), VOUCHER_TRIES)
        if not tried:
            raise refusal("VOUCHER_TRIES")
        async with store(request) as profiles:
            shop = Shop(profiles.session, key)
            xu = await shop.redeem(profiles.owner, code)
            return JSONResponse({"xu": xu, "balance": await shop.balance(profiles.owner)})

    # --- Without an account

    async def bare(request: Request) -> None:
        if request.query_params:
            raise invalid()

    async def secure(request: Request) -> None:
        if not preview.via_https(request):
            raise ProfileError(403, "FORBIDDEN")

    public = APIRouter(route_class=ProfileRoute, dependencies=[Depends(bare)])

    @public.get(CATALOGUE, operation_id="listProducts")
    async def products(request: Request) -> JSONResponse:
        db: Database = request.app.state.health.db
        async with asyncio.timeout(settings.timeout), db.sessions() as session:
            shop = Shop(session, key)
            prices, mode = await shop.prices(), (await shop.settings()).mode
            essays = await prompt_set(session) == ESSAY
        return JSONResponse(
            {
                "mode": mode,
                "test": True,
                "xu_vnd": XU_VND,
                "typical_sections": TYPICAL,
                "products": [
                    {
                        "id": ident,
                        "version": product.version,
                        "name": product.name,
                        "summary": product.summary
                        + (WITH_REPORT.get(ident, "") if reports else ""),
                        "xu": prices[ident]["xu"],
                        "per_section": product.per_section,
                        "questions": product.questions,
                        "tops_up": product.tops_up,
                        "card_days": product.card_days,
                        "pay": list(product.pay),
                        "since": prices[ident]["since"],
                    }
                    for ident, product in PRODUCTS.items()
                ],
                "sections": named([one for one in SECTIONS if one not in SILENT]),
                # Comes along with a whole chart once an essay can be written about it.
                "gifts": named(SILENT if essays else ()),
            }
        )

    async def webhook(request: Request) -> JSONResponse:
        """Known by its signature alone. Anything but this exact answer makes the gateway ask again."""
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > _MESSAGE:
                raise invalid()
        try:
            one = received(
                bytes(raw),
                request.headers.get("x-sepay-signature"),
                request.headers.get("x-sepay-timestamp"),
                webhook_secret,
                time.time(),
                bank.account,
            )
        except Refused as exc:
            return failure(request, 401 if exc.code == "INVALID_SIGNATURE" else 422, exc.code)
        db: Database = request.app.state.health.db
        try:
            async with asyncio.timeout(settings.timeout), db.sessions.begin() as session:
                await Shop(session, key).book(one)
        except SQLAlchemyError, TimeoutError, OSError:
            response = failure(request, 503, "DEPENDENCY_UNAVAILABLE")
            response.headers["Retry-After"] = "5"
            return response
        return JSONResponse({"success": True})

    # Where transfers are made up nobody else has to tell of one.
    if not pretend:
        public.add_api_route(
            WEBHOOK,
            webhook,
            methods=["POST"],
            operation_id="receiveTransfer",
            dependencies=[Depends(secure)],
        )

    whole = APIRouter()
    whole.include_router(routes)
    whole.include_router(public)
    return whole
