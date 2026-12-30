# agent/agents/shared/tools

Every tool an agent can call. **Who has which tool: `shared/tools.json`.** That list is the only one; `server/policy`
reads it too and refuses anything else.

| File | What it does |
|---|---|
| `__init__.py` | `tools_for()`: the tools one agent gets, from its role and the app tools the founder left on |
| `policy.py` | Sends a call to `server/policy`, which holds the keys, checks the budget and writes it down |
| `search.py` | `search` (up to 5 topics at once: web, news, papers, patents) and `read_pages` (up to 5 at once) |
| `app.py` | What Gmail and Notion have in common: asking policy, the warning in front of texts from outside, and what a change answers |
| `gmail.py` | 21 tools: search, read, drafts, send, reply, forward, labels, trash |
| `notion.py` | 21 tools: search, pages, blocks, comments, databases and their rows |
| `notion_format.py` | Turns Notion's nested JSON into short text for a model, and values back into Notion's form |

A tool here never talks to the internet itself and never sees a key.

A change answers `DONE: …` only when the app said so, and `FAILED: …` with the reason otherwise. An agent can't tell
them apart by guessing, so nothing else may start with these words. Every model call goes through `../brain.py`, which
asks policy first.

Does every tool still work? `cd agent/agents/test; uv run agent_harness/apps_live.py` calls all 42, free: Notion for
real inside one test page that it throws away, Gmail against a made-up mailbox. With `gmail` behind it, the real Gmail:
it writes only to your own address.

To add one: a line in `shared/tools.json`, a function here, and for a new kind of web search a function in
`server/policy/src/web.rs`.

Which sites did an agent look at? `SELECT created_at, tool, query, status, pages FROM web_calls ORDER BY created_at DESC;`
The row is there from the moment the search starts.
