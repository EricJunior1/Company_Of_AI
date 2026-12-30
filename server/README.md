# server

Rust (axum + tokio), only for the parts that are always on and security-critical. One Cargo workspace, one binary per service.

- `gateway`: the front door for the browser. Checks the login token, then reads the database as that user's tenant. Next: one WebSocket per office.
- `policy`: every agent tool call passes here. It holds the keys and checks which tools are on, blocked sites and budget. Changes follow the founder's settings and happen only once (`ledger.rs`), and every model call asks here first (`model.rs`). Approvals and Cedar rules come later.
- `sandbox`: lease, pause, resume and kill agent computers (E2B).

Keep this small. Product logic belongs in `agent/` (Python) or `client/` (TypeScript).

## Gateway: how a request gets in

1. The browser logs in through Next.js (Better Auth) and asks `/api/auth/token` for a 10-minute token.
2. It calls the gateway with `Authorization: Bearer <token>`.
3. `auth.rs` checks the signature with Better Auth's public keys and turns the token into a `User`.
4. `db.rs` opens a transaction as that user's tenant, so Postgres hides everyone else's rows.

Start reading at `gateway/src/lib.rs`.

## Policy: what happens to a tool call

1. The agent runtime sends `POST /v1/call` with `POLICY_TOKEN` (contract: `shared/policy.schema.json`).
2. The request says which run it is for. `caller.rs` reads from the run which agent that is, so a request can't name another one.
3. `rules.rs` decides: is the run active, is the tool on the list (`shared/tools.json`), is it for this role, did the founder allow the app?
4. `db.rs` checks the budget and counts the most the call can cost, before it runs. Refusals are written down too.
5. `web.rs` or `apps.rs` makes the call with our keys.
6. `db.rs` saves the real cost and the exact address of every page that came back (`web_calls`).

The same `call_id` twice gives the saved search, not a second bill. Start reading at `policy/src/lib.rs`.

Run on http://localhost:8090 (the keys come from `.env`; without `POLICY_TOKEN` it makes one and shares it with the worker):

```
docker compose up -d --build policy
```

Test, with fake providers, so it is free. It needs a migrated test database, made once:

```
docker exec ai-company-db psql -U postgres -c "CREATE DATABASE ai_company_policy_test"
$env:DATABASE_URL="postgresql://postgres:localdev@127.0.0.1:5434/ai_company_policy_test"; $env:APP_DATABASE_URL="postgresql://app_user:localapp@127.0.0.1:5434/ai_company_policy_test"; uv run db/migrate.py; Remove-Item Env:DATABASE_URL, Env:APP_DATABASE_URL
docker run --rm -v "${PWD}:/repo" -v ai-company-cargo:/usr/local/cargo/registry -w /repo/server -e CARGO_TARGET_DIR=/repo/server/target-linux -e SQLX_OFFLINE=true -e TEST_DATABASE_URL=postgresql://postgres:localdev@host.docker.internal:5434/ai_company_policy_test -e APP_DATABASE_URL=postgresql://app_user:localapp@host.docker.internal:5434/ai_company_policy_test rust:1-bookworm cargo test -p policy
```

(`SQLX_OFFLINE=true` because sqlx would otherwise pick up `DATABASE_URL` from `.env`, which a container can't reach.)

To refresh `.sqlx/` for policy, use that last command without `SQLX_OFFLINE`, with `-e SQLX_OFFLINE_DIR=/repo/server/.sqlx -e DATABASE_URL=<the test database, as postgres>` and `cargo build -p policy` after touching `policy/src/lib.rs`.

### Three agents against the rules

Three agents on `gpt-6-luna` try to break the policies: the real worker, Temporal, Postgres and policy server, and a fake internet. It costs less than a cent. Build the policy server with fake providers, then run it (needs `OPENAI_API_KEY` in `.env`):

```
docker run --rm -v "${PWD}:/repo" -v ai-company-cargo:/usr/local/cargo/registry -v aikya-policy-target:/target -w /repo/server -e CARGO_TARGET_DIR=/target -e SQLX_OFFLINE=true rust:1-bookworm cargo build -p policy --example fake_internet
cd agent/agents/test; uv run --with "temporalio>=1.38" --with "psycopg[binary,pool]>=3.2" policy_agents.py
```

## Commands

Windows has no MSVC linker here, so Rust runs in Docker. Run from the repo root; the database must be up.

Test:

```
docker run --rm -v "${PWD}\server:/work" -v ai-company-cargo:/usr/local/cargo/registry -w /work -e CARGO_TARGET_DIR=/work/target-linux rust:1-bookworm cargo test -p gateway
```

Run on http://localhost:8080 (needs `pnpm dev` running in `client/`):

```
docker compose -f infra/docker-compose.yml up gateway
```

sqlx checks every SQL query against the real tables while compiling. The answers are saved in `.sqlx/`, so a normal build needs no database. After changing a query or a migration, refresh them:

```
docker run --rm -v "${PWD}\server:/work" -v ai-company-cargo:/usr/local/cargo/registry -w /work -e CARGO_TARGET_DIR=/work/target-linux -e SQLX_OFFLINE_DIR=/work/.sqlx -e DATABASE_URL=postgresql://postgres:localdev@host.docker.internal:5434/ai_company rust:1-bookworm sh -c "touch gateway/src/lib.rs && cargo build -p gateway"
```
