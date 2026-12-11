# server/calc_translation/providers/zoom_rtms/ — Zoom Media Runtime

Applies on top of [providers guide](../AGENTS.md). Also read the
[API guide](../../api/AGENTS.md) and [live service guide](../../meetings/live/AGENTS.md)
when changing what crosses the ingest boundary.

- `runtime.py` owns the optional SDK poller and starts/stops with FastAPI.
  `webhook.py` serves signed `POST /zoom` and `GET /zoom/healthz` on the same
  API port (`8000` by default). Keep URL validation, webhook signature checks,
  and RTMS join credentials distinct.
- `streams.py` owns stream lifecycle, duplicate event handling, reconnects,
  and primary/standby promotion. A new start for an already active stream can be a
  recovery event, not a duplicate. Distinguish recoverable interruption, actual end,
  and revocation; do not send `session_end` on promotion or interruption.
- Configure speaker-attributed audio for the Soniox input contract:
  16 kHz mono PCM. `ingest.py` forwards it with speaker metadata over the
  authenticated `/ws/transcribe/zoom/...` socket. Keep audio buffering bounded,
  and do not assume lossless replay after a process restart.
- Revocation stops forwarding and calls the session-scoped internal control route.
  Coordinate managed asset removal with the
  [post-meeting guide](../../meetings/post_meeting/AGENTS.md); already delivered
  email cannot be recalled by CALC.
- `/api/metrics` reads RTMS counters in process; do not add a file handoff or
  a second endpoint. Legacy Zoom process CPU/RSS metrics describe the shared
  API process, not independent bridge resource usage. `calc_translation_zoom_poller_up`
  indicates whether the SDK poller is running when Zoom is enabled.
- The pinned SDK installs from `server/requirements.txt` where supported:
  glibc Linux x86-64 or macOS ARM64. Preserve standalone startup elsewhere.

## Configuration And Rollback

- Zoom's user-managed Marketplace app needs `meeting:read:meeting_audio` and the
  RTMS started, interrupted (where available), and stopped events.
- Set `ZM_RTMS_CLIENT`, `ZM_RTMS_SECRET`, `ZM_RTMS_WEBHOOK_SECRET` (the separate
  Zoom Secret Token), `ZM_PRIVATE_KEY`, and `ZM_PUBLIC_KEY`. `ZM_WEBHOOK_SECRET`
  is an alias. The key pair authenticates internal bridge calls, not Zoom
  webhook delivery. PEM values can use `\n` escapes.
- `ZOOM_RTMS_ENABLED=true` enables RTMS; `auto` starts it when its private key
  is present. Use `false` for standalone-only deployments or unsupported hosts.
  Uvicorn in Docker uses one worker. If running multiple API replicas, route
  a meeting's Zoom webhooks to the replica that owns its RTMS streams.
- The signed audio forwarding contract still uses loopback
  `ws://127.0.0.1:8000/ws/transcribe` by default. Set `BASE_SERVER_URL` if the
  API listens at a different address. The public webhook stays at `POST /zoom`.
- Native SDK failures and callback stalls are no longer isolated from the API.
  Verify both Zoom and standalone latency when changing callback work.
- To roll back to the previously published Node image, disable the Python bridge,
  route the webhook back to the Node service, and scrape its metrics separately.
  Never route one meeting to both bridges.

## Verification

Run `tests/providers/test_zoom_rtms.py` from `server/`. For protocol changes, check capture
with two speakers, handoff, and final captions using the
[cutover checklist](../../../AGENTS.md#live-cutover-checklist).
