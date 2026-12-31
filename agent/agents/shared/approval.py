"""An action that has to wait for the founder.

server/policy decides that it waits, and keeps exactly what would be sent. The tool then calls LangGraph's `interrupt`
(tools/app.py), which stops it in the middle, and `run` hands that to the worker as `Waits`. The worker saves it and
sleeps. After the founder's answer the same tool starts again from its beginning, as LangGraph does after an interrupt,
and policy lets the same call through or says why not.

There is no LangGraph checkpointer: the steps in our own database are the memory, so a chat is never kept twice, and
stays behind the walls between companies.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import TypedDict

from langchain_core.tools import BaseTool
from langgraph.graph import START, StateGraph

from .run import Waits

MOST_ABOUT = 5_000  # characters

# Some actions name only an id, and nobody can say yes to an id. This argument of the tool -> what to open for the founder
OPEN = {
    "draft_id": "gmail_read_draft",
    "email_id": "gmail_read",
    "thread_id": "gmail_read_thread",
    "document_id": "googledocs_about",
    "page_id": "notion_read",
    "row_id": "notion_read_row",
}


class Said(TypedDict, total=False):
    text: str


async def run(tool: Callable[[], Awaitable[str]], about: Callable[[], Awaitable[str]]) -> str:
    """The answer of the tool. Raises Waits when the founder has to accept it first."""

    async def act(_: Said) -> Said:
        return {"text": await tool()}

    graph = StateGraph(Said).add_node("act", act).add_edge(START, "act").compile()
    done = await graph.ainvoke({}, version="v2")
    if done.interrupts:
        raise Waits(done.interrupts[0].value["seconds"], await about())
    return str(done.value["text"])


async def look(tools: Mapping[str, BaseTool], args: Mapping[str, object], call_id: str) -> str:
    """What is behind the id, read by our code from the app itself. Never the words of the model. Empty: not known."""
    for name, opens in OPEN.items():
        if args.get(name) and opens in tools:
            try:
                call = {"type": "tool_call", "id": f"{call_id}:about", "name": opens, "args": {name: args[name]}}
                text = str((await tools[opens].ainvoke(call)).content)
            except Exception:  # the founder still sees the action itself
                return ""
            return "" if text.startswith("FAILED") else text.split("\n", 1)[-1][:MOST_ABOUT]  # without our warning for models
    return ""
