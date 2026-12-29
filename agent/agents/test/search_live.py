"""One real question, answered by a real agent with real searches. This one costs money: about 5 searches, 1 page
and 2-3 calls to GPT-6 Luna. Everything else about search is tested for free in test_tools.py and server/policy.

    uv run search_live.py            needs server/policy running and a Researcher's run with a tool step (turn 1, place 1) that is active:
    TENANT_ID, RUN_ID, POLICY_URL  from the environment; keys and POLICY_TOKEN from .env

It can't run away: at most 1 search call (5 topics), 1 read_pages call and 4 model calls. Results are at the bottom.
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path
from uuid import UUID

from agent_runtime.tools import Caller, Policy, tools_for
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_openai import ChatOpenAI

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
sys.stdout.reconfigure(encoding="utf-8")

PROMPT = """You are the researcher of a startup. Look everything up in one search call, open at most 2 pages if you
need a number that the extracts don't show, then answer in under 200 words. Put the exact address after every fact.
Say what you could not find."""
QUESTION = """We sell appointment software to dental clinics in India. I need five things:
1. what Practo Ray costs a clinic, 2. news from the last 60 days about dental or clinic software in India,
3. research papers on predicting patient no-shows, 4. patents on predicting appointment no-shows,
5. what a WhatsApp Business utility message costs in India."""


async def main() -> None:
    policy = Policy(os.environ.get("POLICY_URL", "http://127.0.0.1:8090"), os.environ["POLICY_TOKEN"])
    caller = Caller(UUID(os.environ["TENANT_ID"]), UUID(os.environ["RUN_ID"]), turn=1, place=1)
    agent = create_agent(
        ChatOpenAI(model="gpt-6-luna", use_responses_api=True, reasoning={"effort": "none"}, timeout=60, max_retries=1),
        tools_for(policy, caller, "Researcher", {}),
        system_prompt=PROMPT,
        middleware=[
            ModelCallLimitMiddleware(run_limit=4),
            ToolCallLimitMiddleware(tool_name="search", run_limit=1),
            ToolCallLimitMiddleware(tool_name="read_pages", run_limit=1),
        ],
    )
    begun = time.perf_counter()
    result = await agent.ainvoke({"messages": [("user", QUESTION)]})
    await policy.close()

    tokens_in = tokens_out = 0
    for m in result["messages"]:
        usage = getattr(m, "usage_metadata", None) or {}
        tokens_in, tokens_out = tokens_in + usage.get("input_tokens", 0), tokens_out + usage.get("output_tokens", 0)
        for call in getattr(m, "tool_calls", None) or []:
            print("TOOL", call["name"], call["args"])
    print(f"\n{result['messages'][-1].text}\n\n{time.perf_counter() - begun:.1f} s, {tokens_in} tokens in, {tokens_out} out")


if __name__ == "__main__":
    asyncio.run(main())


# =====================================================================================
# RESULTS (newest last). Search costs are list prices; the free plans we used paid nothing extra.
# =====================================================================================
#
# 2026-12-28  First run, gpt-6-luna, effort none. One question with 5 parts. 24.0 s in all, 26,940 tokens in, 760 out.
#   Cost: 5 searches $0.040 + 1 page $0.002 + model about $0.003 (ESTIMATE from the prices in agent.py) = about $0.045.
#   Speed: the 5 searches started within 60 ms of each other and took 1.0 to 1.5 s each. 2 pages at once: 1.5 and 3.4 s.
#   Quality, read by hand, facts not checked against other sources: Practo price, 2 papers and 1 patent found with
#   addresses. Recent news: none found, and it said so. WhatsApp price: sources disagreed, and it said so.
#   What went wrong:
#     - it searched everything on "web", because that was the default, and never used news, papers or patents
#     - it thought it was April 2026, so it searched for old news
#     - 1 of 2 pages did not open (nature.com, 503)
#   Fixed: the source has no default any more, and the tool says today's date.
#
# 2026-12-28  After the fix. 1 model call with a fake policy: the same question went to web, news (60 days), papers,
#   patents and web. The answer to the whole question was NOT run again, to save credits.
#   Then one real call to each source the first run missed, results 3, $0.041 in all:
#     news     Tavily   0.9 s   3 results, all dated inside the 60 days, but company blogs, not real news
#     patents  SerpApi  3.4 s   3 real patents, about scheduling, none exactly about no-shows
#     papers   backup  16.3 s   arXiv gave nothing. Tavily on arxiv.org answered with 3 versions of one paper
#   arXiv by hand: one timeout after 40 s, then "Rate exceeded" twice. So arXiv itself has NEVER answered our code with
#   results, only in tests. Now the backup takes over after 10 s and versions of one paper count once (tested for free).
