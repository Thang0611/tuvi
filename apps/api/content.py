"""Return only published, validated fields. Never trust metadata in the payload."""

import asyncio
import re
import unicodedata
from typing import Annotated

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import SQLAlchemyError

from apps.api.observability import failure
from src.adapters.database import Database

PAGE_SLUGS = frozenset(
    {
        "gioi-thieu",
        "huong-dan",
        "cau-hoi",
        "lien-he",
        "don-vi",
        "dieu-khoan",
        "rieng-tu",
        "bang-gia",
        "giao-nhan",
        "hoan-tien",
    }
)

Label = Annotated[str, Field(pattern=r"\S", max_length=80)]


class Content(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class Palace(Content):
    name: Label
    stars: list[Label] = Field(max_length=100)


# Unicode White_Space plus BOM, matching the browser including U+0085.
_NAME_SPACE = re.compile(r"(?:[^\S\x1c-\x1f]|\ufeff)+")


class Example(Content):
    palaces: list[Palace] = Field(min_length=12, max_length=12)

    @field_validator("palaces")
    @classmethod
    def distinct_names(cls, palaces: list[Palace]) -> list[Palace]:
        names = {
            unicodedata.normalize("NFC", _NAME_SPACE.sub(" ", p.name).strip(" ")) for p in palaces
        }
        if "" in names or len(names) != len(palaces):
            raise ValueError("Duplicate palace")
        return palaces


class Page(Content):
    title: str = Field(pattern=r"\S", max_length=200)
    body: str = Field(pattern=r"\S", max_length=20_000)


async def published_content(
    request: Request, db: Database, slug: str, timeout: float
) -> JSONResponse:
    try:
        async with asyncio.timeout(timeout):
            row = await db.published(slug)
        if row is None:
            return failure(request, 404, "NOT_FOUND")
        version, payload = row
        if type(version) is not int or not 1 <= version <= 2_147_483_647:
            raise ValueError("Invalid content version")
        if slug == "default":
            example = Example.model_validate(payload)
            return JSONResponse({"is_example": True, "version": version, **example.model_dump()})
        page = Page.model_validate(payload)
        return JSONResponse({"slug": slug, "version": version, **page.model_dump()})
    except SQLAlchemyError, OSError, ValueError:
        response = failure(request, 503, "CONTENT_UNAVAILABLE")
        response.headers["Retry-After"] = "5"
        return response
