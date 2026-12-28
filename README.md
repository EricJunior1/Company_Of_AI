<div align="center">

<img src=".github/images/hero.jpg" width="900" alt="Clay AI agents on a flowery hill under the words Run a company of AI agents">

# Aikya

**The open-source company of AI agents.**<br>
Each one has a name, a voice, a job and a desk in your own 3D office.

[![CI](https://github.com/ronitrai27/Company_Of_AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ronitrai27/Company_Of_AI/actions/workflows/ci.yml)
[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache_2.0-blue.svg)](LICENSE)
[![Pull requests welcome](https://img.shields.io/badge/pull_requests-welcome-brightgreen.svg)](CONTRIBUTING.md)

[Quick start](#quick-start) · [Good first issues](#good-first-issues) · [Where the project is](#where-the-project-is) · [How it fits together](#how-it-fits-together) · [Contributing](CONTRIBUTING.md)

</div>

## What we are building

You give your company a goal and a deadline in the evening. The Manager splits it into cards on a whiteboard, the other agents work through them overnight, and in the morning they tell you what got done in a spoken standup. Nothing is sent, posted or paid for until you approve it.

**It is early.** You can walk around the office and set up your team today. The agents do not do real work yet, and that is the part we are building now. [See exactly what works](#where-the-project-is).

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) with Compose 2.24 or newer. No API keys and no `.env` file.

```bash
git clone https://github.com/ronitrai27/Company_Of_AI.git
cd Company_Of_AI
docker compose up
```

Open <http://localhost:3000/auth> and enter your name. You are the owner of this office; a password is optional on your own computer. The first run downloads and builds, so it takes a few minutes. Stop it with `Ctrl+C`; your data is kept.

<details>
<summary>Optional keys, another port, and safety</summary>

- Voice previews need `SARVAM_API_KEY` in a `.env` file next to `compose.yaml`. See [.env.example](.env.example).
- Connecting apps (Gmail, Slack, Stripe and others) needs `COMPOSIO_API_KEY` in the same file. Get a project key at [platform.composio.dev](https://platform.composio.dev).
- Port 3000 taken? Set `WEB_PORT`, for example `WEB_PORT=3010 docker compose up` (PowerShell: `$env:WEB_PORT=3010; docker compose up`).
- This setup is for your own machine: the database passwords are public and the ports are bound to `localhost`. Do not expose it to the internet as it is; use the server setup below.
- Forgot your password? `docker compose exec web node scripts/reset-password.mjs`

</details>

<details>
<summary>Run it on a server, day and night</summary>

You need a Linux server with Docker, ports 80 and 443 open, and a domain name that points to it. In the cloned folder, with your own domain:

```bash
echo "AIKYA_DOMAIN=office.example.com" >> .env
echo "COMPOSE_FILE=compose.yaml:compose.server.yaml" >> .env
for name in DB_PASSWORD APP_DB_PASSWORD AUTH_DB_PASSWORD; do echo "$name=$(openssl rand -hex 32)" >> .env; done
docker compose up -d --build
docker compose logs web
```

The logs show a link to set up your office. It works once: choose a name and a password there. HTTPS is set up for you, and everything starts again after a reboot. Do this before the first start: a database made without these passwords keeps the public ones.

</details>

## Good first issues

New here? Each of these is small, needs no paid API key, and says when it is done.

| Issue | You will touch | Skills |
|---|---|---|
| [Add a new office background](https://github.com/ronitrai27/Company_Of_AI/issues/1) | The 3D office | A little TypeScript, an eye for colour |
| [Make the infra README match what is in the folder](https://github.com/ronitrai27/Company_Of_AI/issues/2) | Docs | Reading, no code |
| [Numbered lists lose their numbers](https://github.com/ronitrai27/Company_Of_AI/issues/3) | The Vault | React |
| [Say when the voice key is missing](https://github.com/ronitrai27/Company_Of_AI/issues/4) | Agent settings | TypeScript, React |
| [Cover the company settings rules](https://github.com/ronitrai27/Company_Of_AI/issues/5) | Tests | Basic TypeScript |

Want something bigger? These need some experience:

| Issue | You will touch | Skills |
|---|---|---|
| [Move through the toolbar with arrow keys](https://github.com/ronitrai27/Company_Of_AI/issues/6) | The 3D office | React, accessibility |
| [Check Python code with Ruff](https://github.com/ronitrai27/Company_Of_AI/issues/7) | CI | Python, GitHub Actions |
| [Shut down cleanly on SIGTERM](https://github.com/ronitrai27/Company_Of_AI/issues/8) | Gateway, sandbox controller | Rust |

Pick one, comment on it, and follow [CONTRIBUTING.md](CONTRIBUTING.md). See also [all open issues](https://github.com/ronitrai27/Company_Of_AI/issues). Questions are welcome in issues too.

## A look inside

<div align="center">
<img src=".github/images/demo.gif" width="800" alt="A tour of the office: background, furniture, an agent's settings, the plan board and the meeting room">
</div>

## Where the project is

| Works today | Not built yet |
|---|---|
| Set up your office and log in as its owner | Agents doing work (the runtime is still experiments) |
| The 3D office and meeting room | The plan board being written by agents (it shows a sample) |
| Change furniture and background, saved per company | Connected apps (Composio) |
| Edit an agent's name, voice, model and instructions | Voice briefing and the spoken standup |
| Memory library, gateway login check and sandbox controller, each with tests | Approvals and budgets |

## How it fits together

Solid boxes have code in this repo today. Dashed boxes are planned.

```mermaid
flowchart LR
  web["Web app and 3D office<br/>Next.js, React Three Fiber"]
  gateway["Gateway<br/>Rust"]
  db[("Postgres<br/>row-level security")]
  memory["Agent memory<br/>Python"]
  sandbox["Sandbox controller<br/>Rust"]
  computers["Agent computers<br/>E2B"]
  runtime["Agent runtime<br/>LangGraph, Temporal"]
  policy["Policy: approvals, secrets, budgets<br/>Rust"]
  apps["Your apps<br/>Composio"]

  web --> db
  web -.-> gateway
  gateway --> db
  gateway -.-> runtime
  runtime -.-> memory
  memory --> db
  runtime -.-> policy
  policy -.-> sandbox
  policy -.-> apps
  sandbox --> computers

  classDef planned stroke-dasharray: 5 5
  class runtime,policy,apps planned
```

Three ideas shape the design:

- **One runtime, many roles.** A Researcher and a Manager run the same code. A role is a config, not a new program.
- **Your company's data stays yours.** Every company table is protected by row-level security in Postgres, and [tests](agent/agents/test/test_db_isolation.py) try to break it.
- **Agents ask first.** Anything external or hard to undo will wait for your approval.

| Folder | What |
|---|---|
| [`client/`](client/) | Next.js web app, 3D office |
| [`server/`](server/) | Rust gateway and sandbox controller |
| [`agent/agents/`](agent/agents/) | Python agent runtime (experiments and tests for now) |
| [`agent/memory/`](agent/memory/) | Memory shared by all agents |
| [`agent/voice/`](agent/voice/) | Speech to text, name invocation, text to speech (experiments) |
| [`shared/`](shared/) | Contracts shared by all languages |
| [`db/`](db/) | Postgres migrations |
| [`infra/`](infra/) | Docker, Blender scripts, E2B template, workers |

Want the details? Start with [how a request gets in](server/README.md), [how agents use memory](agent/memory/README.md) or [the database](db/README.md).

## Contributing

Code, docs, design, bug reports and ideas all help. Start with [CONTRIBUTING.md](CONTRIBUTING.md), and please follow the [code of conduct](CODE_OF_CONDUCT.md). Found a security problem? Report it privately, as described in [SECURITY.md](SECURITY.md).

## Licence

[Apache 2.0](LICENSE): use it, change it and ship it, also commercially. See [NOTICE](NOTICE).
