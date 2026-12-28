"""Many runs at once, with one worker killed in the middle. Free: the practice agent has no model.

    uv run load.py 1000

Uses its own database and Temporal. Results are at the bottom.
"""

from __future__ import annotations

import sys
import time

from world import Company, new_world, wait


def main(runs: int) -> None:
    with new_world() as world:
        company = Company(world, "Load")
        slugs = list(company.agents)
        first = world.worker(pace=2)
        time.sleep(3)  # let it connect, so its start is not part of the time
        begun = time.monotonic()
        world.owner.execute(
            """INSERT INTO runs (tenant_id, agent_id, kind, title, task, idempotency_key)
               SELECT %s, (%s::uuid[])[1 + n %% %s], 'background', 'Load', '2 rounds', 'load:' || n
                 FROM generate_series(1, %s) n""",
            (company.id, [company.agents[s] for s in slugs], len(slugs), runs),
        )

        def count(where: str) -> int:
            return world.owner.execute(f"SELECT count(*) AS n FROM runs WHERE {where}").fetchone()["n"]

        wait(lambda: count("started_at IS NOT NULL") == runs, 300)
        print(f"all {runs} runs going after {time.monotonic() - begun:.1f} s, {count('ended_at IS NULL')} still open")
        first.kill()
        first.wait()
        cut = world.owner.execute("SELECT count(*) AS n FROM run_steps WHERE status = 'running'").fetchone()["n"]
        print(f"worker killed with {cut} steps running, new worker started")
        world.worker(pace=2)
        wait(lambda: count("ended_at IS NULL") == 0, 300)
        steps = world.owner.execute(
            "SELECT count(*) AS n, count(*) FILTER (WHERE tries > 1) AS again FROM run_steps"
        ).fetchone()
        print(f"{count("status = 'done'")} of {runs} done after {time.monotonic() - begun:.1f} s")
        print(f"{steps['n']} steps (expected {runs * 7}), {steps['again']} of them done again after the kill")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1000)

# Result, 2026-12-28, all on one Windows laptop (Postgres in Docker, Temporal dev server, one worker process),
# 1,000 runs of 7 steps, 2 s per tool and 1 s per decision, both made-up waits:
#   all 1000 runs going after 39.9 s, 1000 still open
#   worker killed with 213 steps running, new worker started
#   1000 of 1000 done after 123.6 s
#   7000 steps (expected 7000), 215 of them done again after the kill
# It proves: no run is lost or doubled when the worker dies.
# It does not prove 10,000, nor speed with real models and tools.
