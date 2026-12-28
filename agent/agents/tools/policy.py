"""The only way out: every tool call goes to server/policy. Contract: shared/policy.schema.json."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid5

import httpx
from pydantic import BaseModel

LONGEST_WAIT = 100  # seconds. Policy gives up on a provider before this


@dataclass(frozen=True)
class Caller:
    """Who is asking and for which work. Comes from our own code, never from a model."""

    tenant_id: UUID
    agent_id: UUID
    card_id: UUID | None = None
    job_id: UUID | None = None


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


class Policy:
    """One per process. Close it when the process ends."""

    def __init__(self, url: str, token: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.http = httpx.AsyncClient(
            base_url=url, headers={"authorization": f"Bearer {token}"}, timeout=LONGEST_WAIT, transport=transport
        )

    async def close(self) -> None:
        await self.http.aclose()

    async def call(self, caller: Caller, tool: str, args: dict[str, Any], tool_call_id: str, part: int = 0) -> Answer:
        """tool_call_id is the model's id for this tool call, and part counts the calls inside it. Together they
        give the same call_id on a retry, so policy answers from what it saved and nothing is paid twice."""
        call_id = uuid5(caller.agent_id, f"{caller.card_id or caller.job_id}:{tool_call_id}:{part}")
        body = {
            "call_id": call_id,
            "tenant_id": caller.tenant_id,
            "agent_id": caller.agent_id,
            "card_id": caller.card_id,
            "job_id": caller.job_id,
        }
        ids = {name: str(value) for name, value in body.items() if value}
        try:
            reply = await self.http.post("/v1/call", json={**ids, "tool": tool, "args": args})
        except httpx.HTTPError as e:
            raise NotDone(f"the policy server can't be reached ({type(e).__name__})") from e
        if reply.is_success:
            return Answer.model_validate_json(reply.content)
        try:
            why = reply.json()["message"]
        except (ValueError, KeyError, TypeError):
            why = f"error {reply.status_code}"
        raise NotDone(why)
