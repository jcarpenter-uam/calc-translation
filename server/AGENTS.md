# server/ — FastAPI Backend And Composition Root

Applies on top of [root AGENTS.md](../AGENTS.md).

## Shape And Startup

`main.py` initializes shared services, the database and live-store backends, and
viewer coordination. It mounts router factories from `api/` and serves the
Vite bundle from `web/dist`; unknown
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

## Container Deployment

Copy [env.example](env.example) to `server/env`, set provider credentials, a
`JWT_SECRET_KEY`, and a Fernet `ENCRYPTION_KEY`, and keep the populated file
untracked. Keep provider settings with their owners: [live services](services/live/AGENTS.md)
for Soniox and Qwen, [post-meeting services](services/post_meeting/AGENTS.md) for
Ollama and Graph, and [Zoom RTMS](integrations/zoom_rtms/AGENTS.md#configuration-and-rollback)
for the bridge.

From the repository root:

```sh
docker run -d --name calc-translation --restart unless-stopped \
  --env-file server/env \
  -p 127.0.0.1:8000:8000 -p 127.0.0.1:8080:8080 \
  -v calc-translation-data:/server/data \
  -v calc-translation-output:/app/output \
  -v calc-translation-logs:/app/logs \
  ghcr.io/jcarpenter-uam/calc-translation/translation-server:latest
```

- Both processes run as non-root. Omit the `8080` mapping when Zoom is disabled.
  Forward HTTPS app traffic to `8000` with WebSocket upgrade headers, and the
  Zoom webhook `/zoom` to `8080`. A containerized proxy can use the same Docker
  network instead of published host ports.
- Mount all of `/server/data` for SQLite, including its WAL files. On upgrade,
  preserve the configured database URL, credentials, and output/log volumes.
  If moving off Compose, find existing volume names with `docker volume ls`
  and reuse them instead of the example names.
- Check `:8000/healthz` for the API and `:8080/healthz` for the enabled bridge.
  Scrape only `:8000/api/metrics` on the monitoring network. RTMS samples are
  updated every second and omitted if absent or more than five seconds old.
- Release CI builds from Git. For a local image, use a clean checkout or
  `git archive --format=tar.gz HEAD | docker build -t calc-translation:local -`.
  Do not send a working directory with local secrets to the builder.

## Live Cutover Checklist

1. Validate the public webhook URL in Zoom. In a two-speaker meeting, verify
   audio, distinct speaker labels, and partial and final captions.
2. Join from web and desktop. Join late and change languages to check replay
   and backfill. Repeat with standalone capture in one- and two-way modes.
3. Interrupt primary RTMS with a standby active. Verify that captions recover
   without closing the session. Check API disconnect and bridge restart too;
   without a fresh Zoom start or interruption event, the stream may need a restart.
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
| Config, auth helpers, logging, supervisor | [core/AGENTS.md](core/AGENTS.md) |
| HTTP routes, WebSocket admission, downloads | [api/AGENTS.md](api/AGENTS.md) |
| Audio, replay, Redis coordination, backlog | [services/live/AGENTS.md](services/live/AGENTS.md) |
| Artifacts, summaries, email, deletion | [services/post_meeting/AGENTS.md](services/post_meeting/AGENTS.md) |
| Provider access and lifecycle | [integrations/AGENTS.md](integrations/AGENTS.md), including its Zoom RTMS guide when applicable |
