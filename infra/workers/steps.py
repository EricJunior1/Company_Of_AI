"""What a run does, one step at a time. Each is saved when it starts and when it ends, and each can be repeated:
after a crash Temporal calls the same step again, which then finds what was already saved.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID, uuid5

from psycopg.types.json import Jsonb
from temporalio import activity

from agent import Agent, Decision, PastStep, Place, Run, ToolFailed, ToolResult
from database import Connection, Pool, as_tenant

MAX_TRIES = 10
BEAT = 2  # seconds
log = logging.getLogger("steps")


@dataclass
class RunRef:
    tenant: str
    run: str


@dataclass
class StepRef:
    ref: RunRef
    turn: int
    place: int


@dataclass
class End:
    ref: RunRef
    status: str  # done, failed, stopped
    reason: str = ""


@asynccontextmanager
async def heartbeat() -> AsyncIterator[None]:
    """Tells Temporal we are alive. When it goes quiet another worker takes over, and Stop arrives the same way."""

    async def beat() -> None:
        while True:
            activity.heartbeat()
            await asyncio.sleep(BEAT)

    beating = asyncio.create_task(beat())
    try:
        yield
    finally:
        beating.cancel()


class Steps:
    def __init__(self, pool: Pool, agent: Agent) -> None:
        self.pool, self.agent = pool, agent

    @activity.defn
    async def begin(self, ref: RunRef) -> bool:
        """False: there is nothing to do, because it was stopped before it began."""
        async with as_tenant(self.pool, ref.tenant) as db:
            row = await db.execute(
                """UPDATE runs SET status = 'running', started_at = coalesce(started_at, clock_timestamp())
                    WHERE id = %s AND ended_at IS NULL AND stop_requested_at IS NULL""",
                (ref.run,),
            )
            if row.rowcount == 0:
                await end_run(db, End(ref, "stopped"))
            return row.rowcount == 1

    @activity.defn
    async def decide(self, step: StepRef) -> int:
        """Asks the agent what is next. Returns how many tools it wants; 0 means it has answered."""
        key = (step.ref.run, step.turn)
        async with heartbeat():
            async with as_tenant(self.pool, step.ref.tenant) as db:
                before = await (
                    await db.execute(
                        "SELECT status FROM run_steps WHERE run_id = %s AND turn = %s AND place = 0", key
                    )
                ).fetchone()
                if before and before["status"] == "done":  # saved, but we crashed before Temporal heard of it
                    return await count_tools(db, step)
                await db.execute(
                    """INSERT INTO run_steps (tenant_id, run_id, turn, place, kind, title, status, tries, started_at)
                       VALUES (%s, %s, %s, 0, 'progress', 'Thinking', 'running', 1, clock_timestamp())
                       ON CONFLICT (tenant_id, run_id, turn, place) DO UPDATE SET tries = run_steps.tries + 1""",
                    (step.ref.tenant, *key),
                )
                run = await load(db, step.ref)
            decision = await self.agent.decide(run)
            async with as_tenant(self.pool, step.ref.tenant) as db:
                await save_decision(db, step, decision)
            return len(decision.tools)

    @activity.defn
    async def use_tool(self, step: StepRef) -> None:
        key = (step.ref.run, step.turn, step.place)
        async with heartbeat():
            async with as_tenant(self.pool, step.ref.tenant) as db:
                row = await (
                    await db.execute(
                        """UPDATE run_steps SET status = 'running', tries = tries + 1,
                                  started_at = coalesce(started_at, clock_timestamp())
                            WHERE run_id = %s AND turn = %s AND place = %s AND ended_at IS NULL
                        RETURNING tool, input""",
                        key,
                    )
                ).fetchone()
                if not row:  # already done, and saved
                    return
                run = await load(db, step.ref)
            status = "done"
            try:
                call_id = uuid5(UUID(step.ref.run), f"{step.turn}:{step.place}")
                at = Place(call_id, step.turn, step.place)
                result = await self.agent.use(run, row["tool"], row["input"], at)
            except ToolFailed as error:
                status, result = "failed", ToolResult(str(error))
            except Exception:
                if activity.info().attempt < MAX_TRIES:
                    raise  # Temporal tries again
                log.exception("tool %s failed for good", row["tool"])
                status, result = "failed", ToolResult("This tool is not working right now.")
            async with as_tenant(self.pool, step.ref.tenant) as db:
                await db.execute(
                    """UPDATE run_steps SET status = %s, output = %s, links = %s, ended_at = clock_timestamp()
                        WHERE run_id = %s AND turn = %s AND place = %s AND ended_at IS NULL""",
                    (status, result.output, Jsonb(result.links), *key),
                )

    @activity.defn
    async def finish(self, end: End) -> None:
        async with as_tenant(self.pool, end.ref.tenant) as db:
            await end_run(db, end)


async def load(db: Connection, ref: RunRef) -> Run:
    run = await (
        await db.execute(
            """SELECT r.agent_id, r.task, v.role FROM runs r JOIN agent_versions v
                 ON v.tenant_id = r.tenant_id AND v.agent_id = r.agent_id AND v.version = r.agent_version
                WHERE r.id = %s""",
            (ref.run,),
        )
    ).fetchone()
    if not run:
        raise LookupError("this run was deleted")
    steps = await db.execute(
        "SELECT turn, place, tool, status, output FROM run_steps WHERE run_id = %s ORDER BY turn, place", (ref.run,)
    )
    past = [PastStep(**row) for row in await steps.fetchall()]
    return Run(UUID(ref.tenant), UUID(ref.run), run["agent_id"], run["role"], run["task"], past)


async def count_tools(db: Connection, step: StepRef) -> int:
    row = await (
        await db.execute(
            "SELECT count(*) AS n FROM run_steps WHERE run_id = %s AND turn = %s AND place > 0",
            (step.ref.run, step.turn),
        )
    ).fetchone()
    return row["n"] if row else 0


async def save_decision(db: Connection, step: StepRef, decision: Decision) -> None:
    """All or nothing: the decision, the tools it asks for, its cost, and the answer if there is one."""
    ref = step.ref
    await db.execute(
        """UPDATE run_steps SET status = 'done', title = %s, ended_at = clock_timestamp()
            WHERE run_id = %s AND turn = %s AND place = 0""",
        (decision.summary[:300], ref.run, step.turn),
    )
    for place, call in enumerate(decision.tools, 1):
        await db.execute(
            """INSERT INTO run_steps (tenant_id, run_id, turn, place, kind, title, tool, input)
               VALUES (%s, %s, %s, %s, 'tool', %s, %s, %s)""",
            (ref.tenant, ref.run, step.turn, place, call.title[:300], call.tool, Jsonb(call.input)),
        )
    await db.execute(
        """UPDATE runs SET tokens_in = tokens_in + %s, tokens_out = tokens_out + %s, usd = usd + %s, result = %s
            WHERE id = %s""",
        (decision.tokens_in, decision.tokens_out, decision.usd, decision.answer, ref.run),
    )


async def end_run(db: Connection, end: End) -> None:
    """Ends it once. A second call, or a Stop that comes too late, changes nothing."""
    run = await (
        await db.execute(
            """UPDATE runs SET status = %s, result = coalesce(nullif(%s, ''), result), ended_at = clock_timestamp()
                WHERE id = %s AND ended_at IS NULL RETURNING agent_id, session_id, kind, result""",
            (end.status, end.reason, end.ref.run),
        )
    ).fetchone()
    if not run:
        return
    await db.execute(
        "UPDATE run_steps SET status = 'stopped', ended_at = clock_timestamp() WHERE run_id = %s AND ended_at IS NULL",
        (end.ref.run,),
    )
    if run["kind"] == "chat" and end.status == "done" and run["result"]:
        await db.execute(
            """INSERT INTO messages (tenant_id, from_agent_id, session_id, run_id, text, idempotency_key)
               VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
            (end.ref.tenant, run["agent_id"], run["session_id"], end.ref.run, run["result"], f"reply:{end.ref.run}"),
        )
