"""What an agent is to the worker. The practice agent is one, the Manager will be the next."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol
from uuid import UUID


@dataclass(frozen=True)
class ToolCall:
    title: str  # what the side panel shows: "Search the web"
    tool: str
    input: dict[str, Any]


@dataclass(frozen=True)
class Decision:
    """What the agent wants next: tools (they run at the same time) or, without any, its final answer."""

    summary: str  # one short line for the side panel. Never the model's raw reasoning
    tools: list[ToolCall] = field(default_factory=list)
    answer: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    usd: float = 0.0


@dataclass(frozen=True)
class ToolResult:
    output: str
    links: list[dict[str, str]] = field(default_factory=list)  # [{title, url}], every exact address


@dataclass(frozen=True)
class PastStep:
    turn: int
    place: int
    tool: str | None
    status: str
    output: str | None


@dataclass(frozen=True)
class Run:
    tenant_id: UUID
    id: UUID
    agent_id: UUID
    role: str
    task: str
    steps: list[PastStep]


@dataclass(frozen=True)
class Place:
    """Which step of the run a tool call belongs to. server/policy asks for it."""

    call_id: UUID  # the same when the step is tried again
    turn: int
    place: int


class ToolFailed(Exception):
    """The tool answered that it did not work. The agent sees the reason and decides what to do."""


class Agent(Protocol):
    async def decide(self, run: Run) -> Decision: ...

    async def use(self, run: Run, tool: str, input: dict[str, Any], at: Place) -> ToolResult:
        """Can be called twice for the same step, then with the same `at`. Raise ToolFailed for what the agent should
        hear. After any other error the worker tries the step again, for example when policy is down."""
