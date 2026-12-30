"""An agent without a model and without real tools: it waits, and gives made-up results. Free, and always the same.

    uv run worker.py practice     this agent takes every role, instead of the real ones
    uv run practice.py            3 agents get work at the same time, in the company you log in to
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

import psycopg
from agent_runtime.shared.run import Decision, MayNotGoOn, Place, Run, ToolCall, ToolFailed, ToolResult
from dotenv import load_dotenv

from database import Connection, as_tenant, make_pool

ANSWER = "This was a practice run: no model was asked and nothing was really looked up."


# The names of real tools, so the side panel shows their icons. None of them is really called.
KINDS = [
    ("Search the web", "search_web"),
    ("Search the news", "search_news"),
    ("Find papers", "search_papers"),
    ("Find emails", "gmail_search"),
    ("Look in Notion", "notion_search"),
]


class PracticeAgent:
    """The task decides how long it works: "... 3 rounds". `pace` is the seconds one step takes."""

    def __init__(self, pace: float = 1.5) -> None:
        self.pace = pace

    async def decide(self, run: Run) -> Decision:
        await asyncio.sleep(self.pace / 2)
        if run.task.lower().startswith("hello"):
            reply = f"Hello! I'm your {run.role}. This is a practice reply: no model was asked."
            return Decision("Someone said hello", answer=reply)
        if run.task.startswith("No money"):  # what server/policy says before a model call
            raise MayNotGoOn("today's budget is used up")
        turn = max((step.turn for step in run.steps), default=1)
        rounds = re.search(r"(\d+) rounds", run.task)
        if turn > int(rounds[1] if rounds else 2):
            return Decision("Putting the answer together", answer=ANSWER)
        kinds = [KINDS[turn % len(KINDS)]] if turn > 1 else [KINDS[0], KINDS[1], ("Read a page", "read_page")]
        calls = [
            ToolCall(title, tool, {"query": f"topic {turn}.{n}", "results": 5})
            for n, (title, tool) in enumerate(kinds, 1)
        ]
        summary = "Planning what to look up" if turn == 1 else "Checking one more source"
        return Decision(summary, calls)

    async def use(self, run: Run, tool: str, input: dict[str, Any], at: Place) -> ToolResult:
        await asyncio.sleep(self.pace)
        query = input["query"]
        if query.endswith(".3"):
            raise ToolFailed("Practice error: this page did not open.")
        page = {"title": f"Practice page about {query}", "url": f"https://example.com/{query.replace(' ', '-')}"}
        return ToolResult(f"Practice result for {query}.", [page])


WORK = [
    ("rox", "ROX", "Manager", "chat", "Practice: what is on today? 3 rounds"),
    ("riya", "Riya", "Product manager", "background", "Practice: a long job. 40 rounds"),
    ("karan", "Karan", "Researcher", "background", "Practice: compare five competitors. 10 rounds"),
]


async def owner() -> tuple[str, str]:
    """The company and the person of the newest login."""
    async with await psycopg.AsyncConnection.connect(os.environ["AUTH_DATABASE_URL"]) as db:
        found = await db.execute(
            """SELECT "tenantId"::text, "memberId"::text FROM auth."user"
                ORDER BY "isOwner" DESC, "createdAt" DESC LIMIT 1"""
        )
        row = await found.fetchone()
    if not row:
        sys.exit("Open the app and log in once, then there is a company to work for.")
    return row[0], row[1]


async def give_work(db: Connection, tenant: str, user: str) -> None:
    for slug, name, role, kind, task in WORK:
        await db.execute(
            "INSERT INTO agents (tenant_id, slug, name, role) VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (tenant, slug, name, role),
        )
        if kind == "chat":
            await db.execute(
                """INSERT INTO sessions (tenant_id, agent_id, user_id, title)
                   SELECT tenant_id, id, %s, 'Practice chat' FROM agents WHERE slug = %s ON CONFLICT DO NOTHING""",
                (user, slug),
            )
        await db.execute(
            """INSERT INTO runs (tenant_id, agent_id, session_id, kind, title, task, idempotency_key)
               SELECT a.tenant_id, a.id, s.id, %s, %s, %s, %s FROM agents a
                 LEFT JOIN sessions s ON s.agent_id = a.id AND s.user_id = %s AND s.closed_at IS NULL AND %s = 'chat'
                WHERE a.slug = %s""",
            (kind, re.split(r"[.?]", task)[0], task, f"practice:{uuid4()}", user, kind, slug),
        )
        print(f"{name} ({kind}): {task}")


async def main() -> None:
    tenant, user = await owner()
    async with make_pool(os.environ["APP_DATABASE_URL"]) as pool, as_tenant(pool, tenant) as db:
        await give_work(db, tenant, user)


if __name__ == "__main__":
    from worker import run

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    run(main())
