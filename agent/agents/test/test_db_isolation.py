"""Phase 0 of docs/MEMORY.md: can anything cross tenants, or rewrite history?

    uv run pytest test_db_isolation.py

Needs the local database (docker compose -f infra/docker-compose.yml up -d --wait).
Builds a throwaway database, migrates it, attacks it as the real app role, then drops it.
Results are at the bottom of this file.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg import errors, sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "db"))
load_dotenv(ROOT / ".env")

from migrate import migrate, migration_files

OWNER_URL = os.environ["DATABASE_URL"]
APP_URL = os.environ["APP_DATABASE_URL"]
WORKER_URL = os.environ["WORKER_DATABASE_URL"]
MODEL = "text-embedding-3-small"

TABLES = [
    "tenants", "users", "rooms", "agents", "episodes", "episode_summaries", "feedback", "dream_runs",
    "memories", "memory_versions", "memory_evidence", "memory_embeddings", "memory_uses",
    "office_settings", "company_settings", "vault_files",
    "goals", "cards", "card_dependencies", "card_events", "messages", "ledger", "usage", "web_calls",
    "agent_permissions", "audit_log", "sessions", "runs", "run_steps", "agent_versions",
]
APPEND_ONLY = ["episodes", "feedback", "memory_versions", "memory_evidence", "memory_uses",
               "card_events", "messages", "audit_log"]


@pytest.fixture(scope="module")
def urls():
    host = psycopg.conninfo.conninfo_to_dict(OWNER_URL).get("host")
    if host not in ("localhost", "127.0.0.1"):
        pytest.exit("These tests create and drop databases: DATABASE_URL must be local.")
    name = f"ai_company_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(OWNER_URL, autocommit=True) as c:
        c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        owner, app = make_conninfo(OWNER_URL, dbname=name), make_conninfo(APP_URL, dbname=name)
        worker = make_conninfo(WORKER_URL, dbname=name)
        migrate(owner, app, worker_url=worker)
        yield owner, app, worker
    finally:
        with psycopg.connect(OWNER_URL, autocommit=True) as c:
            c.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@contextmanager
def session(url, tenant=None, by="test", role=None):
    """One transaction as the app (or another role), for one tenant. Always rolled back unless committed."""
    with psycopg.connect(url) as c:
        if role:
            c.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
        if tenant:
            c.execute("SELECT set_config('app.tenant_id', %s, true)", (str(tenant),))
        c.execute("SELECT set_config('app.changed_by', %s, true)", (by,))
        yield c
        c.rollback()


def one(c, query, args=()):
    return c.execute(query, args).fetchone()[0]


def add_memory(c, t, scope_type="agent", scope_id=None, content="Check company size first", **kw):
    row = {"tenant_id": t["tenant"], "scope_type": scope_type, "scope_id": scope_id or t["agent"],
           "kind": "lesson", "content": content, "importance": 3, "confidence": 0.5, "trust": "agent",
           "status": "active", **kw}
    q = sql.SQL("INSERT INTO memories ({}) VALUES ({}) RETURNING id").format(
        sql.SQL(", ").join(map(sql.Identifier, row)), sql.SQL(", ").join(sql.Placeholder() * len(row)))
    return one(c, q, list(row.values()))


def add_episode(c, t, key):
    return one(c, "INSERT INTO episodes (tenant_id, agent_id, source_type, source_id, idempotency_key, goal, outcome)"
                  " VALUES (%s, %s, 'test', 't1', %s, 'Email Acme', 'failure') RETURNING id", (t["tenant"], t["agent"], key))


def seed_tenant(owner, app, name):
    """One row in every table, written by the app role except the tenant itself."""
    t = {}
    with psycopg.connect(owner) as c:
        t["tenant"] = one(c, "INSERT INTO tenants (name) VALUES (%s) RETURNING id", (name,))
    tid = t["tenant"]
    with session(app, tid) as c:
        t["user"] = one(c, "INSERT INTO users (tenant_id, name) VALUES (%s, 'Founder') RETURNING id", (tid,))
        t["room"] = one(c, "INSERT INTO rooms (tenant_id, name) VALUES (%s, 'Sales') RETURNING id", (tid,))
        t["agent"] = one(c, "INSERT INTO agents (tenant_id, room_id, name, role) VALUES (%s, %s, 'Arjun', 'gtm')"
                            " RETURNING id", (tid, t["room"]))
        t["episode"] = add_episode(c, t, "seed")
        c.execute("INSERT INTO episode_summaries VALUES (%s, %s, 'No reply', %s, '[1,0,0]')", (tid, t["episode"], MODEL))
        t["feedback"] = one(c, "INSERT INTO feedback (tenant_id, agent_id, episode_id, source, verdict, idempotency_key)"
                               " VALUES (%s, %s, %s, 'founder', 'edited', 'seed') RETURNING id", (tid, t["agent"], t["episode"]))
        t["dream"] = one(c, "INSERT INTO dream_runs (tenant_id, agent_id, level, input_window, idempotency_key)"
                            " VALUES (%s, %s, 'micro', '{}', 'seed') RETURNING id", (tid, t["agent"]))
        t["memory"] = add_memory(c, t)
        c.execute("INSERT INTO memory_evidence (tenant_id, memory_id, memory_version, episode_id, relation, quote)"
                  " VALUES (%s, %s, 1, %s, 'supports', 'No reply')", (tid, t["memory"], t["episode"]))
        c.execute("INSERT INTO memory_embeddings VALUES (%s, %s, %s, 1, '[1,0,0]')", (tid, t["memory"], MODEL))
        c.execute("INSERT INTO memory_uses VALUES (%s, %s, %s, 1, 1, 0.9)", (tid, t["episode"], t["memory"]))
        c.execute("INSERT INTO office_settings (tenant_id) VALUES (%s)", (tid,))
        c.execute("INSERT INTO company_settings (tenant_id) VALUES (%s)", (tid,))
        c.execute("INSERT INTO vault_files (tenant_id, user_id, name, content) VALUES (%s, %s, 'company-info.md', 'Acme')",
                  (tid, t["user"]))
        seed_work(c, t)
        t["session"] = one(c, "INSERT INTO sessions (tenant_id, agent_id, user_id) VALUES (%s, %s, %s) RETURNING id",
                           (tid, t["agent"], t["user"]))
        t["run"] = add_run(c, t, "seed", "chat", t["session"])
        c.execute("INSERT INTO run_steps (tenant_id, run_id, turn, place, kind, title) VALUES (%s, %s, 1, 0, 'progress', 'x')",
                  (tid, t["run"]))
        c.commit()
    return t


def add_card(c, t, key, **kw):
    row = {"tenant_id": t["tenant"], "title": "Compare 5 competitors", "owner_id": t["agent"], "idempotency_key": key, **kw}
    q = sql.SQL("INSERT INTO cards ({}) VALUES ({}) RETURNING id").format(
        sql.SQL(", ").join(map(sql.Identifier, row)), sql.SQL(", ").join(sql.Placeholder() * len(row)))
    return one(c, q, list(row.values()))


def add_audit(c, t, action):
    c.execute("INSERT INTO audit_log (tenant_id, actor, action, decision, detail) VALUES (%s, 'agent:x', %s, 'allowed', %s)",
              (t["tenant"], action, '{"b": 1, "a": "\u00e9"}'))


def add_run(c, t, key, kind="background", session_id=None):
    return one(c, "INSERT INTO runs (tenant_id, agent_id, session_id, kind, title, task, idempotency_key)"
                  " VALUES (%s, %s, %s, %s, 'Run', 'secret plan', %s) RETURNING id",
               (t["tenant"], t["agent"], session_id, kind, key))


def seed_work(c, t):
    """The tables of 0009_work.sql."""
    tid, agent = t["tenant"], t["agent"]
    t["goal"] = one(c, "INSERT INTO goals (tenant_id, title, idempotency_key) VALUES (%s, 'Launch', 'seed') RETURNING id", (tid,))
    t["card"], t["card2"] = add_card(c, t, "seed", goal_id=t["goal"]), add_card(c, t, "seed-2")
    c.execute("INSERT INTO card_dependencies (tenant_id, card_id, depends_on) VALUES (%s, %s, %s)", (tid, t["card2"], t["card"]))
    c.execute("INSERT INTO card_events (tenant_id, card_id, kind, idempotency_key) VALUES (%s, %s, 'created', 'seed')",
              (tid, t["card"]))
    c.execute("INSERT INTO messages (tenant_id, from_user_id, to_agent_id, text, idempotency_key)"
              " VALUES (%s, %s, %s, 'Any news?', 'seed')", (tid, t["user"], agent))
    t["action"] = one(c, "INSERT INTO ledger (tenant_id, agent_id, card_id, step, tool, payload_hash, idempotency_key)"
                         " VALUES (%s, %s, %s, '1', 'gmail_send', 'abc', 'seed') RETURNING id", (tid, agent, t["card"]))
    c.execute("INSERT INTO usage (tenant_id, agent_id, kind, name, usd) VALUES (%s, %s, 'tool', 'search_web', 0.01)", (tid, agent))
    c.execute("INSERT INTO web_calls (tenant_id, agent_id, tool, query) VALUES (%s, %s, 'search_web', 'q')", (tid, agent))
    c.execute("INSERT INTO agent_permissions (tenant_id, agent_id, app, tools) VALUES (%s, %s, 'gmail', '{gmail_search}')", (tid, agent))
    add_audit(c, t, "search_web")


@pytest.fixture(scope="module")
def world(urls):
    owner, app, worker = urls
    return {"owner": owner, "app": app, "worker": worker, "a": seed_tenant(owner, app, "A"), "b": seed_tenant(owner, app, "B")}


# ------------------------------------------------------------------ the setup itself

def test_every_table_is_protected(world):
    """Also fails when a later migration adds a table and forgets app.protect()."""
    with psycopg.connect(world["owner"]) as c:
        rows = c.execute("""
            SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, p.polqual IS NOT NULL, p.polwithcheck IS NOT NULL,
                   p.polcmd = '*', (SELECT count(*) FROM pg_policy WHERE polrelid = c.oid AND polname <> 'dispatch_sees_unfinished')
            FROM pg_class c LEFT JOIN pg_policy p ON p.polrelid = c.oid AND p.polname <> 'dispatch_sees_unfinished'
            WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p') AND c.relname <> 'schema_migrations'
        """).fetchall()
        extra = c.execute("""SELECT polrelid::regclass::text, polcmd::text, polroles::regrole[]::text FROM pg_policy
                              WHERE polname = 'dispatch_sees_unfinished'""").fetchall()
    assert {r[0] for r in rows} == set(TABLES)
    assert [r for r in rows if r[1:] != (True, True, True, True, True, 1)] == []
    assert extra == [("runs", "r", "{app_dispatch}")]  # the only other policy: read runs, for that role alone


def test_app_role_cannot_bypass(world):
    with session(world["app"]) as c:
        assert one(c, "SELECT current_user") == "app_user"
        assert c.execute("SELECT rolsuper, rolbypassrls, rolcreaterole FROM pg_roles WHERE rolname = current_user"
                         ).fetchone() == (False, False, False)
        assert one(c, "SELECT count(*) FROM pg_class WHERE pg_get_userbyid(relowner) = current_user") == 0
        assert one(c, "SELECT count(*) FROM pg_auth_members WHERE member = 'app_user'::regrole") == 0


def test_schema_enums_match_database(world):
    defs = {}
    for name in ("memory", "board"):
        defs |= json.loads((ROOT / "shared" / f"{name}.schema.json").read_text(encoding="utf-8"))["$defs"]
    pairs = {"ScopeType": ("memories", "scope_type"), "MemoryKind": ("memories", "kind"),
             "MemoryStatus": ("memories", "status"), "Trust": ("memories", "trust"),
             "EpisodeSource": ("episodes", "source_type"), "Outcome": ("episodes", "outcome"),
             "FeedbackSource": ("feedback", "source"), "Verdict": ("feedback", "verdict"),
             "Relation": ("memory_evidence", "relation"), "DreamLevel": ("dream_runs", "level"),
             "GoalStatus": ("goals", "status"), "CardStatus": ("cards", "status"), "CardEventKind": ("card_events", "kind"),
             "MessageKind": ("messages", "kind"), "ChangeMode": ("messages", "change_mode"),
             "LedgerStatus": ("ledger", "status"),
             "WebCallStatus": ("web_calls", "status")}
    with psycopg.connect(world["owner"]) as c:
        for name, (table, col) in pairs.items():
            found = one(c, "SELECT array_agg(m[1]) FROM pg_constraint,"
                           " regexp_matches(pg_get_constraintdef(oid), '''([a-z_]+)''::text', 'g') m"
                           " WHERE conrelid = %s::regclass AND conname = %s", (table, f"{table}_{col}_check"))
            assert set(found) == set(defs[name]["enum"]), name


# ------------------------------------------------------------------ tenants

@pytest.mark.parametrize("table", TABLES)
def test_read_only_own_rows(world, table):
    col = "id" if table == "tenants" else "tenant_id"
    q = sql.SQL("SELECT DISTINCT {} FROM {}").format(sql.Identifier(col), sql.Identifier(table))
    for me in ("a", "b"):
        with session(world["app"], world[me]["tenant"]) as c:
            assert c.execute(q).fetchall() == [(world[me]["tenant"],)]
    with session(world["app"]) as c:  # tenant never set
        assert c.execute(q).fetchall() == []


@pytest.mark.parametrize("table", [t for t in TABLES if t not in ("tenants", "memory_versions", "agent_versions")])
def test_cannot_insert_for_another_tenant(world, table):
    """Copy one of B's real rows, but insert it while acting as A, and again with no tenant set."""
    with psycopg.connect(world["owner"]) as c:
        cols = [r[0] for r in c.execute("SELECT attname FROM pg_attribute WHERE attrelid = %s::regclass AND attnum > 0"
                                        " AND NOT attisdropped AND attgenerated = ''", (table,))]
        names = sql.SQL(", ").join(map(sql.Identifier, cols))
        row = c.execute(sql.SQL("SELECT {} FROM {} WHERE tenant_id = %s LIMIT 1").format(
            sql.SQL(", ").join(sql.SQL("{}::text").format(sql.Identifier(x)) for x in cols), sql.Identifier(table)),
            (world["b"]["tenant"],)).fetchone()
        types = dict(c.execute("SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute"
                               " WHERE attrelid = %s::regclass AND attnum > 0", (table,)).fetchall())
    q = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(sql.Identifier(table), names, sql.SQL(", ").join(
        sql.SQL("%s::text::" + types[x]) for x in cols))
    for tenant in (world["a"]["tenant"], None):
        with session(world["app"], tenant) as c, pytest.raises(errors.InsufficientPrivilege, match="row-level security"):
            c.execute(q, row)


def test_cannot_change_another_tenants_rows(world):
    a, b = world["a"], world["b"]
    with session(world["app"], a["tenant"]) as c:
        assert c.execute("UPDATE memories SET content = 'hacked' WHERE id = %s", (b["memory"],)).rowcount == 0
        assert c.execute("UPDATE agents SET name = 'hacked' WHERE id = %s", (b["agent"],)).rowcount == 0
        with pytest.raises(errors.InsufficientPrivilege):  # cannot push a row into another tenant either
            c.execute("UPDATE memories SET tenant_id = %s", (b["tenant"],))


def test_links_cannot_cross_tenants(world):
    a, b = world["a"], world["b"]
    for scope_type, target in (("agent", "agent"), ("team", "room"), ("user", "user")):
        with session(world["app"], a["tenant"]) as c, pytest.raises(errors.ForeignKeyViolation):
            add_memory(c, a, scope_type, b[target])
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.CheckViolation):
        add_memory(c, a, "tenant", b["tenant"])
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.ForeignKeyViolation):
        c.execute("INSERT INTO memory_evidence (tenant_id, memory_id, memory_version, episode_id, relation, quote)"
                  " VALUES (%s, %s, 1, %s, 'supports', 'x')", (a["tenant"], a["memory"], b["episode"]))


def test_scope_must_match_its_type(world):
    a = world["a"]
    for scope_type, target in (("agent", "agent"), ("team", "room"), ("user", "user"), ("tenant", "tenant")):
        with session(world["app"], a["tenant"]) as c:
            add_memory(c, a, scope_type, a[target])
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.ForeignKeyViolation):
        add_memory(c, a, "agent", a["user"])  # a user is not an agent


def test_tenant_setting_does_not_leak_through_a_reused_connection(world):
    with psycopg.connect(world["app"]) as c:
        c.execute("SELECT set_config('app.tenant_id', %s, true)", (str(world["a"]["tenant"]),))
        assert one(c, "SELECT count(*) FROM episodes") == 1
        c.commit()
        assert one(c, "SELECT count(*) FROM episodes") == 0


# ------------------------------------------------------------------ history

@pytest.mark.parametrize("table", APPEND_ONLY)
@pytest.mark.parametrize("statement", ["UPDATE {} SET created_at = now()", "DELETE FROM {}", "TRUNCATE {} CASCADE"])
def test_history_cannot_be_rewritten(world, table, statement):
    with session(world["app"], world["a"]["tenant"]) as c, pytest.raises(errors.InsufficientPrivilege):
        c.execute(sql.SQL(statement).format(sql.Identifier(table)))


def test_same_event_is_stored_once(world):
    with session(world["app"], world["a"]["tenant"]) as c, pytest.raises(errors.UniqueViolation):
        add_episode(c, world["a"], "seed")


def test_every_memory_change_makes_a_version(world):
    a = world["a"]
    with session(world["app"], a["tenant"], by="validator") as c:
        m = add_memory(c, a, content="Minimum 20 staff", version=99)
        c.execute("SELECT set_config('app.change_reason', 'founder raised it', true)")
        c.execute("UPDATE memories SET content = 'Minimum 50 staff' WHERE id = %s", (m,))
        c.execute("UPDATE memories SET last_accessed_at = now() WHERE id = %s", (m,))  # reading is not a change
        assert c.execute("SELECT version, operation, snapshot->>'content', reason, changed_by FROM memory_versions"
                         " WHERE memory_id = %s ORDER BY version", (m,)).fetchall() == [
            (1, "create", "Minimum 20 staff", None, "validator"),
            (2, "update", "Minimum 50 staff", "founder raised it", "validator")]
        assert one(c, "SELECT version FROM memories WHERE id = %s", (m,)) == 2


def test_versions_cannot_be_skipped_or_forged(world):
    a = world["a"]
    with session(world["app"], a["tenant"], by="") as c, pytest.raises(errors.RaiseException, match="changed_by"):
        add_memory(c, a)
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.InsufficientPrivilege):
        c.execute("INSERT INTO memory_versions (tenant_id, memory_id, version, operation, snapshot, changed_by)"
                  " VALUES (%s, %s, 2, 'update', '{}', 'me')", (a["tenant"], a["memory"]))
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.InsufficientPrivilege):
        c.execute("UPDATE memories SET version = 7")


@pytest.mark.parametrize("kind", ["lesson", "preference"])
def test_outside_content_cannot_become_behaviour(world, kind):
    with session(world["app"], world["a"]["tenant"]) as c, pytest.raises(errors.CheckViolation):
        add_memory(c, world["a"], kind=kind, trust="external")


# ------------------------------------------------------------------ the whiteboard and the records of work

def test_same_request_makes_one_card(world):
    with session(world["app"], world["a"]["tenant"]) as c, pytest.raises(errors.UniqueViolation):
        add_card(c, world["a"], "seed")


def test_a_card_is_done_only_when_checked_and_delivered(world):
    a = world["a"]
    yes, no = '[{"text": "5 rows", "done": true}]', '[{"text": "5 rows", "done": true}, {"text": "sources"}]'
    done = "UPDATE cards SET status = 'done', done_when = %s, delivered_at = %s WHERE id = %s"
    for items, delivered in ((no, "now"), (yes, None)):
        with session(world["app"], a["tenant"]) as c, pytest.raises(errors.CheckViolation, match="done_means_delivered"):
            c.execute(done, (items, delivered, a["card"]))
    with session(world["app"], a["tenant"]) as c:
        assert c.execute(done, (yes, "now", a["card"])).rowcount == 1


def test_work_cannot_point_at_another_tenant(world):
    a, b = world["a"], world["b"]
    for kw in ({"owner_id": b["agent"]}, {"goal_id": b["goal"]}):
        with session(world["app"], a["tenant"]) as c, pytest.raises(errors.ForeignKeyViolation):
            add_card(c, a, "x", **kw)
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.ForeignKeyViolation):
        c.execute("INSERT INTO agent_permissions (tenant_id, agent_id, app, tools) VALUES (%s, %s, 'slack', '{}')",
                  (a["tenant"], b["agent"]))


def test_a_finished_action_cannot_be_reopened(world):
    a = world["a"]
    with session(world["app"], a["tenant"]) as c:
        c.execute("UPDATE ledger SET status = 'unknown' WHERE id = %s", (a["action"],))
        c.execute("UPDATE ledger SET status = 'succeeded', external_id = 'm1' WHERE id = %s", (a["action"],))
        with pytest.raises(errors.RaiseException, match="already succeeded"):
            c.execute("UPDATE ledger SET status = 'started' WHERE id = %s", (a["action"],))


@pytest.mark.parametrize("tamper", ["UPDATE audit_log SET reason = 'x' WHERE seq = 2", "DELETE FROM audit_log WHERE seq = 2",
                                    "DELETE FROM audit_log WHERE seq = 1"])
def test_audit_log_notices_tampering(world, tamper):
    a = world["a"]
    with session(world["owner"], a["tenant"]) as c:  # the owner: the app role can't even try
        for action in ("one", "two"):
            add_audit(c, a, action)
        assert one(c, "SELECT count(*) FROM audit_log WHERE tenant_id = app.current_tenant()") == 3
        assert one(c, "SELECT app.audit_broken_at()") is None
        c.execute("SET LOCAL timezone = 'Asia/Kolkata'")  # the hash must not depend on who is looking
        assert one(c, "SELECT app.audit_broken_at()") is None
        c.execute(tamper + " AND tenant_id = app.current_tenant()")
        assert one(c, "SELECT app.audit_broken_at()") in (1, 2, 3)


def test_audit_numbers_and_times_cannot_be_forged(world):
    a = world["a"]
    with session(world["app"], a["tenant"]) as c:
        c.execute("INSERT INTO audit_log (tenant_id, seq, actor, action, decision, created_at, prev_hash, hash)"
                  " VALUES (%s, 99, 'agent:x', 'y', 'allowed', '2020-01-01', 'z', 'z')", (a["tenant"],))
        assert c.execute("SELECT seq, created_at > '2026-01-01', app.audit_broken_at() FROM audit_log ORDER BY seq DESC LIMIT 1"
                         ).fetchone() == (2, True, None)


# ------------------------------------------------------------------ forgetting

def test_privacy_role_forgets_everything_attached_but_only_its_tenant(world):
    a, b = world["a"], world["b"]
    with session(world["owner"], a["tenant"], role="app_privacy") as c:
        assert c.execute("DELETE FROM episodes WHERE id = %s", (b["episode"],)).rowcount == 0
        assert c.execute("DELETE FROM memories WHERE id = %s", (a["memory"],)).rowcount == 1
        assert c.execute("DELETE FROM episodes WHERE id = %s", (a["episode"],)).rowcount == 1
        for table in ("episodes", "episode_summaries", "feedback", "memories", "memory_versions",
                      "memory_evidence", "memory_embeddings", "memory_uses"):
            assert one(c, sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))) == 0, table


def test_app_role_cannot_forget(world):
    with session(world["app"], world["a"]["tenant"]) as c, pytest.raises(errors.InsufficientPrivilege):
        c.execute("DELETE FROM memories")
    with session(world["app"], world["a"]["tenant"]) as c, pytest.raises(errors.InsufficientPrivilege):
        c.execute("SET ROLE app_privacy")


def test_forgetting_the_newer_memory_keeps_the_older_one(world):
    a = world["a"]
    with session(world["owner"], a["tenant"]) as c:
        old, new = add_memory(c, a), add_memory(c, a)
        c.execute("UPDATE memories SET status = 'superseded', superseded_by = %s WHERE id = %s", (new, old))
        c.execute("SET LOCAL ROLE app_privacy")
        c.execute("DELETE FROM memories WHERE id = %s", (new,))
        assert c.execute("SELECT status, superseded_by FROM memories WHERE id = %s", (old,)).fetchone() == ("superseded", None)


# ------------------------------------------------------------------ chats and runs (0010)

def test_the_dispatcher_sees_ids_of_open_runs_and_nothing_else(world):
    a, b = world["a"], world["b"]
    with session(world["worker"], role="app_dispatch") as c:
        assert {a["run"], b["run"]} <= {r[0] for r in c.execute("SELECT id FROM runs").fetchall()}
    for query in ("SELECT task FROM runs", "SELECT title FROM runs", "UPDATE runs SET status = 'done'",
                  "SELECT text FROM messages", "SELECT output FROM run_steps", "SELECT name FROM tenants"):
        with session(world["worker"], role="app_dispatch") as c, pytest.raises(errors.InsufficientPrivilege):
            c.execute(query)
    with session(world["app"], a["tenant"]) as c:  # without that role, only your own
        assert [r[0] for r in c.execute("SELECT id FROM runs").fetchall()] == [a["run"]]


def test_chats_are_not_shared(world):
    a, b = world["a"], world["b"]
    with session(world["app"], a["tenant"]) as c:
        c.execute("INSERT INTO agents (tenant_id, name, role) VALUES (%s, 'Riya', 'Product manager')", (a["tenant"],))
        riya = one(c, "SELECT id FROM agents WHERE name = 'Riya'")
        with pytest.raises(errors.ForeignKeyViolation):  # another agent in this agent's chat
            add_run(c, {**a, "agent": riya}, "mixed", "chat", a["session"])
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.ForeignKeyViolation):
        add_run(c, a, "other company", "chat", b["session"])
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.UniqueViolation):  # one open chat each
        c.execute("INSERT INTO sessions (tenant_id, agent_id, user_id) VALUES (%s, %s, %s)", (a["tenant"], a["agent"], a["user"]))
    with session(world["app"], a["tenant"]) as c, pytest.raises(errors.UniqueViolation):  # the same request twice
        add_run(c, a, "seed")


# ------------------------------------------------------------------ the worker's own login (0011)

# Everything it may do, column by column. A new right must be added here too, so nobody gives one by accident.
WORKER_MAY = {
    ("runs", "SELECT"): "all", ("run_steps", "SELECT"): "all", ("run_steps", "INSERT"): "all",
    ("agent_versions", "SELECT"): "all",
    ("runs", "UPDATE"): {"status", "result", "tokens_in", "tokens_out", "usd", "dispatched_at", "started_at", "ended_at"},
    ("run_steps", "UPDATE"): {"title", "status", "input", "output", "links", "tries", "started_at", "ended_at"},
    ("messages", "INSERT"): {"tenant_id", "from_agent_id", "session_id", "run_id", "text", "idempotency_key"},
    # 0017: it adds cards that wait, and can't change one. It reads what an agent has to know
    ("cards", "INSERT"): {"tenant_id", "title", "brief", "done_when", "for_role", "made_by", "deadline", "idempotency_key"},
    ("cards", "SELECT"): {"tenant_id", "id", "title", "owner_id", "for_role", "deadline", "status", "status_reason",
                          "done_when", "idempotency_key", "created_at", "updated_at"},
    ("card_events", "INSERT"): "all", ("card_events", "SELECT"): {"tenant_id", "idempotency_key"},
    ("agents", "SELECT"): {"tenant_id", "id", "name"},
    ("messages", "SELECT"): {"tenant_id", "id", "session_id", "run_id", "from_user_id", "text", "created_at"},
    ("sessions", "SELECT"): {"tenant_id", "id", "user_id"},
    ("vault_files", "SELECT"): {"tenant_id", "user_id", "name", "content"},
    ("company_settings", "SELECT"): {"tenant_id", "settings"},
}


def test_the_worker_has_exactly_these_rights(world):
    with session(world["worker"]) as c:
        assert one(c, "SELECT current_user") == "worker_user"
        rows = c.execute("""
            SELECT t.relname, r.name, count(*) FILTER (WHERE has_column_privilege(t.oid, a.attnum, r.name)) = count(*),
                   array_agg(a.attname::text) FILTER (WHERE has_column_privilege(t.oid, a.attnum, r.name)),
                   bool_or(has_table_privilege(t.oid, 'DELETE, TRUNCATE'))
              FROM pg_class t JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum > 0 AND NOT a.attisdropped
             CROSS JOIN unnest(ARRAY['SELECT', 'INSERT', 'UPDATE']) AS r(name)
             WHERE t.relnamespace = 'public'::regnamespace AND t.relkind IN ('r', 'p', 'v', 'm') GROUP BY 1, 2""").fetchall()
        assert {(t, right): "all" if every else set(cols) for t, right, every, cols, _ in rows if cols} == WORKER_MAY
        assert not any(deletes for *_, deletes in rows)
        assert c.execute("SELECT rolsuper, rolbypassrls, rolcreaterole FROM pg_roles WHERE rolname = current_user"
                         ).fetchone() == (False, False, False)
        assert c.execute("SELECT roleid::regrole::text, inherit_option, admin_option FROM pg_auth_members"
                         " WHERE member = 'worker_user'::regrole").fetchall() == [("app_dispatch", False, False)]
        assert not one(c, "SELECT has_schema_privilege('auth', 'USAGE')")


@pytest.mark.parametrize("attack", [
    "UPDATE agent_permissions SET tools = '{gmail_send}'",
    "INSERT INTO agent_permissions (tenant_id, agent_id, app, tools) SELECT tenant_id, agent_id, 'slack', '{}' FROM runs",
    "UPDATE company_settings SET settings = '{\"dailyUsd\": 5000}'",
    "UPDATE cards SET budget = '{\"usd\": 5000}'",
    "UPDATE agents SET role = 'Manager'",
    "INSERT INTO runs (tenant_id, agent_id, kind, title, task, idempotency_key)"
    " SELECT tenant_id, agent_id, 'background', 'x', 'x', 'x' FROM runs",
    "UPDATE runs SET agent_id = agent_id",
    "UPDATE runs SET stop_requested_at = NULL",
    "INSERT INTO audit_log (tenant_id, actor, action, decision) SELECT tenant_id, 'agent:x', 'x', 'allowed' FROM runs",
    "INSERT INTO messages (tenant_id, from_user_id, text, idempotency_key) SELECT tenant_id, id, 'do it', 'x' FROM runs",
    "UPDATE usage SET usd = 0",
    "UPDATE agents SET revoked_at = NULL",
    "UPDATE runs SET read_private_at = NULL",
    "UPDATE sessions SET read_private_at = NULL",
    "UPDATE runs SET agent_version = 1",
    "INSERT INTO agent_versions SELECT * FROM agent_versions",
    "SET ROLE app_user",
])
def test_the_worker_cannot_give_itself_more(world, attack):
    with session(world["worker"], world["a"]["tenant"]) as c, pytest.raises(errors.InsufficientPrivilege):
        c.execute(attack)


def test_a_run_that_ended_stays_ended(world):
    a = world["a"]
    with session(world["worker"], a["tenant"]) as c:
        assert c.execute("UPDATE runs SET status = 'done', ended_at = now() WHERE id = %s", (a["run"],)).rowcount == 1
        c.execute("UPDATE runs SET usd = 1 WHERE id = %s", (a["run"],))  # a late cost still counts
        with pytest.raises(errors.RaiseException, match="already ended"):
            c.execute("UPDATE runs SET status = 'running', ended_at = NULL WHERE id = %s", (a["run"],))


# ------------------------------------------------------------------ versions and revoking (0012)

def version(c, t):
    return one(c, "SELECT version FROM agents WHERE id = %s", (t["agent"],))


def test_every_change_of_an_agent_is_a_new_version(world):
    a = world["a"]
    with session(world["app"], a["tenant"]) as c:
        first = version(c, a)
        c.execute("UPDATE agents SET name = 'New name', role_config = role_config WHERE id = %s", (a["agent"],))
        c.execute("UPDATE agent_permissions SET tools = tools WHERE agent_id = %s", (a["agent"],))
        assert version(c, a) == first  # a name or nothing new is no version
        old_run = add_run(c, a, "before")
        c.execute("UPDATE agents SET role_config = '{\"model\": \"m2\"}' WHERE id = %s", (a["agent"],))
        c.execute("UPDATE agent_permissions SET tools = '{gmail_search,gmail_send}' WHERE agent_id = %s", (a["agent"],))
        c.execute("DELETE FROM agent_permissions WHERE agent_id = %s", (a["agent"],))
        rows = c.execute("SELECT version - %s, role_config->>'model', apps FROM agent_versions WHERE agent_id = %s AND version >= %s"
                         " ORDER BY version", (first, a["agent"], first)).fetchall()
        one_tool, two_tools = {"gmail": ["gmail_search"]}, {"gmail": ["gmail_search", "gmail_send"]}
        assert rows == [(0, None, one_tool), (1, "m2", one_tool), (2, "m2", two_tools), (3, "m2", {})]
        new_run = add_run(c, a, "after")
        seen = dict(c.execute("SELECT id, agent_version - %s FROM runs WHERE id = ANY(%s)", (first, [old_run, new_run])).fetchall())
        assert seen == {old_run: 0, new_run: 3}  # a run keeps the version it began with


@pytest.mark.parametrize("attack", [
    "UPDATE agent_versions SET role = 'Manager'", "DELETE FROM agent_versions", "UPDATE agents SET version = 1",
    "INSERT INTO agent_versions SELECT * FROM agent_versions", "UPDATE runs SET agent_version = 1",
])
def test_not_even_the_web_app_can_rewrite_a_version(world, attack):
    with session(world["app"], world["a"]["tenant"]) as c, pytest.raises(errors.InsufficientPrivilege):
        c.execute(attack)


def test_the_database_fills_in_the_version_whatever_was_sent(world):
    a = world["a"]
    with session(world["app"], a["tenant"]) as c:
        sent = one(c, "INSERT INTO runs (tenant_id, agent_id, kind, title, task, idempotency_key, agent_version)"
                      " VALUES (%s, %s, 'background', 'x', 'x', 'lie', 999) RETURNING agent_version", (a["tenant"], a["agent"]))
        assert sent == version(c, a)


def test_a_revoked_agent_stops_and_can_not_start(world):
    a, b = world["a"], world["b"]
    with session(world["app"], a["tenant"]) as c:
        colleague = one(c, "INSERT INTO agents (tenant_id, name, role) VALUES (%s, 'Sara', 'gtm') RETURNING id", (a["tenant"],))
        going, other = add_run(c, a, "going"), add_run(c, {**a, "agent": colleague}, "other")
        assert c.execute("UPDATE agents SET revoked_at = now() WHERE id = %s", (b["agent"],)).rowcount == 0  # not our agent
        c.execute("UPDATE agents SET revoked_at = now() WHERE id = %s", (a["agent"],))
        stopping = "SELECT stop_requested_at IS NOT NULL FROM runs WHERE id = %s"
        assert (one(c, stopping, (going,)), one(c, stopping, (other,))) == (True, False)
        with pytest.raises(psycopg.Error, match="revoked") as refused, c.transaction():
            add_run(c, a, "again")
        assert refused.value.sqlstate == "AK001"
        c.execute("UPDATE agents SET revoked_at = NULL WHERE id = %s", (a["agent"],))
        assert add_run(c, a, "again")


def test_a_layoff_cancels_the_open_cards_of_that_agent_only(world):
    a = world["a"]
    with session(world["app"], a["tenant"]) as c:
        colleague = one(c, "INSERT INTO agents (tenant_id, name, role) VALUES (%s, 'Sara', 'gtm') RETURNING id", (a["tenant"],))
        add = ("INSERT INTO cards (tenant_id, title, owner_id, status, claimed_by, lease_until, idempotency_key)"
               " VALUES (%s, 'x', %s, %s, %s, CASE WHEN %s THEN now() END, %s) RETURNING id")
        card = lambda owner, status, claim=None: one(  # noqa: E731
            c, add, (a["tenant"], owner, status, claim, claim is not None, f"{owner}{status}"))
        ready, busy, failed = card(colleague, "ready"), card(colleague, "in_progress", "run"), card(colleague, "failed")
        others = card(a["agent"], "ready")
        c.execute("UPDATE agents SET revoked_at = now() WHERE id = %s", (colleague,))
        status = "SELECT status || coalesce(claimed_by, '') FROM cards WHERE id = %s"
        assert [one(c, status, (x,)) for x in (ready, busy, failed, others)] == ["cancelled", "cancelled", "failed", "ready"]
        assert one(c, "SELECT count(*) FROM card_events WHERE agent_id = %s", (colleague,)) == 2


def test_the_manager_can_not_be_laid_off(world):
    a = world["a"]
    with session(world["app"], a["tenant"]) as c:
        boss = one(c, "INSERT INTO agents (tenant_id, name, role) VALUES (%s, 'Rox', 'Manager') RETURNING id", (a["tenant"],))
        with pytest.raises(psycopg.errors.CheckViolation, match="manager_stays"):
            c.execute("UPDATE agents SET revoked_at = now() WHERE id = %s", (boss,))


# ------------------------------------------------------------------ search and migrations

def test_vector_and_keyword_search_work_as_the_app(world):
    a = world["a"]
    with session(world["app"], a["tenant"]) as c:
        assert c.execute("SELECT memory_id, embedding <=> '[1,0,0]' FROM memory_embeddings WHERE embed_model = %s"
                         " ORDER BY 2 LIMIT 5", (MODEL,)).fetchall() == [(a["memory"], 0.0)]
        assert one(c, "SELECT id FROM memories WHERE search_tsv @@ websearch_to_tsquery('english', 'companies')") == a["memory"]


def test_migrations_run_once_and_cannot_be_edited(world):
    assert migrate(world["owner"]) == []
    with tempfile.TemporaryDirectory() as folder:  # not tmp_path: its shared temp folder is unreadable on this laptop
        for f in migration_files():
            (Path(folder) / f.name).write_text(f.read_text(encoding="utf-8") + "-- edited\n", encoding="utf-8")
        with pytest.raises(RuntimeError, match="edited after"):
            migrate(world["owner"], folder=Path(folder))


# =====================================================================================
# RESULTS (newest last)
# =====================================================================================
#
# 2026-12-22  Phase 0. Windows laptop, Docker, Postgres 18.7, pgvector 1.0.0, psycopg 3.3.10.
#   56 passed in 3.2 s. 13 tables. Rows leaked across tenants: 0. History rewrites allowed: 0.
#   Do the tests notice broken security? Three deliberately broken copies of the migrations:
#     memory_uses without app.protect()      -> 4 failed
#     write policy changed to CHECK (true)   -> 11 failed
#     app_user allowed to UPDATE episodes... -> 4 failed
#   Not covered: Neon and RDS, connection poolers, agent/user/team scope filtering (Phase 2).
#
# 2026-12-28  Migration 0009 (goals, cards, messages, ledger, usage, web calls, permissions, audit log): 99 passed in 5.7 s.
#   The same card twice, a card in another company's goal and an edited audit row are all refused.
#   Not covered: rows missing at the very end of the audit log can't be noticed.
#
# 2026-12-29  Migration 0011 (the worker's own login): with test_auth_db.py and test_tools.py, 151 passed in 20.8 s.
#   As the worker: 12 ways to get more rights, all refused by Postgres. Before 0011 the worker used app_user. We tried
#   three of them with that login (a write permission, a $5,000 budget, a false audit row) and all three worked.
#   Not covered: a worker that is taken over can still act as any company, for runs that are active.
#
# 2026-12-30  Migration 0012 (versions, revoking, the private-data mark): with test_auth_db.py and test_tools.py,
#   166 passed in 112 s, while the worker tests ran next to it.
