"""Readings in PostgreSQL as the API sees them: asking for one, reading it, and the AI settings.

The API may queue a reading and show one. Putting an article into it is the worker's right alone.
"""

import json
from collections.abc import Mapping, Sequence
from datetime import timedelta
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.adapters.releases import utc
from src.adapters.shop import Shop
from src.adapters.writers import Call, Model, pairs, worst, worst_reading
from src.application.chat import SORT_TOKENS, SORTER_PROMPT, SORTS, chosen, unfiled
from src.application.reading import (
    ACTIVE,
    LOCK,
    PALACE_PROMPTS,
    PROMPTS,
    QUESTION_PROMPT,
    ReadingError,
    evidence_view,
    fingerprint,
    message,
    prompt_of,
    reader_article,
    sealed,
    subject,
    units_of,
)
from src.application.rereading import (
    answer_to,
    cleared,
    faults,
    of_claims,
    parts_of,
    questions,
    reader_of,
    waiting,
)
from src.application.shop import PAID_PER_DAY, refusal
from src.domain.knowledge.verify import ANSWER, SHAPE, Problem, form, verify

# Checking and waiting for another attempt are the worker's business.
_PUBLIC = {"validating": "running", "retry_wait": "queued"}
_SUMMARY = "id, profile_id, palace, state, reason, created_at, finished_at"
WHOLE = f"""
    {_SUMMARY}, model, reader, simulated, prompt, knowledge_version,
    tuvi.profile_decrypt(encrypted_pack,:key) AS pack,
    tuvi.profile_decrypt(encrypted_article,:key) AS article,
    tuvi.profile_decrypt(encrypted_draft,:key) AS draft,
    tuvi.profile_decrypt(encrypted_review,:key) AS review
"""
_MONTH = """
    date_trunc('month', now() AT TIME ZONE 'Asia/Ho_Chi_Minh') AT TIME ZONE 'Asia/Ho_Chi_Minh'
"""
_CENT = 10_000
# Failed ones cost their reader nothing and us a little, so there is an end to them as well.
_TRIES = 3


def _summary(row: Row[Any]) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "palace": row.palace,
        "state": _PUBLIC.get(row.state, row.state),
        "reason": row.reason,
        "created_at": utc(row.created_at),
        "finished_at": utc(row.finished_at),
    }


class Readings:
    def __init__(self, db: AsyncSession, key: str, models: Mapping[str, Model]) -> None:
        self.db = db
        self.key = key
        self.models = models

    async def settings(self) -> Row[Any]:
        return (await self.db.execute(text("SELECT * FROM tuvi.ai_settings"))).one()

    # --- Customers

    def _ready(self, config: Row[Any], kind: str) -> bool:
        """A setting may name a model or a prompt this build does not have."""
        enabled = config.chat_enabled if kind == "question" else config.reading_enabled
        known = pairs(self.models.get(config.model), self.models.get(config.reader))
        return bool(enabled) and known and config.prompt in PALACE_PROMPTS

    async def state(self, config: Row[Any], kind: str = "reading") -> str:
        if not self._ready(config, kind):
            return "off"
        # An essay may cost more or less than an article. Either is asked for under this setting.
        asked = (QUESTION_PROMPT, ANSWER) if kind == "question" else (config.prompt, SHAPE)
        smallest = Call(PROMPTS[asked[0]], "", config.max_tokens, 0, asked[1])
        whole = worst_reading(self.models[config.model], self.models[config.reader], smallest)
        return "on" if await self._fits(config, whole) else "budget"

    async def _fits(self, config: Row[Any], cost: int) -> bool:
        committed = await self.db.scalar(text("SELECT tuvi.ai_committed()"))
        assert committed is not None
        return bool(committed + cost <= config.monthly_budget_cents * _CENT)

    async def turns(
        self, owner: UUID, config: Row[Any], kind: str = "reading", bought: bool = False
    ) -> dict[str, Any]:
        """A turn is what was asked for in the last day and was delivered or still may be."""
        per_day = config.daily_questions if kind == "question" else config.daily_turns
        if bought:
            per_day = PAID_PER_DAY
        rows = (
            await self.db.execute(
                text("""
                    SELECT t.at, NOT t.returned
                        AND coalesce(r.state NOT IN ('needs_review','canceled'), true) AS taken
                    FROM tuvi.turns t LEFT JOIN tuvi.readings r ON r.id=t.reading_id
                    WHERE t.owner_id=:owner AND t.kind=:kind
                        AND t.at>clock_timestamp()-interval '24 hours'
                    ORDER BY t.at
                """),
                {"owner": owner, "kind": kind},
            )
        ).all()
        # The earliest time from which fewer than so many of these are left within a day.
        ends = [
            times[len(times) - most] + timedelta(days=1)
            for times, most in (
                ([row.at for row in rows if row.taken], per_day),
                ([row.at for row in rows], per_day * _TRIES),
            )
            if most and len(times) >= most
        ]
        taken = sum(row.taken for row in rows)
        left = 0 if ends else max(per_day - taken, 0)
        return {"per_day": per_day, "left": left, "next_at": utc(max(ends, default=None))}

    async def listed(self, profile: UUID) -> list[dict[str, Any]]:
        rows = await self.db.execute(
            text(f"""
                SELECT {_SUMMARY} FROM tuvi.readings
                WHERE profile_id=:profile AND thread_id IS NULL
                ORDER BY created_at DESC, id LIMIT 50
            """),
            {"profile": profile},
        )
        return [_summary(row) for row in rows]

    async def latest(self, profile: UUID) -> dict[str, tuple[UUID, bool]]:
        """The article a reader has for each section, or the one on its way, and whether it is
        there."""
        rows = await self.db.execute(
            text(f"""
                SELECT DISTINCT ON (palace) palace, id, state='ready' AS ready FROM tuvi.readings
                WHERE profile_id=:profile AND thread_id IS NULL
                    AND (state='ready' OR state IN {ACTIVE})
                ORDER BY palace, state='ready' DESC, created_at DESC, id
            """),
            {"profile": profile},
        )
        return {row.palace: (row.id, row.ready) for row in rows}

    async def counts(self, profile: UUID) -> tuple[int, int]:
        """Articles, and questions about the chart."""
        row = (
            await self.db.execute(
                text("""
                    SELECT count(*) FILTER (WHERE thread_id IS NULL) AS articles,
                        count(thread_id) AS questions
                    FROM tuvi.readings WHERE profile_id=:profile
                """),
                {"profile": profile},
            )
        ).one()
        return row.articles, row.questions

    async def read(self, owner: UUID, ident: UUID) -> dict[str, Any]:
        """An article, or the answer to a question."""
        rows = (
            await self.db.execute(
                text(f"""
                    SELECT {WHOLE} FROM tuvi.readings r WHERE id=:id AND owner_id=:owner
                        AND EXISTS (SELECT FROM tuvi.profiles p
                            WHERE p.id=r.profile_id AND p.deleted_at IS NULL)
                """),
                {"id": ident, "owner": owner, "key": self.key},
            )
        ).all()
        if not rows:
            raise ReadingError(404, "NOT_FOUND")
        return (await self.shown(rows))[0]

    async def exported(self, profile: UUID) -> list[dict[str, Any]]:
        """All that was written for this profile, answers included."""
        rows = await self.db.execute(
            text(f"""
                SELECT {WHOLE} FROM tuvi.readings WHERE profile_id=:profile
                ORDER BY created_at, id
            """),
            {"profile": profile, "key": self.key},
        )
        return await self.shown(rows.all())

    async def _withdrawn(self, packs: Sequence[Mapping[str, Any]]) -> set[str]:
        units = {unit for pack in packs for unit in units_of(pack)}
        found = await self.db.scalars(
            text("SELECT tuvi.kb_withdrawn(cast(:units AS text[]))"), {"units": sorted(units)}
        )
        return set(found.all())

    async def shown(self, rows: Sequence[Row[Any]]) -> list[dict[str, Any]]:
        """Readings as their owner sees them now, without what was withdrawn since."""
        packs = [json.loads(row.pack) for row in rows]
        gone = await self._withdrawn(packs)
        return [
            _summary(row)
            | {
                "reason": unfiled(row.reason, row.draft),
                "profile_id": str(row.profile_id),
                "palace_name": (subject(pack) or {}).get("name"),
                "question": pack["question"]["text"] if "question" in pack else None,
                "simulated": row.simulated,
                "model": row.model,
                "reader": row.reader,
                "prompt": row.prompt,
                "knowledge_version": row.knowledge_version,
                "rules_version": pack["rules_version"],
                "chart_version_id": pack["chart_version_id"],
                "sources": pack["sources"],
                "evidence": evidence_view(pack, gone),
                "article": _article(row, pack, gone),
            }
            for row, pack in zip(rows, packs, strict=True)
        ]

    async def known(
        self, owner: UUID, request_key: UUID, profile: UUID, palace: str
    ) -> UUID | None:
        """What this key was used for. Another question needs another key."""
        row = (
            await self.db.execute(
                text("""
                    SELECT id, profile_id, palace, thread_id FROM tuvi.readings
                    WHERE owner_id=:owner AND request_key=:request_key
                """),
                {"owner": owner, "request_key": request_key},
            )
        ).one_or_none()
        if row is None:
            return None
        if (row.profile_id, row.palace, row.thread_id) != (profile, palace, None):
            raise ReadingError(409, "IDEMPOTENCY_CONFLICT")
        found: UUID = row.id
        return found

    async def ask(
        self,
        owner: UUID,
        profile: UUID,
        request_key: UUID,
        pack: Mapping[str, Any],
        shop: Shop | None = None,
        batch: bool = False,
    ) -> UUID:
        """The reading that answers this request: one that is there already, or a new job. batch: for
        a report, so nobody waits in front of it."""
        await self.db.execute(text(LOCK))
        config, about = await self.settings(), subject(pack)
        assert about
        palace = about["id"]
        # It may have been given back since it was looked up. From here on that has to wait.
        if shop and palace not in await shop.opened(profile):
            raise refusal("PAYMENT_REQUIRED")
        prompt = prompt_of(pack, config.prompt)
        mark = self._mark(pack, config.model, config.reader, prompt)
        existing = await self.known(owner, request_key, profile, palace) or await self.db.scalar(
            text(f"""
                SELECT id FROM tuvi.readings
                WHERE profile_id=:profile AND thread_id IS NULL AND palace=:palace
                    AND (state IN {ACTIVE} OR (state='ready' AND fingerprint=:mark))
                ORDER BY created_at DESC LIMIT 1
            """),
            {"profile": profile, "palace": palace, "mark": mark},
        )
        existing = existing or await self._given_up(profile, palace, mark)
        if existing is not None:
            return existing
        return await self.taken(owner, profile, request_key, pack, config, None, shop, batch)

    async def taken(
        self,
        owner: UUID,
        profile: UUID,
        request_key: UUID,
        pack: Mapping[str, Any],
        config: Row[Any],
        thread: UUID | None,
        shop: Shop | None = None,
        batch: bool = False,
    ) -> UUID:
        """A new job for one turn, when there is one left and money for it. Needs LOCK."""
        kind = "question" if thread else "reading"
        if not self._ready(config, kind):
            raise ReadingError(503, "AI_OFF")
        grant = await shop.charged(owner, profile) if shop and thread else None
        if not (await self.turns(owner, config, kind, shop is not None))["left"]:
            raise ReadingError(429, "NO_TURNS_LEFT")
        chosen = config.model, config.reader, prompt_of(pack, config.prompt)
        ident = await self._queue(owner, profile, request_key, pack, config, *chosen, thread, batch)
        await self.db.execute(
            text("""
                INSERT INTO tuvi.turns(owner_id,kind,reading_id,grant_id)
                VALUES (:owner,:kind,:id,:grant)
            """),
            {"owner": owner, "kind": kind, "id": ident, "grant": grant},
        )
        return ident

    def _mark(self, pack: Mapping[str, Any], model: str, reader: str, prompt: str) -> str:
        return fingerprint(pack, (model, prompt, reader, reader_of(pack).name), self.key)

    async def _given_up(self, profile: UUID, palace: str, mark: str) -> UUID | None:
        """The last of two articles that failed today on the same evidence.

        A failed article costs its reader nothing, so asking again and again would spend only our
        money. A silent provider is no fault of the evidence and does not count.
        """
        failed = (
            await self.db.scalars(
                text("""
                    SELECT id FROM tuvi.readings
                    WHERE profile_id=:profile AND thread_id IS NULL AND palace=:palace
                        AND fingerprint=:mark AND state='needs_review' AND reason<>'unavailable'
                        AND created_at>clock_timestamp()-interval '24 hours'
                    ORDER BY created_at DESC LIMIT 2
                """),
                {"profile": profile, "palace": palace, "mark": mark},
            )
        ).all()
        return failed[0] if len(failed) == 2 else None

    async def _queue(
        self,
        owner: UUID,
        profile: UUID | None,
        request_key: UUID,
        pack: Mapping[str, Any],
        config: Row[Any],
        model: str,
        reader: str,
        prompt: str,
        thread: UUID | None = None,
        batch: bool = False,
    ) -> UUID:
        whole = self._worst(pack, config, model, reader, prompt)
        about = subject(pack)
        if not await self._fits(config, whole):
            raise ReadingError(503, "AI_BUDGET_REACHED")
        ident: UUID | None = await self.db.scalar(
            text("""
                INSERT INTO tuvi.readings(owner_id,profile_id,thread_id,request_key,palace,
                    fingerprint,knowledge_version,model,reader,simulated,prompt,max_tokens,
                    timeout_seconds,encrypted_pack,reserved,batch)
                VALUES (:owner,:profile,:thread,:request_key,:palace,:mark,:version,:model,:reader,
                    :simulated,:prompt,:max_tokens,:timeout,tuvi.profile_encrypt(:pack,:key),:reserved,
                    :batch)
                RETURNING id
            """),
            {
                "owner": owner,
                "profile": profile,
                "thread": thread,
                "request_key": request_key,
                "palace": about and about["id"],
                "mark": self._mark(pack, model, reader, prompt),
                "version": pack["knowledge_version"],
                "model": model,
                "reader": reader,
                "simulated": self.models[model].simulated,
                "prompt": prompt,
                "max_tokens": config.max_tokens,
                "timeout": config.timeout_seconds,
                "pack": sealed(pack),
                "key": self.key,
                "reserved": whole,
                "batch": batch,
            },
        )
        assert ident is not None
        return ident

    def _worst(
        self, pack: Mapping[str, Any], config: Row[Any], model: str, reader: str, prompt: str
    ) -> int:
        """The most this job can cost, whatever its question turns out to be about."""
        whole = 0
        packs: list[Mapping[str, Any]] = [pack]
        if "choices" in pack:
            sorting = Call(SORTER_PROMPT, message(pack), SORT_TOKENS, 0, SORTS)
            whole = worst(self.models[model], sorting)
            packs = [found for about in pack["choices"] if (found := chosen(pack, about))]
        return whole + max(
            worst_reading(
                self.models[model],
                self.models[reader],
                Call(PROMPTS[prompt], message(one), config.max_tokens, 0, form(one)),
            )
            for one in packs
        )

    # --- Staff

    async def change(self, values: Mapping[str, Any], revision: int) -> None:
        await self.db.execute(text(LOCK))
        done = await self.db.scalar(
            text("""
                UPDATE tuvi.ai_settings SET reading_enabled=:enabled, chat_enabled=:chat_enabled,
                    model=:model, reader=:reader, prompt=:prompt, max_tokens=:max_tokens,
                    timeout_seconds=:timeout_seconds, monthly_budget_cents=:monthly_budget_cents,
                    daily_turns=:daily_turns, daily_questions=:daily_questions,
                    revision=revision+1, changed_at=clock_timestamp()
                WHERE revision=:revision RETURNING revision
            """),
            {**values, "revision": revision},
        )
        if done is None:
            raise ReadingError(409, "SETTINGS_CHANGED")
        # Off means off now: what waits ends here, whether or not a worker is there to end it.
        await self.db.execute(text("SELECT tuvi.end_waiting_readings()"))

    async def trial(
        self,
        person: UUID,
        request_key: UUID,
        pack: Mapping[str, Any],
        model: str,
        reader: str,
        prompt: str,
    ) -> None:
        """Runs with the switch off as well, on a made-up chart, and counts against the budget."""
        await self.db.execute(text(LOCK))
        busy = await self.db.scalar(
            text(f"""
                SELECT count(*) FROM tuvi.readings
                WHERE owner_id=:person AND profile_id IS NULL AND state IN {ACTIVE}
            """),
            {"person": person},
        )
        if busy:
            raise ReadingError(409, "TRIAL_RUNNING")
        config, prompt = await self.settings(), prompt_of(pack, prompt)
        await self._queue(person, None, request_key, pack, config, model, reader, prompt)

    async def board(self) -> dict[str, Any]:
        config = await self.settings()
        money = (
            await self.db.execute(
                text(f"""
                    SELECT count(*) AS calls, coalesce(sum(cost),0)::bigint AS spent,
                        (SELECT coalesce(sum(reserved),0)::bigint FROM tuvi.readings
                            WHERE state IN {ACTIVE}) AS reserved
                    FROM tuvi.llm_calls WHERE at>={_MONTH}
                """)
            )
        ).one()
        queue = (
            await self.db.execute(
                text(f"""
                    SELECT count(*) FILTER (WHERE state IN ('queued','retry_wait')) AS waiting,
                        count(*) FILTER (WHERE state IN ('running','validating')) AS running,
                        floor(extract(epoch FROM clock_timestamp()-min(created_at)))::integer
                            AS oldest
                    FROM tuvi.readings WHERE state IN {ACTIVE}
                """)
            )
        ).one()
        return {
            "state": await self.state(config),
            "chat_state": await self.state(config, "question"),
            "settings": {
                "enabled": config.reading_enabled,
                "chat_enabled": config.chat_enabled,
                "model": config.model,
                "reader": config.reader,
                "prompt": config.prompt,
                "max_tokens": config.max_tokens,
                "timeout_seconds": config.timeout_seconds,
                "monthly_budget_cents": config.monthly_budget_cents,
                "daily_turns": config.daily_turns,
                "daily_questions": config.daily_questions,
                "revision": config.revision,
                "changed_at": utc(config.changed_at),
            },
            "models": [
                {
                    "id": model.id,
                    "name": model.name,
                    "simulated": model.simulated,
                    "input_cents": model.input_cents,
                    "output_cents": model.output_cents,
                }
                for model in self.models.values()
            ],
            "prompts": list(PALACE_PROMPTS),
            "month": {
                "spent_micro": money.spent,
                "reserved_micro": money.reserved,
                "calls": money.calls,
            },
            "queue": {
                "waiting": queue.waiting,
                "running": queue.running,
                "oldest_seconds": queue.oldest,
            },
            "week": await self._week("IS NULL"),
            "week_questions": await self._week("IS NOT NULL"),
            "trials": await self._trials(),
        }

    async def _week(self, thread: str) -> dict[str, Any]:
        recent = f"""
            FROM tuvi.readings WHERE profile_id IS NOT NULL AND thread_id {thread}
                AND finished_at>clock_timestamp()-interval '7 days'
        """
        row = (
            await self.db.execute(
                text(f"""
                    SELECT count(*) FILTER (WHERE state='ready') AS ready,
                        count(*) FILTER (WHERE state='ready' AND answers=2) AS repaired,
                        count(*) FILTER (WHERE state='needs_review') AS needs_review,
                        count(*) FILTER (WHERE state='canceled') AS canceled,
                        round((percentile_cont(0.5) WITHIN GROUP (
                            ORDER BY extract(epoch FROM finished_at-created_at))
                            FILTER (WHERE state='ready'))::numeric, 1)::float AS median
                    {recent}
                """)
            )
        ).one()
        reasons = await self.db.execute(
            text(f"""
                SELECT reason AS code, count(*) AS n {recent} AND reason IS NOT NULL
                GROUP BY reason ORDER BY n DESC, code
            """)
        )
        problems = await self.db.execute(
            text(f"""
                SELECT code, count(*) AS n FROM (SELECT unnest(problems) AS code {recent}) found
                GROUP BY code ORDER BY n DESC, code
            """)
        )
        return {
            "ready": row.ready,
            "repaired": row.repaired,
            "needs_review": row.needs_review,
            "canceled": row.canceled,
            "median_seconds": row.median,
            "reasons": [{"code": item.code, "count": item.n} for item in reasons],
            "problems": [{"code": item.code, "count": item.n} for item in problems],
        }

    async def _trials(self) -> list[dict[str, Any]]:
        rows = (
            await self.db.execute(
                text(f"""
                    SELECT {WHOLE}, c.* FROM tuvi.readings r CROSS JOIN LATERAL (
                        SELECT count(*) AS calls, coalesce(sum(input_tokens),0) AS input_tokens,
                            coalesce(sum(output_tokens),0) AS output_tokens,
                            coalesce(sum(cost),0)::bigint AS cost, coalesce(sum(ms),0) AS ms
                        FROM tuvi.llm_calls WHERE reading_id=r.id) c
                    WHERE profile_id IS NULL ORDER BY created_at DESC, id LIMIT 5
                """),
                {"key": self.key},
            )
        ).all()
        packs = [json.loads(row.pack) for row in rows]
        gone = await self._withdrawn(packs)
        return [
            _summary(row)
            | {
                "sample": pack["sample"],
                "palace_name": (subject(pack) or {}).get("name"),
                "model": row.model,
                "reader": row.reader,
                "prompt": row.prompt,
                "calls": row.calls,
                "input_tokens": row.input_tokens,
                "output_tokens": row.output_tokens,
                "cost_micro": row.cost,
                "milliseconds": row.ms,
                "problems": [
                    {"code": item.code, "at": item.at, "detail": item.detail}
                    for item in _found(row)
                ],
                "draft": row.draft,
                "evidence": evidence_view(pack, gone),
                "article": _article(row, pack, gone),
            }
            for row, pack in zip(rows, packs, strict=True)
        ]


def _found(row: Row[Any]) -> tuple[Problem, ...]:
    """Nothing about a draft in the shape of a prompt that is gone: the check knows another one."""
    if row.draft is None or row.prompt not in PROMPTS:
        return ()
    return _problems(row.draft, row.pack, row.review)


@lru_cache(maxsize=16)
def _problems(draft: str, pack: str, review: str | None) -> tuple[Problem, ...]:
    """The check gives the same answer every time, so its findings are not stored. A board that is
    open asks every few seconds, though, and a long draft takes a while."""
    facts = json.loads(pack)
    verdict = verify(draft, facts)
    if verdict.article is None:
        return verdict.problems
    reader, claims, doubts = reader_of(facts), parts_of(verdict.article), verdict.doubts
    answer = answer_to(review, questions(verdict.article, facts, doubts), reader.name)
    found = None if answer is None else faults(answer, claims, doubts, reader.faults)
    if answer is not None and found is not None:
        return found + cleared(answer, doubts)
    # Nobody judged these doubts. What an older answer says of the claims still holds.
    return of_claims(review, claims, reader.faults) + waiting(doubts)


def _article(row: Row[Any], pack: Mapping[str, Any], gone: set[str]) -> dict[str, Any] | None:
    return None if row.article is None else reader_article(pack, json.loads(row.article), gone)
