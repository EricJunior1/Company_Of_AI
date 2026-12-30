# workers

Runs the agents. Every piece of work is a **run**: one row in `runs`, one Temporal workflow, a line in `run_steps` for every step.
Three agents or thousands: each run is on its own. One can crash, wait or be stopped, and the others don't notice.

| File | What it does |
|---|---|
| `worker.py` | Starts everything. Two queues: `interactive` for chat, `background` for the rest, so a reply never waits behind long work |
| `dispatcher.py` | Sees new rows in `runs` and starts their workflow. Passes on Stop |
| `workflow.py` | The loop of one run: decide, use tools, decide again, answer. Only ids, no data |
| `steps.py` | What the loop does, saved in Postgres when it starts and when it ends |
| `context.py` | What an agent gets to know before it decides (chat, whiteboard, company), and where `add_card` saves a card |
| `practice.py` | An agent without a model, to try all this for free: `uv run worker.py practice` |
| `ask.py` | Ask the Manager something from the terminal |
| `database.py` | Postgres, always as one company, as `worker_user`: it can save work, not change what agents may do |

The agents themselves are in `agent/agents/`, one folder each. What an agent is to the worker: `agent/agents/shared/run.py`.
`MayNotGoOn` (policy says no, or OpenAI has no money left) ends the run at once, and the founder reads why.

Who owns what: Temporal knows **where** a run is, Postgres holds **everything else**. Temporal never sees a message or an email.

## Run it

Everything behind the web app with one command, from the repo root: Postgres, migrations, Temporal, the policy server and
this worker. `OPENAI_API_KEY` and the app keys come from `.env`.

```
docker compose up -d --build worker
docker compose logs -f worker
```

Then `cd client; pnpm dev`. Changed something in `agent/`, `infra/workers/` or `server/`? The same command again.

## Try it for free, without a model

```
docker compose -f infra/docker-compose.yml up -d --wait     # Postgres and Temporal (its page: http://localhost:8233)
docker compose stop worker                                  # two workers would share the work
uv run db/migrate.py
cd infra/workers
uv run worker.py practice                                   # leave it running
uv run practice.py                                          # in a second terminal: 3 agents start to work
```

Kill the worker in the middle and start it again: each run goes on from its last finished step.

- Tests (free, their own database and Temporal): `uv run pytest`
- Many runs at once: `uv run load.py 1000`. Results are at the bottom of the file.
- Temporal Cloud instead of local: `TEMPORAL_ADDRESS`, `TEMPORAL_NAMESPACE` and `TEMPORAL_API_KEY` in `.env`.

## A step can run twice

If the worker dies after a tool did its work but before that was saved, the tool runs again. So every tool must be safe to repeat:
it gets the same `call_id` each time, and `server/policy` answers a repeated call from what it saved.

Later here: nightly memory work (`reflect`), the morning standup, cost totals.
