"""S07 routes for readings of a saved profile. The API queues and shows, the worker writes."""

from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.profiles import PROFILES, Owner, chart_of, json_body, object_id
from apps.api.settings import Settings
from src.adapters import releases
from src.adapters.knowledge import Shelf
from src.adapters.profiles import Profiles
from src.adapters.readings import Readings
from src.adapters.writers import available
from src.application.profiles import invalid
from src.application.reading import LEAST, PLACES, ReadingError, compose, quotable, reading_key
from src.domain.rulesets import BUILTIN

READINGS = "/v1/readings"


async def evidence(
    db: AsyncSession, shelf: Shelf, chart: Mapping[str, Any], palace: str
) -> dict[str, Any]:
    """The pack a reading rests on, from what is served at this moment."""
    ruleset = await releases.load(db, chart["rules_version"]) or BUILTIN
    served = await shelf.serving(db)
    pack = served and compose(
        chart, palace, served.version, served.library, served.reviews, ruleset
    )
    if not pack:
        raise ReadingError(409, "NOT_ENOUGH_EVIDENCE")
    return pack


def place(value: object) -> str:
    if type(value) is not str or value not in PLACES:
        raise invalid()
    return value


async def consent(profiles: Profiles) -> bool:
    return bool((await profiles.choices())["choices"]["ai_processing"])


def router(settings: Settings, profile_key: str, shelf: Shelf) -> APIRouter:
    owner = Owner(settings, profile_key)
    routes, store = owner.routes(), owner.store
    key, models = reading_key(profile_key), available(settings.environment, settings.writer_enabled)

    @routes.get(PROFILES + "/{id}/readings", operation_id="listProfileReadings")
    async def listed(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            chart = chart_of(request, await profiles.read(ident))
            db = profiles.session
            readings, agreed = Readings(db, key, models), await consent(profiles)
            config, served = await readings.settings(), await shelf.serving(db)
            ruleset = await releases.load(db, chart["rules_version"]) or BUILTIN
            counts = quotable(chart, served.library if served else None, ruleset)
            return JSONResponse(
                {
                    "state": await readings.state(config),
                    "simulated": config.model in models and models[config.model].simulated,
                    "consent": agreed,
                    "turns": await readings.turns(profiles.owner, config.daily_turns),
                    "palaces": [
                        {
                            "id": palace,
                            "name": name,
                            "statements": counts[palace].statements,
                            "own": counts[palace].own,
                            "enough": counts[palace].statements >= LEAST,
                        }
                        for palace, name in PLACES.items()
                    ],
                    "items": await readings.listed(ident) if agreed else [],
                }
            )

    @routes.post(READINGS, operation_id="createReading")
    async def create(request: Request) -> JSONResponse:
        request_key = object_id(request.headers.get("idempotency-key"))
        data = await json_body(request, {"profile_id", "palace"})
        profile, palace = object_id(data["profile_id"]), place(data["palace"])
        async with store(request) as profiles:
            chart = chart_of(request, await profiles.read(profile))
            if not await consent(profiles):
                raise ReadingError(403, "CONSENT_REQUIRED")
            readings = Readings(profiles.session, key, models)
            ident = await readings.known(profiles.owner, request_key, profile, palace)
            if ident is None:
                pack = await evidence(profiles.session, shelf, chart, palace)
                ident = await readings.ask(profiles.owner, profile, request_key, pack)
            reading = await readings.read(profiles.owner, ident)
            return JSONResponse(reading, 202 if reading["finished_at"] is None else 200)

    @routes.get(READINGS + "/{id}", operation_id="readReading")
    async def read(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            reading = await Readings(profiles.session, key, models).read(profiles.owner, ident)
            if not await consent(profiles):
                raise ReadingError(403, "CONSENT_REQUIRED")
            return JSONResponse(reading)

    return routes
