"""S08 routes for questions about a saved chart. A question is a reading: the worker writes it."""

from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.profiles import PROFILES, Owner, chart_of, json_body, object_id
from apps.api.readings import consent, counted, evidence
from apps.api.settings import Settings
from src.adapters.knowledge import Shelf
from src.adapters.readings import Readings
from src.adapters.releases import utc
from src.adapters.shop import card, selling
from src.adapters.threads import Threads
from src.adapters.writers import available
from src.application.chat import SUGGESTED, asked, past, sent_away, tidy, unsorted
from src.application.profiles import invalid
from src.application.reading import ANSWERABLE, PLACES, ReadingError, reading_key
from src.application.shop import shop_key
from src.application.topics import TOPICS

THREADS = "/v1/threads"


def _about(value: object) -> str | None:
    """What somebody chose to ask about, or nothing."""
    if value is None:
        return None
    if type(value) is not str or value not in PLACES | TOPICS:
        raise invalid()
    return value


async def _packs(
    db: AsyncSession, shelf: Shelf, chart: Mapping[str, Any], about: str | None
) -> dict[str, dict[str, Any]]:
    """What an answer may rest on: of the subject somebody chose, or of each it may turn out to
    be. A topic the books cannot carry is asked of its main palace alone."""
    wanted = [about] if about else list(SUGGESTED)
    if about in TOPICS:
        wanted.append(TOPICS[about].main)
    packs = {}
    for one in wanted:
        try:
            packs[one] = await evidence(db, shelf, chart, one, ANSWERABLE)
        except ReadingError:
            continue
    if not packs:
        raise ReadingError(409, "NOT_ENOUGH_EVIDENCE")
    return packs


def router(settings: Settings, profile_key: str, shelf: Shelf) -> APIRouter:
    owner = Owner(settings, profile_key)
    routes, store = owner.routes(), owner.store
    key, models = reading_key(profile_key), available(settings.environment, settings.writer_enabled)
    sold = shop_key(profile_key)

    @routes.get(PROFILES + "/{id}/thread", operation_id="readProfileThread")
    async def read(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            chart = chart_of(request, await profiles.read(ident))
            readings = Readings(profiles.session, key, models)
            threads, agreed = Threads(readings), await consent(profiles)
            config, counts = (
                await readings.settings(),
                await counted(profiles.session, shelf, chart),
            )
            thread = await threads.of(ident)
            shop = await selling(profiles.session, sold, settings.shop_enabled)
            _, questions = await readings.counts(ident)
            return JSONResponse(
                {
                    "state": await readings.state(config, "question"),
                    "simulated": config.model in models and models[config.model].simulated,
                    "consent": agreed,
                    "turns": await readings.turns(
                        profiles.owner, config, "question", shop is not None
                    ),
                    "shop": shop
                    and {
                        "mode": (await shop.settings()).mode,
                        "questions_left": await shop.questions(profiles.owner, ident),
                        "card": next(map(card, await shop.cards(profiles.owner, ident)), None),
                    },
                    "subjects": [
                        {
                            "id": about,
                            "name": TOPICS[about].name if about in TOPICS else PLACES[about],
                            "questions": list(offered),
                        }
                        for about, offered in SUGGESTED.items()
                        # A topic falls back on its main palace, as it does when it is asked.
                        if counts[about].coverage
                        or counts[TOPICS[about].main if about in TOPICS else about].statements
                        >= ANSWERABLE
                    ],
                    "thread": thread
                    and {"id": str(thread.id), "created_at": utc(thread.created_at)},
                    "total": questions,
                    "messages": await threads.messages(thread.id) if thread and agreed else [],
                }
            )

    @routes.post(THREADS, operation_id="openThread")
    async def open_(request: Request) -> JSONResponse:
        ident = object_id((await json_body(request, {"profile_id"}))["profile_id"])
        async with store(request) as profiles:
            chart_of(request, await profiles.read(ident))
            thread = await Threads(Readings(profiles.session, key, models)).opened(ident)
            return JSONResponse({"id": str(thread.id), "created_at": utc(thread.created_at)})

    @routes.post(THREADS + "/{id}/messages", operation_id="askQuestion")
    async def ask(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        request_key = object_id(request.headers.get("idempotency-key"))
        data = await json_body(request, {"text", "about"})
        said, about = tidy(data["text"]), _about(data["about"])
        # Before anything that can fail or be switched off: somebody may need help at once.
        if why := sent_away(said, about):
            raise ReadingError(422, why)
        async with store(request) as profiles:
            readings = Readings(profiles.session, key, models)
            threads = Threads(readings)
            profile = await threads.profile(profiles.owner, ident)
            chart = chart_of(request, await profiles.read(profile))
            if not await consent(profiles):
                raise ReadingError(403, "CONSENT_REQUIRED")
            question = await threads.known(profiles.owner, request_key, ident, said, about)
            if question is None:
                packs = await _packs(profiles.session, shelf, chart, about)
                turns = past(await threads.messages(ident))
                if about:
                    pack = asked(next(iter(packs.values())), said, turns, about)
                else:
                    pack = unsorted(packs, said, turns)
                shop = await selling(profiles.session, sold, settings.shop_enabled)
                question = await threads.ask(
                    profiles.owner, profile, ident, request_key, pack, said, about, shop
                )
            reading = await readings.read(profiles.owner, question)
            return JSONResponse(reading, 202 if reading["finished_at"] is None else 200)

    @routes.delete(THREADS + "/{id}", operation_id="deleteThread")
    async def delete(request: Request, id: str) -> JSONResponse:
        ident = object_id(id)
        async with store(request) as profiles:
            await Threads(Readings(profiles.session, key, models)).delete(profiles.owner, ident)
            return JSONResponse({"id": id, "status": "completed"})

    return routes
