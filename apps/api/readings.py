"""S07 routes for readings of a saved profile. The API queues and shows, the worker writes."""

import asyncio
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.profiles import PROFILES, Owner, chart_of, json_body, object_id
from apps.api.settings import Settings
from src.adapters import releases
from src.adapters.knowledge import Shelf
from src.adapters.profiles import Profiles
from src.adapters.readings import Readings
from src.adapters.shop import selling
from src.adapters.writers import available
from src.application.essay import ESSAY, compose_essay, coverage
from src.application.profiles import invalid
from src.application.reading import (
    ANSWERABLE,
    LEAST,
    PLACES,
    Count,
    ReadingError,
    compose,
    quotable,
    reading_key,
)
from src.application.shop import refusal, shop_key
from src.application.topics import TOPICS
from src.domain.rulesets import BUILTIN

READINGS = "/v1/readings"


async def evidence(
    db: AsyncSession,
    shelf: Shelf,
    chart: Mapping[str, Any],
    palace: str,
    least: int = LEAST,
    prompt: str | None = None,
) -> dict[str, Any]:
    """The pack a reading rests on, from what is served at this moment. prompt: the one for a
    palace or a topic, when it is not the one in the settings. An essay stands on the points of the chart, and
    the library adds to it what it has."""
    essay = (prompt or await prompt_set(db)) == ESSAY
    ruleset = await releases.load(db, chart["rules_version"]) or BUILTIN
    served = await shelf.serving(db)
    pack: dict[str, Any] | None = None
    # A question about nothing in particular needs one of these for every subject. Nobody else waits.
    if served:
        pack = await asyncio.to_thread(
            compose,
            chart,
            palace,
            served.version,
            served.library,
            served.reviews,
            ruleset,
            ANSWERABLE if essay else least,
        )
    if essay:
        pack = await asyncio.to_thread(compose_essay, chart, palace, pack)
    if pack:
        return pack
    raise ReadingError(409, "NOT_ENOUGH_EVIDENCE")


async def prompt_set(db: AsyncSession) -> str:
    """The prompt the settings choose for a palace."""
    return str(await db.scalar(text("SELECT prompt FROM tuvi.ai_settings")))


async def counted(db: AsyncSession, shelf: Shelf, chart: Mapping[str, Any]) -> dict[str, Count]:
    """How many statements an article about each palace and each topic could rest on, and how far an
    essay is covered where the settings ask for one."""
    ruleset = await releases.load(db, chart["rules_version"]) or BUILTIN
    served = await shelf.serving(db)
    counts = quotable(chart, served.library if served else None, ruleset)
    if await prompt_set(db) != ESSAY:
        return counts
    return counts | {
        asked: count._replace(coverage=coverage(chart, asked)) for asked, count in counts.items()
    }


def place(value: object) -> str:
    """A palace, or a topic made of several."""
    if type(value) is not str or value not in PLACES | TOPICS:
        raise invalid()
    return value


async def consent(profiles: Profiles) -> bool:
    return bool((await profiles.choices())["choices"]["ai_processing"])


def router(settings: Settings, profile_key: str, shelf: Shelf) -> APIRouter:
    owner = Owner(settings, profile_key)
    routes, store = owner.routes(), owner.store
    key, models = reading_key(profile_key), available(settings.environment, settings.writer_enabled)
    sold = shop_key(profile_key)

    @routes.get(PROFILES + "/{id}/readings", operation_id="listProfileReadings")
    async def listed(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            chart = chart_of(request, await profiles.read(ident))
            db = profiles.session
            readings, agreed = Readings(db, key, models), await consent(profiles)
            config, counts = await readings.settings(), await counted(db, shelf, chart)
            shop = await selling(db, sold, settings.shop_enabled)
            return JSONResponse(
                {
                    "state": await readings.state(config),
                    "simulated": config.model in models and models[config.model].simulated,
                    "consent": agreed,
                    "turns": await readings.turns(profiles.owner, config, bought=shop is not None),
                    "shop": shop
                    and {
                        "mode": (await shop.settings()).mode,
                        "open": await shop.opened(ident),
                        "balance": await shop.balance(profiles.owner),
                    },
                    "palaces": [
                        {
                            "id": palace,
                            "name": name,
                            "statements": counts[palace].statements,
                            "own": counts[palace].own,
                            "enough": counts[palace].enough,
                            "coverage": counts[palace].coverage,
                        }
                        for palace, name in PLACES.items()
                    ],
                    "topics": [
                        {
                            "id": ident,
                            "name": topic.name,
                            "about": topic.about,
                            "statements": counts[ident].statements,
                            "own": counts[ident].own,
                            "enough": counts[ident].enough,
                            "coverage": counts[ident].coverage,
                        }
                        for ident, topic in TOPICS.items()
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
            shop = await selling(profiles.session, sold, settings.shop_enabled)
            if shop and palace not in await shop.opened(profile):
                raise refusal("PAYMENT_REQUIRED")
            ident = await readings.known(profiles.owner, request_key, profile, palace)
            if ident is None:
                pack = await evidence(profiles.session, shelf, chart, palace)
                ident = await readings.ask(profiles.owner, profile, request_key, pack, shop)
            reading = await readings.read(profiles.owner, ident)
            return JSONResponse(reading, 202 if reading["finished_at"] is None else 200)

    @routes.get(READINGS + "/{id}", operation_id="readReading")
    async def read(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            reading = await Readings(profiles.session, key, models).read(profiles.owner, ident)
            if not await consent(profiles):
                raise ReadingError(403, "CONSENT_REQUIRED")
            shop = await selling(profiles.session, sold, settings.shop_enabled)
            # An answer was paid for with its question and stays.
            if shop and reading["question"] is None:
                if reading["palace"] not in await shop.opened(UUID(reading["profile_id"])):
                    raise refusal("PAYMENT_REQUIRED")
            return JSONResponse(reading)

    return routes
