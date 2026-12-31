"""S08 reports and tickets: for guests and account holders, and for staff.

The routes of senders need neither accounts nor staff area nor AI.
"""

import asyncio
import json
import logging
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api import accounts, preview
from apps.api.admin import ADMIN, Area, fields, whole
from apps.api.observability import failure
from apps.api.profiles import ProfileRoute, json_body, object_id
from apps.api.readings import consent
from apps.api.settings import Settings
from src.adapters import accounts as account_store
from src.adapters.database import Database
from src.adapters.profiles import Profiles
from src.adapters.readings import Readings
from src.adapters.tickets import MADE_WITH, Source, Tickets
from src.application.charts import ChartError
from src.application.chat import sent_away
from src.application.profiles import ProfileError, invalid
from src.application.reading import ReadingError, reading_key
from src.application.staff import PERMISSIONS
from src.application.tickets import (
    ALPHABET,
    FIELDS,
    STATES,
    Report,
    TicketError,
    answered,
    excerpt,
    shown,
)

TICKETS = "/v1/tickets"
DESK = ADMIN + "/tickets"
_LIMITED = {"TOO_MANY_TICKETS": "3600", "TICKETS_FULL_TODAY": "3600", "TOO_MANY_LOOKUPS": "900"}


def _birth(chart: dict[str, object], profile: UUID | None = None) -> Source:
    block = chart["birth"]
    assert isinstance(block, dict)
    return Source(
        {"rules_version": str(chart["rules_version"])},
        json.dumps(block["input"], ensure_ascii=False),
        profile,
    )


def router(settings: Settings, key: str, profile_key: str | None) -> APIRouter:
    """profile_key is there when accounts are on."""
    readings_key = reading_key(profile_key) if profile_key else ""

    async def boundary(request: Request) -> None:
        if not preview.allowed(request, settings):
            raise ProfileError(403, "FORBIDDEN")
        if request.query_params:
            raise invalid()

    routes = APIRouter(route_class=ProfileRoute, dependencies=[Depends(boundary)])

    async def signed_in(db: AsyncSession, request: Request) -> Profiles | None:
        token = accounts.cookie(request) if profile_key else None
        owner = await account_store.session_account(db, token) if token else None
        return Profiles(db, owner, profile_key) if owner and profile_key else None

    async def chart(
        request: Request, db: AsyncSession, profiles: Profiles | None, ident: UUID
    ) -> Source:
        # A saved profile first: what is shared then goes when the profile goes.
        for profile in await profiles.list_active() if profiles else ():
            saved = profile.values["chart"]
            if saved and saved["chart_version_id"] == str(ident) and "birth" in saved:
                return _birth(saved, profile.id)
        store: Database = request.app.state.health.db
        if token := preview.guest(request):
            try:
                return _birth(await store.read_chart_in(db, token, ident))._replace(chart=ident)
            except ChartError, ValueError:
                pass
        raise TicketError(404, "ABOUT_NOT_FOUND")

    async def article(profiles: Profiles | None, ident: UUID) -> Source:
        try:
            if profiles and await consent(profiles):
                readings = Readings(profiles.session, readings_key, {})
                reading = await readings.read(profiles.owner, ident)
                if reading["article"]:
                    return Source(
                        {name: reading[name] for name in MADE_WITH},
                        excerpt(reading["article"]),
                        UUID(reading["profile_id"]),
                        ident,
                    )
        except ReadingError:
            pass
        raise TicketError(404, "ABOUT_NOT_FOUND")

    @routes.post(TICKETS, operation_id="createTicket")
    async def create(request: Request) -> JSONResponse:
        ident = object_id(request.headers.get("idempotency-key"))
        report = Report.of(await json_body(request, {*FIELDS}))
        token = preview.guest(request)
        fresh = token or secrets.token_hex(32)
        store: Database = request.app.state.health.db
        try:
            async with asyncio.timeout(settings.timeout), store.sessions.begin() as db:
                tickets = Tickets(db, key)
                code = await tickets.known(ident, report)
                if code is None:
                    profiles = await signed_in(db, request)
                    source = None
                    if report.about:
                        source = (
                            await chart(request, db, profiles, report.about)
                            if report.kind == "chart_wrong"
                            else await article(profiles, report.about)
                        )
                    sender = f"account {profiles.owner}" if profiles else f"guest {fresh}"
                    code = await tickets.create(ident, sender, report, source)
        except TicketError as exc:
            return refused(request, exc)
        body: dict[str, object] = {"code": shown(code)}
        # Nobody reads a ticket at once, so the page names people who listen now. The report is
        # filed like any other.
        if sent_away(report.message, None) == "NEED_HELP":
            body["need_help"] = True
        response = JSONResponse(body, 201)
        if token is None:
            # Without it the next ticket of this guest would count as somebody else's.
            preview.remember(request, response, fresh)
        return response

    @routes.post(TICKETS + "/lookup", operation_id="lookUpTicket")
    async def look_up(request: Request) -> JSONResponse:
        code = (await json_body(request, {"code"}))["code"]
        store: Database = request.app.state.health.db
        async with asyncio.timeout(settings.timeout):
            async with store.sessions.begin() as db:
                allowed = await Tickets(db, key).may_look(preview.guest(request))
            if not allowed:
                return refused(request, TicketError(429, "TOO_MANY_LOOKUPS"))
            async with store.sessions() as db:
                return JSONResponse(await Tickets(db, key).lookup(code))

    return routes


def refused(request: Request, exc: TicketError) -> JSONResponse:
    response = failure(request, exc.status, exc.code)
    if exc.code in _LIMITED:
        response.headers["Retry-After"] = _LIMITED[exc.code]
    return response


def desk(settings: Settings, key: str) -> APIRouter:
    """The staff area. Nobody here learns who sent a ticket."""
    area = Area(settings)
    routes, member, record = area.routes(), area.member, area.record

    @routes.get(DESK, operation_id="listTickets")
    async def listed(request: Request) -> JSONResponse:
        query = request.query_params.multi_items()
        chosen = dict(query)
        state, start = chosen.get("state"), chosen.get("code")
        if len(chosen) != len(query) or chosen.keys() - {"state", "code"}:
            raise ValueError("Unexpected query")
        if state is not None and state not in STATES:
            raise ValueError("Unknown state")
        # Four characters of a code, never the whole of it: an address ends up in logs.
        if start is not None and (len(start) != 4 or set(start) - set(ALPHABET)):
            raise ValueError("Expected the start of a code")
        async with member(request, "tickets:read") as (db, _):
            return JSONResponse(await Tickets(db, key).listed(state, start))

    @routes.get(DESK + "/{id}", operation_id="readTicket")
    async def read(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with member(request, "tickets:read") as (db, person):
            manages = bool(person.roles & PERMISSIONS["tickets:manage"])
            ticket = await Tickets(db, key).read(ident, birth=manages)
            what = " birth" if ticket["birth"] else ""
            await record(db, request, person, "ticket.read", f"{ident}{what}", "")
            return JSONResponse(ticket)

    @routes.put(DESK + "/{id}", operation_id="answerTicket")
    async def change(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        data = await fields(request, {"state", "answer", "revision"})
        answer = answered(data["state"], data["answer"])
        revision = whole(data["revision"], 1, 2**31 - 1)
        async with member(request, "tickets:manage") as (db, person):
            tickets = Tickets(db, key)
            await tickets.change(ident, data["state"], answer, revision)
            target = f"{ident} {data['state']}{' answer' if answer else ''}"
            await record(db, request, person, "ticket.change", target, "")
            return JSONResponse(await tickets.read(ident, birth=True))

    return routes


async def cleanup(db: Database, timeout: float) -> None:
    while True:
        try:
            async with asyncio.timeout(timeout), db.sessions.begin() as session:
                await session.execute(text("SELECT tuvi.purge_tickets()"))
        except TimeoutError, SQLAlchemyError, OSError:
            logging.getLogger("tuvi.tickets").warning("Ticket cleanup deferred")
        await asyncio.sleep(60)
