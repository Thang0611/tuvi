"""S07 staff routes of the AI: the switch, the limits, what was spent, and trying a model."""

from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from apps.api.admin import ADMIN, Area, fields, whole, words
from apps.api.readings import evidence, place
from apps.api.settings import Settings
from src.adapters.knowledge import Shelf
from src.adapters.readings import Readings
from src.adapters.writers import available, pairs
from src.application.reading import PALACE_PROMPTS, reading_key
from src.application.staff import reason
from src.domain.chart import build_chart
from src.domain.rule_samples import GENERATED

AI = ADMIN + "/ai"
_LIMITS = {
    "max_tokens": (500, 16_000),
    "timeout_seconds": (10, 180),
    "monthly_budget_cents": (0, 1_000_000),
    "daily_turns": (0, 100),
    "daily_questions": (0, 100),
}


def router(settings: Settings, profile_key: str, shelf: Shelf) -> APIRouter:
    area = Area(settings)
    routes, member, record = area.routes(), area.member, area.record
    key, models = reading_key(profile_key), available(settings.environment, settings.writer_enabled)

    def chosen(data: dict[str, Any]) -> tuple[str, str, str]:
        model, reader, prompt = (words(data[name]) for name in ("model", "reader", "prompt"))
        if not pairs(models.get(model), models.get(reader)) or prompt not in PALACE_PROMPTS:
            raise ValueError("Unknown models or prompt")
        return model, reader, prompt

    @routes.get(AI, operation_id="readAi")
    async def read(request: Request) -> JSONResponse:
        async with member(request, "ai:read") as (db, _):
            return JSONResponse(await Readings(db, key, models).board())

    @routes.put(AI, operation_id="setAi")
    async def change(request: Request) -> JSONResponse:
        names = {
            "enabled",
            "chat_enabled",
            "model",
            "reader",
            "prompt",
            "revision",
            "reason",
            *_LIMITS,
        }
        data = await fields(request, names)
        model, reader, prompt = chosen(data)
        switches = {name: data[name] for name in ("enabled", "chat_enabled")}
        if any(type(switch) is not bool for switch in switches.values()):
            raise ValueError("Expected a switch")
        limits = {name: whole(data[name], *ends) for name, ends in _LIMITS.items()}
        values: dict[str, Any] = {**limits, **switches}
        values |= {"model": model, "reader": reader, "prompt": prompt}
        revision, why = whole(data["revision"], 1, 2**31 - 1), reason(data["reason"])
        async with member(request, "ai:manage") as (db, person):
            readings = Readings(db, key, models)
            await readings.change(values, revision)
            target = " ".join(f"{name}={value}" for name, value in sorted(values.items()))
            await record(db, request, person, "ai.settings", target, why)
            return JSONResponse(await readings.board())

    @routes.post(AI + "/trial", operation_id="tryAi")
    async def trial(request: Request) -> JSONResponse:
        data = await fields(request, {"sample", "palace", "model", "reader", "prompt"})
        model, reader, prompt = chosen(data)
        sample, palace = whole(data["sample"], 1, len(GENERATED)), place(data["palace"])
        chart = {
            "chart_version_id": f"sample-{sample}",
            **build_chart(GENERATED[sample - 1]["input"]),
        }
        async with member(request, "ai:manage") as (db, person):
            readings = Readings(db, key, models)
            pack = await evidence(db, shelf, chart, palace, prompt=prompt) | {"sample": sample}
            await readings.trial(person.id, uuid4(), pack, model, reader, prompt)
            target = f"{model} {reader} {prompt} sample={sample} {palace}"
            await record(db, request, person, "ai.trial", target, "")
            return JSONResponse(await readings.board(), 202)

    return routes
