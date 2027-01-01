"""S11 links to a cut-down chart. The owner makes and takes them back, anybody with one may read."""

import asyncio
import re

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api import preview
from apps.api.profiles import Owner, ProfileRoute, json_body, object_id
from apps.api.settings import Settings
from src.adapters import shares
from src.adapters.database import Database
from src.application.profiles import ProfileError, invalid
from src.application.share import choice, days, shown

PATH = "/v1/shares"


def router(settings: Settings, profile_key: str) -> APIRouter:
    shared = Owner(settings, profile_key)
    routes, store = shared.routes(), shared.store

    @routes.post(PATH + "/preview")
    async def look(request: Request) -> JSONResponse:
        data = await json_body(request, {"profile_id", "name", "birth"})
        ident, name, birth = (
            object_id(data["profile_id"]),
            choice(data["name"]),
            choice(data["birth"]),
        )
        async with store(request) as profiles:
            return JSONResponse(shown(await profiles.read(ident), name=name, birth=birth))

    @routes.post(PATH)
    async def create(request: Request) -> JSONResponse:
        data = await json_body(request, {"profile_id", "name", "birth", "days"})
        ident, length = object_id(data["profile_id"]), days(data["days"])
        name, birth = choice(data["name"]), choice(data["birth"])
        async with store(request) as profiles:
            content = shown(await profiles.read(ident), name=name, birth=birth)
            made = await shares.create(
                profiles.session, profiles.owner, ident, content, length, profile_key
            )
            return JSONResponse(made, 201)

    @routes.get(PATH)
    async def listed(request: Request) -> JSONResponse:
        async with store(request) as profiles:
            return JSONResponse(
                {"items": await shares.listed(profiles.session, profiles.owner, profile_key)}
            )

    @routes.delete(PATH + "/{id}")
    async def revoke(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request) as profiles:
            await shares.revoke(profiles.session, profiles.owner, ident)
            return JSONResponse({"ok": True})

    return routes


def reader(settings: Settings, profile_key: str) -> APIRouter:
    """Needs no account. The token travels in the body, so it is in no address and no log."""
    routes = APIRouter(route_class=ProfileRoute)

    @routes.post(PATH + "/open")
    async def read(request: Request) -> JSONResponse:
        if not preview.allowed(request, settings):
            raise ProfileError(403, "FORBIDDEN")
        token = (await json_body(request, {"token"}))["token"]
        if not isinstance(token, str) or not re.fullmatch("[a-f0-9]{64}", token):
            raise invalid()
        db: Database = request.app.state.health.db
        async with asyncio.timeout(settings.timeout), db.sessions.begin() as session:
            return JSONResponse(await shares.opened(session, token, profile_key))

    return routes
