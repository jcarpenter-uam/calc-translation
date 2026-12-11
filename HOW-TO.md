# Deploy CALC Translation

The `translation-server` image serves the web bundle and API on `8000`. When
enabled, the Python Zoom RTMS bridge runs on `8080` as a separate process in
the same container. Both run as non-root.

## Start the application

1. Save your configuration as `server/env`, using
   [`server/env.example`](server/env.example) as a template. Keep it untracked.
   `CALC_ENV_FILE` can point Compose to another file.
2. Set `DATABASE_URL` and `REDIS_URL` for your PostgreSQL and Redis services, then
   run `docker compose up -d` from the repository root. For disposable local
   testing, run `docker compose --profile local-infra up -d` instead. Within
   Compose the database and Redis hosts are `postgres` and `redis`; the example
   database user and database are `calc` and `calc_translation`. If you set
   `CALC_POSTGRES_PASSWORD`, use the same password in `DATABASE_URL`. Do not
   use the development password in production.
3. Point public app traffic to port `8000` and preserve WebSocket upgrade
   headers at the proxy. Route the public HTTPS Zoom webhook URL ending in
   `/zoom` to port `8080`. The [Compose file](compose.yaml) binds host ports to
   loopback by default; a containerized proxy can instead use the Compose network.

Release CI builds from Git. For a local image build, use a clean checkout or
`git archive --format=tar.gz HEAD | docker build -t calc-translation:local -`.
Do not build from a working tree containing local secrets or build artifacts.

## Provider settings

- **Soniox:** `SONIOX_API_KEY` is used by the API for `stt-rt-v6`. Never put it
  in web or desktop configuration.
- **Zoom:** The user-managed Marketplace app needs `meeting:read:meeting_audio`
  and the RTMS started, interrupted (where available), and stopped events.
  Configure `ZM_RTMS_CLIENT`, `ZM_RTMS_SECRET`, `ZM_RTMS_WEBHOOK_SECRET` (Zoom's
  separate Secret Token), `ZM_PRIVATE_KEY`, and `ZM_PUBLIC_KEY`.
  `ZM_WEBHOOK_SECRET` remains an alias. The key pair is for internal bridge
  calls, not webhook validation. PEM values can use `\n` escapes.
- **Other providers:** Configure Alibaba DashScope for Qwen backfill, Ollama
  for summaries, and Microsoft Graph for attendee mail. An application
  container cannot use `localhost` to reach a separate Ollama service.

The template disables Zoom. Use `ZOOM_RTMS_ENABLED=true` after configuring it,
or `auto` to start the bridge when its private key is present. Use `false` for
standalone-only installs or an external bridge. The SDK installs on glibc
Linux x86-64 and macOS ARM64. If the API host is unsupported, keep the bridge
on a supported host and set `BASE_SERVER_URL` to the API's `/ws/transcribe` base.
Never route the same meeting to both bridges.

## Health, metrics, and upgrades

- Check the API at `:8000/healthz` and the bridge poller at `:8080/healthz`.
  Scrape **only `:8000/api/metrics`** for both processes. The bridge snapshot
  updates every second; missing or older-than-five-second samples are omitted
  without affecting API metrics. Keep the scrape endpoint behind your
  monitoring network or proxy.
- For an external Python bridge, set `ZM_RTMS_METRICS_FILE` in both processes to
  the same private shared path if you want its metrics included.
- Keep PostgreSQL data, Redis configuration, app secrets, and the `/app/output`
  and `/app/logs` mounts when upgrading. Replicas serving transcript downloads
  need a shared `/app/output` mount. If you previously used the old Compose
  project's default name `deploy`, run `docker compose -p deploy up -d` to
  keep using its volumes.
- To roll back Zoom ingest, disable the built-in bridge, start the previously
  published Node bridge image, and route the webhook back to it. During that
  rollback, scrape the old bridge's metrics separately.

## Live cutover checklist

1. Validate the public webhook URL in the Zoom Marketplace. With two speakers,
   verify intelligible audio, distinct speaker labels, and live partial and final
   captions.
2. Join from web and desktop, join late, then change languages. Check replay
   and backfill. Repeat with standalone capture in one- and two-way modes.
3. Interrupt the primary RTMS stream while a standby is active. Captions
   should recover without ending the session. Also test API disconnect and
   bridge restart. If Zoom does not send a fresh start or interruption event
   after a bridge restart, you may need to restart the Zoom stream.
4. End normally. Verify the final words appear in the WebVTT export and
   attendees receive their expected summaries and transcripts. If using
   multiple API replicas, download through one that didn't write the export.
5. Revoke a disposable Zoom stream. Verify the bridge stops, the managed
   artifacts are removed, and pending local summary/mail work is canceled.
   CALC cannot recall already delivered email.
6. Measure median and p95 join and audio-to-viewer latency under expected
   concurrency. The deterministic first-token test is not a production
   latency benchmark.

Graceful API shutdown gives post-meeting work time to finish. It is not a
durable queue; an abrupt stop can still interrupt summary or email delivery.

For code ownership and developer verification, start with [AGENTS.md](AGENTS.md).
