# infra

- `docker-compose.yml`: local development database (Postgres with pgvector), plus an optional `gateway` service (the Rust gateway on http://localhost:8080, behind the `gateway` profile, so it is not started by default).
- `blender/`: Blender scripts that build and bake the office and agent scenes and export them as `.glb` files for the web app.
- `e2b/`: the E2B agent desktop template (Playwright and Chromium preinstalled) and the browser scripts copied into it.
- `workers/`: only a README today; the Python background jobs that will run as Temporal Cloud workers are planned.

Planned, not in this folder yet: Valkey, Terraform for AWS, and k6 load tests and chaos scripts.
