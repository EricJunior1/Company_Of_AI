# workers

Runs the agents. Every piece of work is a **run**: one row in `runs`, one Temporal workflow, a line in `run_steps` for every step.
Three agents or thousands: each run is on its own. One can crash, wait or be stopped, and the others don't notice.

| File | What it does |
|---|---|
| `worker.py` | Starts everything. Two queues: `interactive` for chat, `background` for the rest, so a reply never waits behind long work |
| `dispatcher.py` | Sees new rows in `runs` and starts their workflow. Passes on Stop |
| `workflow.py` | The loop of one run: decide, use tools, decide again, answer. Only ids, no data |
| `steps.py` | What the loop does, saved in Postgres when it starts and when it ends |
| `agent.py` | What an agent is to the worker: it decides, and it uses tools |
| `practice.py` | An agent without a model, to try all this for free. The real Manager takes its place |
| `database.py` | Postgres, always as one company, as `worker_user`: it can save work, not change what agents may do |

Who owns what: Temporal knows **where** a run is, Postgres holds **everything else**. Temporal never sees a message or an email.

## Try it

```
docker compose -f infra/docker-compose.yml up -d --wait     # Postgres and Temporal (its page: http://localhost:8233)
uv run db/migrate.py
cd infra/workers
uv run worker.py                                            # leave it running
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
