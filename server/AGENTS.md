# server/ — FastAPI Backend And Composition Root

Applies on top of [root AGENTS.md](../AGENTS.md).

## Shape And Startup

`main.py` initializes shared services, the database and live-store backends, and
viewer coordination, and
mounts router factories from `api/`. It serves the Vite bundle from `web/dist`; unknown
`/api` or `/ws` paths must not fall back to HTML. Keep HTTP handlers thin and put session
and integration work with the owning service.

- Work from `server/` for direct Python commands. Install from `requirements.txt`.
  Run the API with `python -m uvicorn main:app --reload`. The bridge can be run
  independently as `python -m integrations.zoom_rtms`.
- In Docker, `core/process_supervisor.py` runs the two processes. Standalone-only
  deployments should not need bridge credentials or a running bridge.
- `core/orm.py` uses async SQLAlchemy. Startup creates declared tables and applies
  `models.POST_CREATE_STATEMENTS` only on PostgreSQL. Update `models/` and verify both dialects
  when changing stored contracts; do not rely on table creation to migrate existing data.

## Configuration And Storage

- Use `env.example` as the template for `server/env`. `core/config.py` also accepts
  `server/.env`; process environment takes precedence. Never load real settings into tests.
- Without `DATABASE_URL`, durable records use `server/data/database.db` locally
  (`/server/data/database.db` in Docker). Set `DATABASE_URL` for PostgreSQL.
- Without `REDIS_URL`, live metadata, leases, and history are process-local.
  Run one API worker and one replica in that mode. Redis is required for
  cross-instance coordination. Configured database or Redis connection failures do
  not select a fallback. SQLite does not automatically import PostgreSQL data.
- `server/output/` and `server/logs/` are runtime directories (`/app/output` and
  `/app/logs` in Docker). Only serve artifacts through the appropriate authenticated
  routes. Replicas serving transcript files need a common output mount.

## Commands And Tests

Use focused pytest first: `python -m pytest -q -o addopts='' tests/<file>.py`
from `server/`. Reuse the fakes in `tests/helpers.py` and mock provider traffic.
From the root, `make server-test-gates server-ttft-test` runs the regular backend
checks; `PYTHON` can select a different interpreter. `make server-ttft-live`
is opt-in and needs Soniox credentials and ffmpeg.

Use async I/O on request and live-session paths. Keep typed API payloads where
appropriate, group imports by source, and use the existing module logging convention.

## Routing Table

| Work | Read |
| --- | --- |
| Config, auth helpers, logging, supervisor | [core/AGENTS.md](core/AGENTS.md) |
| HTTP routes, WebSocket admission, downloads | [api/AGENTS.md](api/AGENTS.md) |
| Audio, replay, Redis coordination, backlog | [services/live/AGENTS.md](services/live/AGENTS.md) |
| Artifacts, summaries, email, deletion | [services/post_meeting/AGENTS.md](services/post_meeting/AGENTS.md) |
| Provider access and lifecycle | [integrations/AGENTS.md](integrations/AGENTS.md), including its Zoom RTMS guide when applicable |
