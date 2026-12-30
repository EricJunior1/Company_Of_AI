"""The Manager. For every message it does one of these (route.py decides which):

answer    from the chat, the company and the whiteboard
unclear   asks back
quick     a small job of its own: a few look-ups, or ONE action such as a draft
card      work with several steps: it calls add_card (card.py), and code does the rest

One call of `decide` is one step. What it needs to know about the steps before is in `run`, never in here.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from ..shared import loop
from ..shared.brain import Brain, MayNotThink
from ..shared.run import Decision, MayNotGoOn, Place, Run, ToolCall, ToolResult
from ..shared.tools import Caller, Policy, usable
from . import card as cards
from . import prompts
from .card import ADD_CARD, Card, Cards
from .route import Way, route

QUICK_CALLS = 8


class Manager:
    def __init__(self, policy: Policy, brain: Brain, whiteboard: Cards) -> None:
        self.policy, self.brain, self.whiteboard = policy, brain, whiteboard

    async def decide(self, run: Run) -> Decision:
        at = Caller(run.tenant_id, run.id, loop.turn_of(run), 0)
        try:
            summary, tools, answer, notes = await self.next(run, at)
        except MayNotThink as why:
            raise MayNotGoOn(str(why)) from why
        return Decision(summary, tools, answer, notes, at.spent.tokens_in, at.spent.tokens_out, at.spent.usd)

    async def use(self, run: Run, tool: str, input: dict[str, Any], at: Place) -> ToolResult:
        if tool != ADD_CARD:
            return await loop.use(self.policy, run, tool, input, at)
        card = Card.model_validate(input)
        await self.whiteboard.add(run, at.call_id, card)
        return ToolResult(f"Saved. “{card.title}” is on the whiteboard.")

    async def next(self, run: Run, at: Caller) -> tuple[str, list[ToolCall], str, dict[str, Any]]:
        """The line for the side panel, the tools to use now, the answer, and what to remember."""
        notes = loop.notes_of(run)
        if "missing" in notes:  # the cards are saved: no model is needed to say so
            return "Told you what is on the whiteboard", [], self.after_cards(run, notes["missing"]), {}
        # Looked up for every message, because an app can be connected or disconnected at any time
        run = replace(run, linked=notes["linked"] if "linked" in notes else await self.policy.linked(run.tenant_id))
        if notes:
            return await self.quick(run, at, notes["apps"], notes["looks_only"])

        way = await route(self.brain, at, run)
        if way.name in ("answer", "unclear"):
            order = prompts.ANSWER if way.name == "answer" else prompts.ASK_BACK
            said = (await self.brain.think(at, prompts.talk(run, order), most_out=300, model=run.model)).text.strip()
            if said.strip(". ") != prompts.LOOK:
                return "I can answer this right away" if way.name == "answer" else "Not clear yet, so I ask back", [], said, {}
            way = Way("quick", usable(run.linked), way.looks_only)  # the one who has to answer noticed that it must look first
        if way.name == "card":
            why = "Several things have to change" if way.several else "This takes several steps"
            return await self.card(run, at, f"{why}, so it becomes a card")
        return await self.quick(run, at, way.apps, way.looks_only)

    async def quick(self, run: Run, at: Caller, apps: list[str], looks_only: bool) -> tuple[str, list[ToolCall], str, dict[str, Any]]:
        used = loop.tools_used(run)
        tools = [
            tool for name, tool in loop.tools_of(self.policy, run, at).items()
            if loop.app_of(name) in apps and (loop.only_reads(name) or not looks_only)
        ]  # fmt: skip
        talk = loop.messages(run, prompts.quick(run, looks_only, QUICK_CALLS))
        reply = await self.brain.think(at, talk, tools, model=run.model)
        calls = loop.calls_in(reply)
        changed = [s for s in used if s.status == "done" and not loop.only_reads(s.tool or "")]
        changes = len(changed) + sum(not loop.only_reads(c.tool) for c in calls)
        too_big = changes > 1 or len(used) + len(calls) > QUICK_CALLS or prompts.TOO_BIG in reply.text

        if not too_big and calls:
            first = "A quick look, I do it myself" if looks_only else "A small job, I do it myself"
            return "Looked at that, now the next part" if used else first, calls, "", {"apps": apps, "looks_only": looks_only, "linked": run.linked}
        if not too_big:
            return "Put the answer together", [], reply.text.strip(), {}
        if looks_only:
            # A question never becomes a card: a card would write things nobody asked for. It is answered with what is there
            reply = await self.brain.think(at, [*talk, ("user", prompts.ENOUGH)], model=run.model)
            return "Put the answer together", [], reply.text.strip(), {}
        found = "\n".join(f"- {s.title}: {(s.output or '')[:1500]}" for s in used)
        return await self.card(run, at, "This is more than a small job, so it becomes a card", found)

    async def card(self, run: Run, at: Caller, why: str, found: str = "") -> tuple[str, list[ToolCall], str, dict[str, Any]]:
        reply = await self.brain.think(at, prompts.write_card(run, found), schema=cards.schema(), model=run.model)
        written, missing = cards.cards_from(json.loads(reply.text), run)
        if not written:
            return "This needs an app that is not connected", [], cards.tell([], [], missing), {}
        return why, [cards.call(c) for c in written], "", {"missing": missing}

    def after_cards(self, run: Run, missing: list[str]) -> str:
        steps = [s for s in run.steps if s.tool == ADD_CARD]
        saved = [Card.model_validate(s.input) for s in steps if s.status == "done"]
        lost = [str((s.input or {}).get("title")) for s in steps if s.status != "done"]
        return cards.tell(saved, lost, missing)
