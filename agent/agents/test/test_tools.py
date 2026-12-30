"""The tools agents get, against a fake policy server. Free, no network, no model.

    uv run pytest test_tools.py
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from agent_runtime.tools import LIST, Caller, Policy, names_for, tools_for
from agent_runtime.tools.policy import NoAnswer


class FakePolicy:
    """Answers like server/policy and remembers what it was asked."""

    def __init__(self, delay: float = 0) -> None:
        self.asked: list[dict] = []
        self.delay, self.running, self.most_at_once = delay, 0, 0

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        call = json.loads(request.content)
        self.asked.append(call)
        self.running += 1
        self.most_at_once = max(self.most_at_once, self.running)
        await asyncio.sleep(self.delay)
        self.running -= 1
        what = call["args"].get("query") or call["args"].get("url") or ""
        if "broken" in what:
            return httpx.Response(502, json={"error": "provider_error", "message": "tavily did not answer"})
        text = "word " * 4000 if "url" in call["args"] else "C"
        pages = [{"url": f"https://a.org/{call['tool']}", "title": "T", "text": text}]
        return httpx.Response(200, json={"call_id": call["call_id"], "usd": 0.008, "pages": pages})


def use(fake, role="Researcher", apps=None, caller=None):
    policy = Policy("http://policy", "t", transport=httpx.MockTransport(fake))
    caller = caller or Caller(tenant_id=uuid4(), run_id=uuid4(), turn=1, place=1)
    return {t.name: t for t in tools_for(policy, caller, role, apps or {})}


def run(tool, args, call_id="call_1"):
    message = asyncio.run(tool.ainvoke({"type": "tool_call", "id": call_id, "name": tool.name, "args": args}))
    return message.content


def topics(*queries, **kw):
    return {"topics": [{"query": q, "source": "web", **kw} for q in queries]}


def test_five_topics_run_at_the_same_time():
    fake = FakePolicy(delay=0.05)
    run(use(fake)["search"], topics("aa", "bb", "cc", "dd", "ee"))
    assert (len(fake.asked), fake.most_at_once) == (5, 5)


def test_each_topic_goes_to_its_own_source():
    fake = FakePolicy()
    text = run(use(fake)["search"], {"topics": [
        {"query": "solid state battery", "source": s} for s in ("web", "news", "papers", "patents")]})
    assert [c["tool"] for c in fake.asked] == ["search_web", "search_news", "search_papers", "search_patents"]
    assert "https://a.org/search_patents" in text


def test_one_failure_does_not_lose_the_others():
    text = run(use(FakePolicy())["search"], topics("fine", "broken"))
    assert "https://a.org/search_web" in text and "FAILED: tavily did not answer" in text


def test_the_same_question_is_paid_once():
    fake = FakePolicy()
    run(use(fake)["search"], topics("Pune dentists", "pune  dentists"))
    assert len(fake.asked) == 1


def test_a_retry_uses_the_same_call_ids():
    fake, caller = FakePolicy(), Caller(tenant_id=uuid4(), run_id=uuid4(), turn=1, place=1)
    for call_id in ("call_1", "call_1", "call_2"):
        run(use(fake, caller=caller)["search"], topics("aa", "bb"), call_id)
    ids = [c["call_id"] for c in fake.asked]
    assert set(ids[0:2]) == set(ids[2:4]) and len(set(ids)) == 4


def test_a_call_that_is_still_running_is_waited_for(monkeypatch):
    """A worker died in the middle of a search. The next one asks again with the same id while the first still runs."""
    monkeypatch.setattr("agent_runtime.tools.policy.ASK_AGAIN", 0)
    fake, asked = FakePolicy(), []

    async def busy_at_first(request):
        asked.append(json.loads(request.content)["call_id"])
        if len(asked) < 3:
            return httpx.Response(409, json={"error": "in_progress", "message": "this call is still running"})
        return await fake(request)

    assert "https://a.org/search_web" in run(use(busy_at_first)["search"], topics("aa"))
    assert len(asked) == 3 and len(set(asked)) == 1


@pytest.mark.parametrize("trouble", [
    httpx.ConnectError("refused"), httpx.ReadTimeout("slow"), httpx.Response(503, text="proxy"),
    httpx.Response(500, json={"error": "internal", "message": "something went wrong on our side"})])
def test_when_policy_is_down_the_step_is_tried_again_and_the_model_never_hears_of_it(trouble):
    async def broken(request):
        if isinstance(trouble, Exception):
            raise trouble
        return trouble

    with pytest.raises(NoAnswer):  # the worker tries a step again on any error it does not know
        run(use(broken)["search"], topics("aa"))


def test_a_refusal_is_told_to_the_model():
    async def refuses(request):
        return httpx.Response(403, json={"error": "refused", "message": "the founder has paused all agents"})

    assert "FAILED: the founder has paused all agents" in run(use(refuses)["search"], topics("aa"))


def test_a_model_that_reuses_its_ids_gets_a_new_call_every_turn():
    fake, run_id = FakePolicy(), uuid4()
    for turn in (1, 2):
        run(use(fake, caller=Caller(tenant_id=uuid4(), run_id=run_id, turn=turn, place=1))["search"], topics("aa"), "call_1")
    assert len({c["call_id"] for c in fake.asked}) == 2


@pytest.mark.parametrize("args", [topics(*"abcdef"), topics(), topics("ok", source="patents"),
                                  {"topics": [{"query": "no source"}]}])
def test_the_model_cannot_ask_for_too_much(args):
    fake = FakePolicy()
    tool = use(fake, role="GTM")["search"]  # GTM has no patents
    with pytest.raises(Exception, match="(?i)validation"):
        run(tool, args)
    assert fake.asked == []


def test_long_pages_share_the_room():
    text = run(use(FakePolicy())["read_pages"], {"urls": [f"https://a.org/{i}" for i in range(5)]})
    assert len(text) < 32_000 and text.count("[cut") == 5


def test_an_agent_only_sees_what_it_may_use():
    assert set(use(FakePolicy())) == {"search", "read_pages"}
    assert set(use(FakePolicy(), apps={"gmail": ["gmail_search"]})) == {"search", "read_pages", "gmail_search"}
    assert set(use(FakePolicy(), role="Manager", apps={"gmail": []})) == {"search", "read_pages", "notion_search", "notion_read"}
    assert not names_for("Manager", {}) & {"gmail_draft", "gmail_send", "gmail_trash"}  # only reading is built


def test_every_tool_on_the_list_has_its_file():
    folder = Path(__file__).resolve().parents[1] / "tools"
    for tool in json.loads(LIST.read_text(encoding="utf-8"))["tools"]:
        assert (folder / tool["file"]).exists(), tool["name"]
