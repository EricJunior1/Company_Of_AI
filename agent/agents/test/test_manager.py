"""What the Manager does with each kind of message. The model is made up, so this is free.

    uv run pytest test_manager.py
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from agent_runtime.manager import Manager
from agent_runtime.manager.card import in_time
from agent_runtime.shared.brain import Choice, MayNotThink
from agent_runtime.shared.loop import links_in
from agent_runtime.shared.run import Decision, MayNotGoOn, PastStep, Place, Run
from agent_runtime.team import Team
from langchain_core.messages import AIMessage

ASKED = datetime(2026, 12, 30, 20, 0, tzinfo=ZoneInfo("Asia/Kolkata"))


def sure(value: str) -> Choice:
    return Choice(value, {value: 0.95})


class FakeBrain:
    """judge answers with `way`; think gives the next of `replies`, and keeps what it was asked."""

    def __init__(self, way: str, replies: list, orders: float = 0.9, changes: str = "one", app: float = 0.9) -> None:
        self.way, self.replies, self.orders, self.changes, self.app = way, replies, orders, changes, app
        self.asked: list = []
        self.tools: list = []

    async def judge(self, at, about, questions):
        return {"way": sure(self.way), "changes": sure(self.changes), "size": sure("little"), "orders": self.orders,
                "vague": 0.0, "gmail": self.app, "notion": 0.0, "web": 0.0, "needs_chat": 0.0}  # fmt: skip

    async def think(self, at, messages, tools=(), most_out=0, schema=None, model=""):
        self.asked.append(messages)
        self.tools.append([t.name for t in tools])
        return self.replies.pop(0)


class FakePolicy:
    """Only knows what is connected. The tools are never called: `play` has their answers."""

    def __init__(self, linked: dict[str, str] | None) -> None:
        self.now = linked

    async def linked(self, tenant_id):
        return self.now


class Paper:
    def __init__(self) -> None:
        self.cards = {}

    async def add(self, run, call_id, card):
        self.cards[call_id] = card


def wants(*calls) -> AIMessage:
    return AIMessage("", tool_calls=[{"id": f"x{i}", "name": n, "args": a} for i, (n, a) in enumerate(calls)])


BOTH = {"gmail": "connected", "notion": "connected"}


def play(brain: FakeBrain, text: str, outputs: dict | None = None, linked: dict | None = BOTH) -> tuple[list[Decision], Paper]:
    """Does what the worker does: decide, use the tools, save, decide again. A new Manager for every step, as after a crash."""
    paper, steps, decisions, id = Paper(), [], [], uuid4()

    async def go():
        for turn in range(1, 12):
            now = PastStep(turn, 0, None, "running", None)
            run = Run(uuid4(), id, uuid4(), "Manager", text, [*steps, now], name="ROX", asked_at=ASKED)
            manager = Manager(FakePolicy(linked), brain, paper)
            decision = await manager.decide(run)
            decisions.append(decision)
            steps.append(PastStep(turn, 0, None, "done", None, decision.summary, json.loads(json.dumps(decision.notes))))
            if not decision.tools:
                return
            for place, call in enumerate(decision.tools, 1):
                if call.tool == "add_card":
                    output = (await manager.use(run, call.tool, call.input, Place(uuid4(), turn, place))).output
                else:
                    output = (outputs or {}).get(call.tool, "nothing")
                status = "failed" if output.startswith("FAILED") else "done"
                steps.append(PastStep(turn, place, call.tool, status, output, call.title, call.input))

    asyncio.run(go())
    return decisions, paper


PLAN = {"not_connected": [], "cards": [{"title": "Leads board updated", "for_role": "GTM", "goal": "Read the replies and update the board.",
        "done_when": ["Every lead who replied has a new status"], "deadline": "2027-01-01"}]}  # fmt: skip


def test_an_answer_uses_no_tool():
    brain = FakeBrain("answer", [AIMessage("All good here.")], app=0.0)
    decisions, _ = play(brain, "How are you?")
    assert [d.answer for d in decisions] == ["All good here."] and brain.tools == [[]]


def test_a_card_is_one_tool_call_and_code_says_the_rest():
    brain = FakeBrain("card", [AIMessage(json.dumps(PLAN))], changes="several")
    (first, last), paper = play(brain, "Update the board with all replies until Friday")
    assert [c.tool for c in first.tools] == ["add_card"] and first.summary == "Several things have to change, so it becomes a card"
    assert len(paper.cards) == 1 and len(brain.asked) == 1  # the model was asked once, for the details
    assert last.answer == "I put “Leads board updated”, due Friday 1 January, on the whiteboard. Nobody has started on it yet."


def test_a_part_that_is_not_connected_is_left_out_and_said():
    plan = json.loads(json.dumps(PLAN)) | {"not_connected": [{"app": "HubSpot", "part": "sync the CRM"}, {"app": "Gmail", "part": "x"}]}
    plan["cards"][0]["done_when"].append("HubSpot has the same status")
    (_, last), paper = play(FakeBrain("card", [AIMessage(json.dumps(plan))]), "Update the board and HubSpot")
    (card,) = paper.cards.values()
    assert card.done_when == PLAN["cards"][0]["done_when"] and "HubSpot: sync the CRM" in card.goal
    assert "The HubSpot part has to wait, because HubSpot is not connected." in last.answer and "Gmail" not in last.answer


def test_it_is_told_what_is_connected_now_and_nothing_else():
    def told(way: str, linked: dict | None) -> str:
        reply = json.dumps(PLAN) if way == "card" else "Ok."
        brain = FakeBrain(way, [AIMessage(reply)], app=0.0)
        play(brain, "Can you check my HubSpot?", linked=linked)
        first = brain.asked[0][0]
        return first[1] if isinstance(first, tuple) else first.content

    for way in ("answer", "quick", "card"):
        none = told(way, {})
        assert "connected right now: none" in none and "gmail" not in none.lower() and "notion" not in none.lower()
        some = told(way, {"hubspot": "connected", "gmail": "expired"})
        assert "connected right now: hubspot." in some and "no tools for it yet, so you can't open it: hubspot" in some
        assert "reconnect it under Connections: gmail" in some
        assert "could not be looked up" in told(way, None)


def test_it_gets_no_tools_of_an_app_that_is_not_connected():
    brain = FakeBrain("quick", [AIMessage("Gmail is not connected.")])
    play(brain, "Any new emails?", linked={"notion": "connected"})
    assert not [name for name in brain.tools[0] if name.startswith("gmail")]


def test_a_newly_connected_app_is_no_longer_missing():
    plan = PLAN | {"not_connected": [{"app": "Google Calendar", "part": "the meetings"}]}
    (_, last), _ = play(FakeBrain("card", [AIMessage(json.dumps(plan))]), "Plan the week", linked={"googlecalendar": "connected"})
    assert "not connected" not in last.answer


def test_a_card_that_can_not_be_done_at_all_is_not_written():
    plan = {"not_connected": [{"app": "Slack", "part": "post it"}], "cards": []}
    (only,), paper = play(FakeBrain("card", [AIMessage(json.dumps(plan))]), "Post it in Slack everywhere")
    assert not paper.cards and only.answer == "This has to wait, because Slack is not connected."


def test_nothing_is_lost_when_the_model_writes_no_card():
    _, paper = play(FakeBrain("card", [AIMessage(json.dumps({"not_connected": [], "cards": []}))]), "Clean everything up")
    assert [c.goal for c in paper.cards.values()] == ["Clean everything up"]


def test_a_quick_job_looks_acts_once_and_answers():
    replies = [wants(("gmail_find_contact", {"query": "Joshan"})), wants(("gmail_draft", {"to": ["j@x.example"], "subject": "Today", "body": "Hi"})), AIMessage("The draft is ready.")]
    brain = FakeBrain("quick", replies)
    decisions, paper = play(brain, "Draft an email to Joshan", {"gmail_draft": "DONE: draft written."})
    assert [[c.tool for c in d.tools] for d in decisions] == [["gmail_find_contact"], ["gmail_draft"], []]
    assert decisions[-1].answer == "The draft is ready." and not paper.cards
    assert [m.type for m in brain.asked[-1]] == ["system", "human", "ai", "tool", "ai", "tool"]  # built again from the steps
    assert decisions[0].tools[0].title.endswith(": Joshan")


def test_two_changes_are_too_much_for_a_quick_job_and_none_is_done():
    two = wants(("gmail_draft", {"to": ["a@x.example"]}), ("gmail_draft", {"to": ["b@x.example"]}))
    decisions, paper = play(FakeBrain("quick", [two, AIMessage(json.dumps(PLAN))]), "Draft to Asha and to Ben")
    assert [c.tool for c in decisions[0].tools] == ["add_card"] and len(paper.cards) == 1


def test_a_failed_change_may_be_tried_again():
    draft = ("gmail_draft", {"to": ["a@x.example"]})
    decisions, _ = play(FakeBrain("quick", [wants(draft), wants(draft), AIMessage("Not done.")]), "Draft it", {"gmail_draft": "FAILED: no"})
    assert [len(d.tools) for d in decisions] == [1, 1, 0]


def test_a_question_gets_no_tool_that_changes_something_and_never_becomes_a_card():
    many = wants(*[("gmail_search", {"query": str(i)}) for i in range(9)])
    brain = FakeBrain("quick", [many, AIMessage("What I found.")], orders=0.1)
    decisions, paper = play(brain, "Did anyone write?")
    assert decisions[-1].answer == "What I found." and not paper.cards
    assert "gmail_search" in brain.tools[0] and not {"gmail_draft", "gmail_send"} & set(brain.tools[0])


def test_it_looks_when_the_answer_is_not_known():
    brain = FakeBrain("answer", [AIMessage("LOOK"), wants(("notion_search", {"query": "refunds"})), AIMessage("14 days.")], app=0.0)
    decisions, _ = play(brain, "What do we say about refunds?")
    assert decisions[-1].answer == "14 days."


def test_no_money_ends_the_run():
    class Poor(FakeBrain):
        async def judge(self, at, about, questions):
            raise MayNotThink("today's budget is used up")

    with pytest.raises(MayNotGoOn, match="budget"):
        play(Poor("answer", []), "Hello")


def test_a_role_without_an_agent_answers_plainly():
    run = Run(uuid4(), uuid4(), uuid4(), "GTM", "Hello Sara!", [])
    assert "Manager" in asyncio.run(Team({}).decide(run)).answer


def test_deadlines():
    assert in_time("2026-12-31", ASKED) == "2026-12-31T23:59:00+05:30"
    assert in_time("2026-12-31T17:00", ASKED) == "2026-12-31T17:00:00+05:30"
    assert [in_time(x, ASKED) for x in ("", "soon", "2025-01-01")] == ["", "", ""]


def test_pages_become_links():
    text = "note\n## web: x\n- A page (2026)\n  https://a.example/1\n  text\n## Other\nhttps://b.example\nmore"
    assert links_in(text) == [{"title": "A page (2026)", "url": "https://a.example/1"}, {"title": "Other", "url": "https://b.example"}]
