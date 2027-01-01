"""S15 and S17 circles. Signing in is needed everywhere, an invitation token travels in the body."""

import re

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api.profiles import Owner, json_body, object_id
from apps.api.settings import Settings
from src.adapters import circles
from src.application.circle import NOTICE, new_circle
from src.application.profiles import invalid
from src.application.share import shown

PATH = "/v1/circles"
INVITATIONS = "/v1/invitations"


def _token(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value):
        raise invalid()
    return value


def router(settings: Settings, profile_key: str) -> APIRouter:
    shared = Owner(settings, profile_key)
    routes, store = shared.routes(), shared.store

    @routes.post(PATH, operation_id="createCircle")
    async def create(request: Request) -> JSONResponse:
        data = await json_body(request, {"context", "seats", "permitted"})
        if isinstance(data["seats"], list):
            for seat in data["seats"]:
                if isinstance(seat, dict) and "profile_id" in seat:
                    seat["profile_id"] = object_id(seat["profile_id"])
        context, seats = new_circle(data)
        async with store(request) as profiles:
            for seat in seats:
                if seat.profile is not None:
                    # Their own, still there, and with a chart to compare.
                    shown(await profiles.read(seat.profile), name=False, birth=False)
            made = await circles.create(
                profiles.session, profiles.owner, context, seats, profile_key
            )
            return JSONResponse(made, 201)

    @routes.get(PATH, operation_id="listCircles")
    async def listed(request: Request) -> JSONResponse:
        async with store(request) as profiles:
            return JSONResponse({"items": await circles.listed(profiles.session, profiles.owner)})

    @routes.get(PATH + "/{id}", operation_id="readCircle")
    async def read(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            return JSONResponse(
                await circles.read(profiles.session, profiles.owner, ident, profile_key)
            )

    @routes.delete(PATH + "/{id}", operation_id="deleteCircle")
    async def delete(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request) as profiles:
            await circles.delete(profiles.session, profiles.owner, ident)
            return JSONResponse({"ok": True})

    @routes.post(PATH + "/{id}/withdraw", operation_id="withdrawFromCircle")
    async def withdraw(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request) as profiles:
            await circles.withdraw(profiles.session, profiles.owner, ident)
            return JSONResponse({"ok": True})

    @routes.post(PATH + "/{id}/swap", operation_id="swapCircleRoles")
    async def swap(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        await json_body(request, set())
        async with store(request) as profiles:
            await circles.swap(profiles.session, profiles.owner, ident)
            return JSONResponse({"ok": True})

    @routes.post(INVITATIONS + "/look", operation_id="lookAtInvitation")
    async def look(request: Request) -> JSONResponse:
        token = _token((await json_body(request, {"token"}))["token"])
        async with store(request) as profiles:
            return JSONResponse(await circles.look(profiles.session, token, profile_key))

    @routes.post(INVITATIONS + "/accept", operation_id="acceptInvitation")
    async def accept(request: Request) -> JSONResponse:
        data = await json_body(request, {"token", "profile_id", "notice_version"})
        token, ident = _token(data["token"]), object_id(data["profile_id"])
        if data["notice_version"] != NOTICE:
            raise invalid()
        async with store(request) as profiles:
            shown(await profiles.read(ident), name=False, birth=False)
            return JSONResponse(
                await circles.accept(profiles.session, profiles.owner, token, ident)
            )

    @routes.post(INVITATIONS + "/decline", operation_id="declineInvitation")
    async def decline(request: Request) -> JSONResponse:
        token = _token((await json_body(request, {"token"}))["token"])
        async with store(request) as profiles:
            await circles.decline(profiles.session, token)
            return JSONResponse({"ok": True})

    return routes
