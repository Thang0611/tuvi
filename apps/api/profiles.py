"""Owner-only S05 routes. TLS, bounded requests and reauthentication for data operations."""

import asyncio
from collections.abc import AsyncIterator, Callable, Collection, Coroutine
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from apps.api import accounts, overview, preview
from apps.api.observability import failure
from apps.api.settings import Settings
from src.adapters import circles
from src.adapters.database import Database
from src.adapters.knowledge import Shelf
from src.adapters.profiles import Profiles
from src.adapters.readings import Readings
from src.adapters.reports import Reports
from src.adapters.shop import Shop
from src.adapters.writers import available
from src.application.accounts import AccountError
from src.application.chart_map import chart_map
from src.application.profiles import (
    History,
    Profile,
    ProfileError,
    consent_change,
    group_name,
    invalid,
    profile_name,
)
from src.application.reading import ReadingError, reading_key

NOT_FOUND = "NOT_FOUND"
SESSION = "/v1/me"
PROFILES = "/v1/profiles"
# Everything ever written for a profile is decrypted for one export, about a thousand texts a second.
EXPORT_SECONDS = 25


class ProfileRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def checked(request: Request) -> Response:
            try:
                return await handle(request)
            except AccountError as exc:
                return accounts.reply_error(request, exc)
            except (ProfileError, ReadingError) as exc:
                return failure(request, exc.status, exc.code)
            except SQLAlchemyError, TimeoutError, OSError:
                response = failure(request, 503, "DEPENDENCY_UNAVAILABLE")
                response.headers["Retry-After"] = "5"
                return response

        return checked


async def json_body(
    request: Request, keys: set[str], optional: Collection[str] = ()
) -> dict[str, Any]:
    try:
        data = await preview.body(request)
    except ValueError:
        raise invalid() from None
    if data.keys() - set(optional) != keys:
        raise invalid()
    return data


def object_id(value: object) -> UUID:
    try:
        return preview.canonical_id(value)
    except ValueError:
        raise invalid() from None


def _version(request: Request, profile: Profile) -> None:
    chart = profile.values["chart"]
    request.state.rules_version = chart["rules_version"] if chart else "none"


async def password_body(request: Request) -> str:
    data = await json_body(request, {"password"})
    password = data["password"]
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        raise invalid()
    return password


class Owner:
    """What every route about saved profiles shares: the boundary and the owner's transaction."""

    def __init__(self, settings: Settings, profile_key: str) -> None:
        self.settings = settings
        self.profile_key = profile_key

    def routes(self) -> APIRouter:
        async def boundary(request: Request) -> None:
            if not accounts.allowed(request, self.settings):
                raise ProfileError(403, "FORBIDDEN")
            if request.query_params and not (
                request.method == "GET" and request.url.path == SESSION + "/history"
            ):
                raise invalid()

        return APIRouter(route_class=ProfileRoute, dependencies=[Depends(boundary)])

    @asynccontextmanager
    async def store(
        self, request: Request, seconds: float | None = None
    ) -> AsyncIterator[Profiles]:
        """seconds: for the rare request that needs longer than all others."""
        db: Database = request.app.state.health.db
        async with (
            asyncio.timeout(seconds or self.settings.timeout),
            db.sessions.begin() as session,
        ):
            if seconds:
                await session.execute(
                    text("SELECT set_config('statement_timeout',:limit,true)"),
                    {"limit": str(int(seconds * 1000))},
                )
            owner = await accounts.require_account(session, request)
            yield Profiles(session, owner, self.profile_key)


def chart_of(request: Request, profile: Profile) -> dict[str, Any]:
    """The chart of a profile. One saved without a chart, or with the sample chart that stood in
    before the engine, has nothing to read."""
    _version(request, profile)
    chart: dict[str, Any] | None = profile.values["chart"]
    if chart is None or "options" not in chart:
        raise ProfileError(404, NOT_FOUND)
    return chart


def router(settings: Settings, profile_key: str, shelf: Shelf) -> APIRouter:
    shared = Owner(settings, profile_key)
    routes, store = shared.routes(), shared.store
    key, models = reading_key(profile_key), available(settings.environment, settings.writer_enabled)

    @routes.get(SESSION + "/consents", operation_id="readConsents")
    async def read_consents(request: Request) -> JSONResponse:
        async with store(request) as profiles:
            return JSONResponse(await profiles.choices())

    @routes.put(SESSION + "/consents", operation_id="setConsent")
    async def write_consent(request: Request) -> JSONResponse:
        purpose, choice = consent_change(await json_body(request, {"purpose", "granted"}))
        async with store(request) as profiles:
            return JSONResponse(await profiles.set_choice(purpose, choice))

    @routes.post(PROFILES + "/claim", operation_id="claimProfile")
    async def claim_profile(request: Request) -> JSONResponse:
        data = await json_body(request, {"preview_id", "name"})
        ident, name = object_id(data["preview_id"]), profile_name(data["name"])
        async with store(request) as profiles:
            token = preview.guest(request)
            if token is None:
                raise ProfileError(404, NOT_FOUND)
            profile = await profiles.claim(ident, token, name, settings.chart_enabled)
            _version(request, profile)
            return JSONResponse(profile.summary())

    @routes.get(SESSION + "/history", operation_id="profileHistory")
    async def history(request: Request) -> JSONResponse:
        query = request.query_params.multi_items()
        values = dict(query)
        if len(values) != len(query) or values.keys() - {"sort", "page"}:
            raise invalid()
        display = History.make("", values.get("sort", "newest"), values.get("page", "1"))
        async with store(request) as profiles:
            return JSONResponse(display.result(await profiles.list_active()))

    @routes.post(SESSION + "/history/search", operation_id="searchProfileHistory")
    async def search(request: Request) -> JSONResponse:
        data = await json_body(request, {"search", "sort", "page"}, {"group"})
        if type(data["page"]) is not int:
            raise invalid()
        display = History.make(data["search"], data["sort"], data["page"], data.get("group", ""))
        async with store(request) as profiles:
            return JSONResponse(display.result(await profiles.list_active()))

    @routes.get(PROFILES + "/{id}", operation_id="readProfile")
    async def read_profile(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            profile = await profiles.read(ident)
            _version(request, profile)
            return JSONResponse(profile.detail())

    @routes.get(PROFILES + "/{id}/overview", operation_id="readProfileOverview")
    async def read_overview(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            chart = chart_of(request, await profiles.read(ident))
        async with asyncio.timeout(settings.timeout):
            return JSONResponse(await overview.compose(request.app.state.health.db, shelf, chart))

    @routes.get(PROFILES + "/{id}/map", operation_id="readProfileMap")
    async def read_map(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            chart = chart_of(request, await profiles.read(ident))
        return JSONResponse(chart_map(chart))

    @routes.patch(PROFILES + "/{id}", operation_id="renameProfile")
    async def rename_profile(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        name = profile_name((await json_body(request, {"name"}))["name"])
        async with store(request) as profiles:
            return JSONResponse((await profiles.rename(ident, name)).summary())

    @routes.put(PROFILES + "/{id}/place", operation_id="placeProfile")
    async def place_profile(request: Request, id: str) -> JSONResponse:
        ident, data = object_id(id), await json_body(request, {"pinned", "group"})
        pinned, group = data["pinned"], group_name(data["group"])
        if type(pinned) is not bool:
            raise invalid()
        async with store(request) as profiles:
            return JSONResponse((await profiles.place(ident, pinned, group)).summary())

    @routes.get(PROFILES + "/{id}/impact", operation_id="profileDeletionImpact")
    async def impact(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            if not await profiles.active(ident):
                raise ProfileError(404, NOT_FOUND)
            articles, questions = await Readings(profiles.session, key, models).counts(ident)
            paid = await Shop(profiles.session, "").paid(ident)
            files = len(await Reports(profiles.session, profiles.owner, "", None).listed(ident))
            return JSONResponse(
                {
                    "readings": articles,
                    "chat": questions,
                    "pairs": await circles.using(profiles.session, ident),
                    "pdfs": files,
                    "paid": paid,
                }
            )

    @routes.post(PROFILES + "/{id}/export", operation_id="exportProfile")
    async def export_profile(request: Request, id: str) -> JSONResponse:
        ident, password = object_id(id), await password_body(request)
        async with store(request, EXPORT_SECONDS) as profiles:
            if not await profiles.active(ident):
                raise ProfileError(404, NOT_FOUND)
            if await accounts.verify_account_password(profiles.session, profiles.owner, password):
                profile, readings = (
                    await profiles.read(ident),
                    Readings(profiles.session, key, models),
                )
                # Withdrawing the consent hides what the AI wrote, here as everywhere else.
                agreed = (await profiles.choices())["choices"]["ai_processing"]
                written = {
                    "readings": await readings.exported(ident) if agreed else [],
                    "readings_hidden": 0 if agreed else sum(await readings.counts(ident)),
                }
                return JSONResponse(
                    profile.export() | written,
                    headers={"Content-Disposition": 'attachment; filename="tu-vi-ho-so.json"'},
                )
        raise ProfileError(403, "REAUTH_FAILED")

    @routes.delete(PROFILES + "/{id}", operation_id="deleteProfile")
    async def delete_profile(request: Request, id: str) -> JSONResponse:
        ident, password = object_id(id), await password_body(request)
        async with store(request) as profiles:
            if not await profiles.exists(ident):
                raise ProfileError(404, NOT_FOUND)
            if await accounts.verify_account_password(profiles.session, profiles.owner, password):
                return JSONResponse(await profiles.request_delete(ident), 202)
        raise ProfileError(403, "REAUTH_FAILED")

    @routes.get(PROFILES + "/{id}/deletion", operation_id="readProfileDeletion")
    async def receipt(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            return JSONResponse(await profiles.receipt(ident))

    return routes
