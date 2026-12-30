"""The only way out: every tool call goes to server/policy. Contract: shared/policy.schema.json."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid5

import httpx
from pydantic import BaseModel

LONGEST_WAIT = 100  # seconds. Policy gives up on a provider before this
ASK_AGAIN = 2  # seconds, while the same call is still running


@dataclass(frozen=True)
class Caller:
    """For which step of which run. Comes from our own code, never from a model. Policy reads from the run which agent that is."""

    tenant_id: UUID
    run_id: UUID
    turn: int
    place: int


class Page(BaseModel):
    url: str
    title: str
    text: str
    date: str | None = None


class Answer(BaseModel):
    call_id: UUID
    provider: str | None = None
    usd: float
    pages: list[Page] = []
    data: Any = None


class NotDone(Exception):
    """The call was refused or failed. The text is written for the model."""


class NoAnswer(Exception):
    """Policy is down or broken, so nothing was decided. Not for the model, so tools let it through: the worker tries
    the step again, with the same call ids, and nothing is paid twice."""


class Policy:
    """One per process. Close it when the process ends."""

    def __init__(self, url: str, token: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.http = httpx.AsyncClient(
            base_url=url, headers={"authorization": f"Bearer {token}"}, timeout=LONGEST_WAIT, transport=transport
        )

    async def close(self) -> None:
        await self.http.aclose()

    async def call(self, caller: Caller, tool: str, args: dict[str, Any], tool_call_id: str, part: int = 0) -> Answer:
        """tool_call_id is the model's id for this tool call, and part counts the calls inside it. With the step they
        give the same call_id on a retry, so policy answers from what it saved and nothing is paid twice.
        The step is in it because some models start again at "call_1" every turn."""
        call_id = uuid5(caller.run_id, f"{caller.turn}:{caller.place}:{tool_call_id}:{part}")
        ids = {"call_id": str(call_id), "tenant_id": str(caller.tenant_id), "run_id": str(caller.run_id)}
        step = {"turn": caller.turn, "place": caller.place}
        while True:
            try:
                reply = await self.http.post("/v1/call", json={**ids, **step, "tool": tool, "args": args})
            except httpx.HTTPError as e:
                raise NoAnswer(f"the policy server can't be reached ({type(e).__name__})") from e
            if reply.is_success:
                return Answer.model_validate_json(reply.content)
            error, why = read_error(reply)
            if error in ("internal", "unauthorized"):
                raise NoAnswer(why)
            if error != "in_progress":
                raise NotDone(why)
            # The worker before us died during this call. Its answer is saved when it is ready
            await asyncio.sleep(ASK_AGAIN)


def read_error(reply: httpx.Response) -> tuple[str, str]:
    """The name and the message (`Error` in the contract). Anything else does not come from policy itself."""
    try:
        body = reply.json()
        return body["error"], body["message"]
    except (ValueError, KeyError, TypeError):
        return "internal", f"error {reply.status_code}"
