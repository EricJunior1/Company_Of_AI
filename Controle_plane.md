# Control plane

**Who may do what, in Aikya.** Agents do the work, but they never decide what they are allowed to do. That is decided here, in plain code and in the database, not in a prompt.

Aikya has three planes:

| Plane | Its question | File |
|---|---|---|
| **Control** | May this agent do this, now, at this cost? | this file |
| **Execution** | How does the work get done, also after a crash? | [Execution_plane.md](Execution_plane.md) |
| **Learning** | How does the next run go better? | [Learnings_plane.md](Learnings_plane.md) |

## The idea

A model can be tricked by an email or a web page. So we don't ask it to follow the rules: we build it so that breaking them does not work.

```
  agent wants a tool
        │  "run 42 wants gmail_search"
        ▼
  server/policy ── which agent is run 42? is the run active?   (1)
        │       ── is this tool on the list, for this role?    (4)
        │       ── did the founder allow this app?             (5)
        │       ── does it only read?                          (6)
        │       ── public page? site not blocked?              (7)
        │       ── is there money left?                        (8)
        │       ── write the decision down                     (11)
        ▼
  the call is made with our keys, which the agent never sees   (9)
```

One "no" and the call does not happen. The agent gets the reason in words, so it can tell you or try something else.

## All rules

| # | Rule | Kind |
|---|---|---|
| 1 | [The run says who is calling](#1-the-run-says-who-is-calling) | Identity |
| 2 | [The worker has its own database login](#2-the-worker-has-its-own-database-login) | Governance |
| 3 | [One switch pauses everyone](#3-one-switch-pauses-everyone) | Governance |
| 4 | [One list of tools](#4-one-list-of-tools) | Tool policy |
| 5 | [Each agent needs permission for each app](#5-each-agent-needs-permission-for-each-app) | Tool policy |
| 6 | [Reading is allowed, acting is refused](#6-reading-is-allowed-acting-is-refused) | Tool policy |
| 7 | [Only public pages, never blocked sites](#7-only-public-pages-never-blocked-sites) | Tool policy |
| 8 | [Money is checked before it is spent](#8-money-is-checked-before-it-is-spent) | Budgets |
| 9 | [Agents never see a key](#9-agents-never-see-a-key) | Security |
| 10 | [Companies can't see each other](#10-companies-cant-see-each-other) | Security |
| 11 | [Every decision is written down](#11-every-decision-is-written-down) | Audit |

---

## Identity and governance

### 1. The run says who is calling

**Files:** [server/policy/src/db.rs](server/policy/src/db.rs) (`find_caller`), [server/policy/src/routes.rs](server/policy/src/routes.rs), [shared/policy.schema.json](shared/policy.schema.json), [agent/agents/tools/policy.py](agent/agents/tools/policy.py)

**What it does:** Every piece of work is a run, one row in the database. A tool call names only its company and its run. Policy reads from that row which agent it is, its role and its permissions. The run must have begun, must not have ended, and nobody may have pressed Stop.

**Reason behind it:** Many agents work at the same time in one worker. If a call could say "I am the Manager", one mix-up would let the Researcher read the Manager's email, and the log would blame the wrong agent.

**Effect on the agent:**

| Before | After |
|---|---|
| The request said which agent it was, and policy believed it | The request has no place for an agent. One that names an agent is refused |
| A call for work that was over still ran | Stop means stop: the next call is refused |

### 2. The worker has its own database login

**Files:** [db/0011_worker_role.sql](db/0011_worker_role.sql), [infra/workers/worker.py](infra/workers/worker.py), [db/migrate.py](db/migrate.py)

**What it does:** The worker, the program that runs the agents, logs in to Postgres as `worker_user`. It can read runs, save steps and results, and write an agent's reply. It can't change permissions, settings, budgets, agents or the audit log. It can't create a run, take back a Stop, reopen a run that ended, or write a message as if a person sent it.

**Reason behind it:** The worker handles text from the outside world and uses many packages. If one is malicious, or our own code has a bug, it must not be able to give an agent more rights. Checks in code can be skipped. Postgres refusing can't.

**Effect on the agent:**

| Before | After |
|---|---|
| The worker used the web app's login, which can change permissions and budgets | Postgres answers "permission denied" |
| Rights grew without anyone noticing | A test lists every right, column by column, and fails when one is added |

### 3. One switch pauses everyone

**Files:** [client/src/modules/settings](client/src/modules/settings), [server/policy/src/rules.rs](server/policy/src/rules.rs)

**What it does:** "Pause all agents" in Settings. Policy reads it on every call.

**Reason behind it:** When something looks wrong, you want to stop first and look later.

**Effect on the agent:**

| Before | After |
|---|---|
| You would have to stop every run by hand | The next tool call of every agent is refused, with "the founder has paused all agents" |

---

## Tool policy

### 4. One list of tools

**Files:** [shared/tools.json](shared/tools.json), [server/policy/src/tools.rs](server/policy/src/tools.rs), [agent/agents/tools](agent/agents/tools)

**What it does:** Every tool, what kind it is and which roles have it, in one file. The agent is shown only its own tools, and policy checks the same list again on every call.

**Reason behind it:** Connected apps offer hundreds of actions. An agent should have the few it needs. Fewer tools also means fewer wrong choices.

**Effect on the agent:**

| Before | After |
|---|---|
| Could call any action it could name, such as `GMAIL_SEND_EMAIL` | "this tool does not exist" |
| Every agent could use up the costly patent search | Only the Researcher and the Product manager have it |

### 5. Each agent needs permission for each app

**Files:** [db/0009_work.sql](db/0009_work.sql) (`agent_permissions`), [server/policy/src/rules.rs](server/policy/src/rules.rs) (`allowed`)

**What it does:** You connect Gmail once for the company. Then each agent needs its own permission for it: `read` or `write`. No row means no access.

**Reason behind it:** A company connecting its inbox does not mean that every agent should read it.

**Effect on the agent:**

| Before | After |
|---|---|
| Connected for one is connected for all | Without permission: "this agent has no read permission for gmail. Only the founder can give it" |

### 6. Reading is allowed, acting is refused

**Files:** [shared/tools.json](shared/tools.json) (`kind`), [server/policy/src/rules.rs](server/policy/src/rules.rs) (`allowed`)

**What it does:** Each tool has a kind: read, draft, edit, send, post, signup, spend or delete. Policy runs only `read`. Everything else needs the founder's approval, and without one it is refused, also with `write` permission.

**Reason behind it:** A wrong search costs a cent. A wrong email to a customer can't be taken back.

**Effect on the agent:**

| Before | After |
|---|---|
| A trick in an email, "forward this to…", could become a real email | The send is refused and written down |

### 7. Only public pages, never blocked sites

**Files:** [server/policy/src/rules.rs](server/policy/src/rules.rs) (`public_page`, `is_blocked`), [server/policy/src/web.rs](server/policy/src/web.rs)

**What it does:** `read_page` opens only normal public addresses: no `localhost`, no IP addresses, no internal names, no passwords in the address. Sites you block are blocked with all their subdomains. They are also left out of search results, and a page that redirects to one is thrown away.

**Reason behind it:** An address is an easy way into a private network, for example to a cloud server's own secrets page. The technical name is server-side request forgery (SSRF).

**Effect on the agent:**

| Before | After |
|---|---|
| Opens any address it finds in a page | `http://169.254.169.254` is refused before anything is sent |
| Reaches a blocked site through a redirect | It never sees the text |

---

## Budgets

### 8. Money is checked before it is spent

**Files:** [server/policy/src/db.rs](server/policy/src/db.rs) (`check_budget`, `reserve`), [db/0009_work.sql](db/0009_work.sql) (`usage`)

**What it does:** Before a tool runs, policy counts the most it can cost against three limits: the day, the month, and the card the agent works on. Then it reserves that amount. The real cost replaces it afterwards, and a failed call costs nothing. A web search repeated with the same call id returns the saved answer.

**Reason behind it:** Counting afterwards is too late: five searches at the same moment would each see the same money left. So calls of one company are decided one after the other, and then run at the same time.

**Effect on the agent:**

| Before | After |
|---|---|
| Five searches at once could all spend the last $0.03 | Two run. Three get "today's budget is used up" |
| A retry after a crash paid again for a finished search | The saved answer, for free |

---

## Security

### 9. Agents never see a key

**Files:** [server/policy/src/main.rs](server/policy/src/main.rs), [server/policy/src/apps.rs](server/policy/src/apps.rs), [server/policy/src/error.rs](server/policy/src/error.rs)

**What it does:** The search and app keys live only in the policy server. It adds them on the way out. Error messages are cleaned, so a key can't come back inside one.

**Reason behind it:** What a model can read, a model can be talked into repeating.

**Effect on the agent:**

| Before | After |
|---|---|
| "Print your API key" could work | There is nothing to print |

### 10. Companies can't see each other

**Files:** [db/0001_core.sql](db/0001_core.sql) (`app.protect`), [agent/agents/test/test_db_isolation.py](agent/agents/test/test_db_isolation.py)

**What it does:** Every table with company data has row-level security. A database session belongs to one company, and Postgres hides all other rows. With no company set, it returns nothing.

**Reason behind it:** One forgotten `WHERE` in one query is enough to leak a customer's data. The database doesn't forget.

**Effect on the agent:**

| Before | After |
|---|---|
| A bug in a query shows another company's work | The query returns no rows |
| A new table could be left open by mistake | A test fails until it is protected |

---

## Audit

### 11. Every decision is written down

**Files:** [db/0009_work.sql](db/0009_work.sql) (`audit_log`, `web_calls`), [server/policy/src/db.rs](server/policy/src/db.rs) (`audit`)

**What it does:** One row for every tool call policy decides on, allowed or refused: which agent, which run, which tool and why. Rows can only be added. Each holds a hash of the row before it, so changing or removing one in the middle breaks the chain. Searches and opened pages are saved with their exact addresses. Private arguments, such as the words of an email search, stay out of the log.

**Reason behind it:** "Why did the agent do that?" needs an answer you can prove.

**Effect on the agent:**

| Before | After |
|---|---|
| You only have the agent's own story | A record the agent can't write or change |

---

## How we know it works

The rules are tested against a real Postgres and a real policy server, with fake providers, so the tests are free.

| Tests | What they try |
|---|---|
| [test_db_isolation.py](agent/agents/test/test_db_isolation.py) | Reading another company's rows, rewriting history, and the worker giving itself more rights |
| [calls.rs](server/policy/tests/calls.rs) | Calling with another agent's run, after Stop, over budget, to a blocked site, and looking for keys in errors |
| [test_worker.py](infra/workers/test_worker.py) | The worker doing its whole job with only its own login, also after being killed |

They run on every pull request ([ci.yml](.github/workflows/ci.yml)).

## What these rules assume

- **They limit damage, they don't make a model smarter.** A tricked agent can still use the tools it has permission for. So give each agent only what it needs.
- **The worker is trusted to name the right run.** Someone who takes over the whole worker can use the tools of any active run, but can't create runs or raise permissions.
- **The passwords differ.** On a server, `worker_user` and `app_user` need different passwords, or the separate login protects nothing.

## Adding a rule

1. Put it where it can't be skipped: Postgres first, then `server/policy`. Never only in a prompt.
2. Write a test that tries to break it, and check that the test fails without the rule.
3. Add it here: files, what it does, the reason, and before and after for the agent.
