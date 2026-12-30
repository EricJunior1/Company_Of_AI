# agent/agents/tools

Every tool an agent can call. **Who has which tool: `shared/tools.json`.** That list is the only one; `server/policy`
reads it too and refuses anything else.

| File | What it does |
|---|---|
| `__init__.py` | `tools_for()`: the tools one agent gets, from its role and the app tools the founder left on |
| `policy.py` | Sends a call to `server/policy`, which holds the keys, checks the budget and writes it down |
| `search.py` | `search` (up to 5 topics at once: web, news, papers, patents) and `read_pages` (up to 5 at once) |
| `gmail.py` | `gmail_search` |
| `notion.py` | `notion_search`, `notion_read` |

A tool here never talks to the internet itself and never sees a key.

To add one: a line in `shared/tools.json`, a function here, and for a new kind of web search a function in
`server/policy/src/web.rs`.

Which sites did an agent look at? `SELECT created_at, tool, query, status, pages FROM web_calls ORDER BY created_at DESC;`
The row is there from the moment the search starts.
