# server/ — FastAPI Backend And Composition Root

Applies on top of [root AGENTS.md](../AGENTS.md).

## Shape And Startup

`main.py` is the stable Uvicorn entry point. `calc_translation/app.py` initializes
shared services, storage, and viewer coordination. It mounts router factories
from `calc_translation/api/` and serves the
Vite bundle from `web/dist`; unknown
`/api` or `/ws` paths must not fall back to HTML. Keep HTTP handlers thin and put session
and integration work with the owning service.

- Work from `server/` for direct Python commands. Install from `requirements.txt`.
  Run `python -m uvicorn main:app --reload`. FastAPI manages the optional
  Zoom SDK poller through its startup and shutdown hooks.
- Docker starts one non-root Uvicorn worker. Standalone-only deployments do
  not require Zoom credentials or an importable RTMS SDK.
- `calc_translation/storage/database/orm.py` uses async SQLAlchemy. Startup creates declared tables and applies
  `models.POST_CREATE_STATEMENTS` only on PostgreSQL. Update the models in that package and verify both dialects
  when changing stored contracts; do not rely on table creation to migrate existing data.

## Configuration And Storage

- Use `env.example` as the template for `server/env`. `calc_translation/config.py` also accepts
  `server/.env`; process environment takes precedence. Never load real settings into tests.
- Without `DATABASE_URL`, durable records use `server/data/database.db` locally
  (`/server/data/database.db` in Docker). Set `DATABASE_URL` for PostgreSQL.
- Without `REDIS_URL`, live metadata, leases, and history are process-local.
  Run one API worker and one replica in that mode. Redis is required for
  cross-instance coordination. Configured database or Redis connection failures do
  not select a fallback. SQLite does not automatically import PostgreSQL data.
- `DATA_DIR` defaults to `server/data/` locally and `/server/data` in Docker.
  `calc_translation/data_paths.py` owns the paths for `database.db`, `sessions/` (transcripts and
  summaries), `bug-reports/` (diagnostic attachments), and `logs/` (server and
  per-session logs). Keep runtime files out of source directories.
- Only serve artifacts through the appropriate authenticated routes. Replicas
  serving transcript files need common session storage but should keep their
  log directories private to each instance.

## Commands And Tests

Use focused pytest first: `python -m pytest -q -o addopts='' tests/<area>/<file>.py`
from `server/`. Reuse the fakes in `tests/helpers.py` and mock provider traffic.
From the root, `make server-test-gates server-ttft-test` runs the regular backend
checks; `PYTHON` can select a different interpreter. `make server-ttft-live`
is opt-in and needs Soniox credentials and ffmpeg.

Use async I/O on request and live-session paths. Keep typed API payloads where
appropriate, group imports by source, and use the existing module logging convention.

## Container Deployment

Copy [env.example](env.example) to `server/env`, set provider credentials, a
`JWT_SECRET_KEY`, and a Fernet `ENCRYPTION_KEY`, and keep the populated file
untracked. Keep provider settings with their owners: [live services](calc_translation/meetings/live/AGENTS.md)
for Soniox and Qwen, [post-meeting services](calc_translation/meetings/post_meeting/AGENTS.md) for
Ollama and Graph, and [Zoom RTMS](calc_translation/providers/zoom_rtms/AGENTS.md#configuration-and-rollback)
for the bridge.

From the repository root:

```sh
docker run -d --name calc-translation --restart unless-stopped \
  --env-file server/env \
  -p 127.0.0.1:8000:8000 \
  -v calc-translation-data:/server/data \
  ghcr.io/jcarpenter-uam/calc-translation/translation-server:latest
```

- Forward HTTPS app traffic and the signed `POST /zoom` webhook to `8000`.
  When upgrading from the separate bridge, switch the proxy's webhook upstream
  from `8080` to `8000` without changing the public URL. Preserve WebSocket upgrade
  headers for client routes. A containerized proxy can use the same Docker network
  instead of published host ports.
- Mount all of `/server/data` to persist SQLite and its WAL files, artifacts,
  and logs. On upgrade, keep the database configuration and credentials.
  Stop the old app and back up its volumes before moving files. Retain the
  existing database and merge the old `/app/output/<integration>/` into
  `/server/data/sessions/<integration>/`, `/app/output/bug-reports/` into
  `/server/data/bug-reports/`, and `/app/logs/<integration>/` into
  `/server/data/logs/sessions/<integration>/`. Move `/app/server.log` and any
  rotated copies into `/server/data/logs/`. Preserve filenames and ownership.
  The app does not silently move or delete legacy files on startup.
- Check `:8000/healthz` for the API and `:8000/zoom/healthz` for the enabled
  Zoom poller. Scrape only `:8000/api/metrics`; it reads RTMS counters directly.
- Release CI builds from Git. For a local image, use a clean checkout or
  `git archive --format=tar.gz HEAD | docker build -t calc-translation:local -`.
  Do not send a working directory with local secrets to the builder.

## Live Cutover Checklist

1. Validate the public webhook URL in Zoom. In a two-speaker meeting, verify
   audio, distinct speaker labels, and partial and final captions.
2. Join from web and desktop. Join late and change languages to check replay
   and backfill. Repeat with standalone capture in one- and two-way modes.
3. Interrupt primary RTMS with a standby active. Verify that captions recover
   without closing the session. Check API restart too; without a fresh Zoom start
   or interruption event, the stream may need a restart.
4. End the meeting normally. Check the last words in the WebVTT export and
   attendee summaries and transcripts. If using multiple replicas, download
   through a different replica from the one that produced the artifact.
5. Revoke a disposable Zoom stream. Check that ingest stops, managed artifacts are
   removed, and pending local mail work is canceled. Delivered mail is not retractable.
6. Measure median and p95 join and audio-to-viewer latency at expected concurrency.
   The deterministic first-token test is not a production latency benchmark.

## Routing Table

| Work | Read |
| --- | --- |
| Config, auth helpers, logging | [Package guide](calc_translation/AGENTS.md) |
| HTTP routes, WebSocket admission, downloads | [api/AGENTS.md](calc_translation/api/AGENTS.md) |
| Audio, replay, Redis coordination, backlog | [Live meetings guide](calc_translation/meetings/live/AGENTS.md) |
| Artifacts, summaries, email, deletion | [Post-meeting guide](calc_translation/meetings/post_meeting/AGENTS.md) |
| Provider access and lifecycle | [Providers guide](calc_translation/providers/AGENTS.md), including its Zoom RTMS guide when applicable |
