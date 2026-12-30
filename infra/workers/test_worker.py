"""Do runs stay apart, survive a crash and stop when asked? Real Temporal and Postgres, an agent without a model.

    uv run pytest

Needs the local database. Makes its own database and its own Temporal server, and removes both. Free.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from agent_runtime.manager import Card
from agent_runtime.shared.run import Run

from context import Whiteboard, load_run
from database import as_tenant, make_pool
from worker import run as run_async
from world import Company, new_world, wait


@pytest.fixture(scope="module")
def world():
    with new_world() as world:
        yield world


@pytest.fixture
def company(world):
    yield Company(world, "Test")
    world.stop_workers()


def ended(world, *runs):
    return lambda: all(world.run(run)["ended_at"] for run in runs)


def shape(steps):
    return [(s["turn"], s["place"], s["status"]) for s in steps]


ONE_ROUND = [(1, 0, "done"), (1, 1, "done"), (1, 2, "done"), (1, 3, "failed"), (2, 0, "done")]


def test_three_agents_work_at_the_same_time(world, company):
    long = company.give("riya", 30)
    middle = company.give("karan", 4)
    chat = company.give("rox", 1, company.chat("rox"))
    world.worker()
    wait(ended(world, chat, middle))
    assert world.run(long)["status"] == "running"  # it goes on, and did not hold up the others
    assert [world.run(r)["status"] for r in (chat, middle)] == ["done", "done"]
    assert shape(world.steps(chat)) == ONE_ROUND
    reply = world.owner.execute("SELECT text, session_id FROM messages WHERE run_id = %s", (chat,)).fetchall()
    assert len(reply) == 1 and reply[0]["session_id"] == world.run(chat)["session_id"]
    world.ask_to_stop(long)
    wait(ended(world, long))


def test_a_killed_worker_loses_nothing_and_repeats_nothing(world, company):
    runs = [company.give(slug, 3) for slug in ("rox", "riya", "sara", "karan")]
    first = world.worker(pace=1)
    wait(lambda: all(any(s["turn"] == 2 and s["status"] == "running" for s in world.steps(r)) for r in runs))
    first.kill()
    first.wait()
    before = {r: [s for s in world.steps(r) if s["status"] in ("done", "failed")] for r in runs}
    world.worker(pace=0.2)
    wait(ended(world, *runs))
    for run in runs:
        after = world.steps(run)
        assert world.run(run)["status"] == "done"
        assert len(after) == 4 + 2 + 2 + 1  # three rounds and the answer, none missing or double
        assert [s for s in after if s["ended_at"] and s in before[run]] == before[run]  # untouched
        assert any(s["tries"] == 2 for s in after)  # the one that was cut off was done again


def test_stop_ends_one_run_only(world, company):
    stopped, other = company.give("rox", 50), company.give("rox", 5)  # both of the same agent
    world.worker(pace=1)
    wait(lambda: any(s["place"] and s["status"] == "running" for s in world.steps(stopped)))
    world.ask_to_stop(stopped)
    wait(ended(world, stopped), 8)
    run = world.run(stopped)
    assert run["status"] == "stopped"
    assert (run["ended_at"] - run["stop_requested_at"]).total_seconds() < 4
    count = len(world.steps(stopped))
    wait(ended(world, other))
    assert world.run(other)["status"] == "done"
    assert len(world.steps(stopped)) == count  # nothing new started
    assert not [s for s in world.steps(stopped) if s["status"] in ("queued", "running")]


def test_stopped_before_a_worker_was_there(world, company):
    run = company.give("sara", 2)
    world.ask_to_stop(run)
    world.worker()
    wait(ended(world, run))
    assert world.run(run)["status"] == "stopped" and world.steps(run) == []


def test_one_chat_answers_in_order_and_two_chats_do_not_wait(world, company):
    rox, riya = company.chat("rox"), company.chat("riya")
    first, second = company.give("rox", 3, rox), company.give("rox", 1, rox)
    other = company.give("riya", 1, riya)
    world.worker()
    wait(ended(world, first, second, other))
    assert world.run(second)["started_at"] > world.run(first)["ended_at"]
    assert world.run(other)["ended_at"] < world.run(first)["ended_at"]


def test_a_new_chat_does_not_stop_the_old_one(world, company):
    old = company.chat("rox")
    run = company.give("rox", 3, old)
    world.worker()
    wait(lambda: world.run(run)["status"] == "running")
    world.owner.execute("UPDATE sessions SET closed_at = now() WHERE id = %s", (old,))
    answer = company.give("rox", 1, company.chat("rox"))
    wait(ended(world, run, answer))
    assert [world.run(r)["status"] for r in (run, answer)] == ["done", "done"]


def test_chat_works_while_background_is_down(world, company):
    background, chat = company.give("karan", 1), company.give("rox", 1, company.chat("rox"))
    world.worker("interactive")
    wait(ended(world, chat))
    assert world.run(background)["status"] == "queued"
    world.worker("background")
    wait(ended(world, background))


def test_no_money_for_a_thought_ends_the_run_at_once_and_says_why(world, company):
    first = company.give("karan", 1)
    world.worker()
    wait(ended(world, first))  # the worker is up: starting it can take longer than what is measured here
    poor = company.give("rox", 3, task="No money")
    wait(ended(world, poor), 10)  # not after ten tries
    run = world.run(poor)
    assert run["status"] == "failed" and "today's budget is used up" in run["result"]
    assert max(s["tries"] for s in world.steps(poor)) == 1


def test_companies_stay_apart(world, company):
    other = Company(world, "Other")
    runs = [company.give("rox", 1), other.give("rox", 1)]
    world.worker()
    wait(ended(world, *runs))
    for owner, run in zip((company, other), runs, strict=True):
        assert {s["tenant_id"] for s in world.steps(run)} == {owner.id}
        assert shape(world.steps(run)) == ONE_ROUND


def test_a_card_is_saved_once_and_the_next_message_knows_it(world, company):
    """As worker_user, with only its rights: what add_card saves, and what an agent gets to know."""
    chat, other = company.chat("rox"), Company(world, "Other")
    first = company.give("rox", 1, chat, "Update the board")
    add = "INSERT INTO messages (tenant_id, from_user_id, to_agent_id, session_id, run_id, text, idempotency_key) VALUES (%s, %s, %s, %s, %s, %s, %s)"
    world.owner.execute(add, (company.id, company.user, company.agents["rox"], chat, first, "Update the board", "m1"))
    second = company.give("rox", 1, chat, "How far is it?")
    about = "INSERT INTO vault_files (tenant_id, user_id, name, content) VALUES (%s, %s, 'company-info.md', 'We sell AI receptionists.')"
    world.owner.execute(about, (company.id, company.user))
    card = Card(title="Leads board updated", for_role="GTM", goal="Do it", done_when=["a", "b"], deadline="2027-01-01T17:00:00+00:00")
    call, seen = uuid4(), dict[str, Run]()

    async def go():
        async with make_pool(world.env["WORKER_DATABASE_URL"], 2) as pool:
            async with as_tenant(pool, company.id) as db:
                run = await load_run(db, str(first))
            for _ in range(2):  # the step was done again after a crash
                await Whiteboard(pool).add(run, call, card)
            async with as_tenant(pool, company.id) as db:
                seen["mine"] = await load_run(db, str(second))
            other_run = other.give("rox", 1, other.chat("rox"), "How far?")
            async with as_tenant(pool, other.id) as db:
                seen["theirs"] = await load_run(db, str(other_run))

    run_async(go())
    saved = world.owner.execute("SELECT * FROM cards WHERE tenant_id = %s", (company.id,)).fetchall()
    assert [(c["title"], c["status"], c["owner_id"], c["for_role"], c["made_by"]) for c in saved] == [
        ("Leads board updated", "ready", None, "GTM", company.agents["rox"])
    ]
    events = world.owner.execute("SELECT kind FROM card_events WHERE card_id = %s", (saved[0]["id"],)).fetchall()
    assert events == [{"kind": "created"}]
    assert seen["mine"].chat == ["Founder: Update the board"] and "AI receptionists" in seen["mine"].company
    assert seen["mine"].board == ['"Leads board updated": waiting, nobody has started, due Friday 01 January 2027, 17:00']
    assert seen["theirs"].board == [] and seen["theirs"].chat == [] and seen["theirs"].company == ""


def test_the_real_worker_without_keys_says_what_is_missing(world, company):
    run = company.give("rox", 1, company.chat("rox"), "Hello")
    world.env |= {"OPENAI_API_KEY": "", "POLICY_TOKEN": ""}
    world.worker(practice=False)
    wait(ended(world, run), 45)
    assert world.run(run)["result"] == "Stopped: OPENAI_API_KEY and POLICY_TOKEN are not set in .env."
