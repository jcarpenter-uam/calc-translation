# server/integrations/zoom_rtms/ — Zoom Audio Bridge

Applies on top of [integrations/AGENTS.md](../AGENTS.md). Also read the
[API guide](../../api/AGENTS.md) and [live service guide](../../services/live/AGENTS.md)
when changing what crosses the ingest boundary.

- `__main__.py` starts the bridge (`8080` by default); `webhook.py` serves
  signed `POST /zoom` and bridge `GET /healthz`. Keep URL validation, webhook signature
  checks, and RTMS join credentials distinct.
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
  [post-meeting guide](../../services/post_meeting/AGENTS.md); already delivered
  email cannot be recalled by CALC.
- The bridge publishes a local metrics snapshot; `/api/metrics` on FastAPI
  is the only scrape target. Do not reintroduce a bridge `/metrics` endpoint.
- The pinned SDK installs from `server/requirements.txt` where supported:
  glibc Linux x86-64 or macOS ARM64. Preserve standalone startup elsewhere.

## Configuration And Rollback

- Zoom's user-managed Marketplace app needs `meeting:read:meeting_audio` and the
  RTMS started, interrupted (where available), and stopped events.
- Set `ZM_RTMS_CLIENT`, `ZM_RTMS_SECRET`, `ZM_RTMS_WEBHOOK_SECRET` (the separate
  Zoom Secret Token), `ZM_PRIVATE_KEY`, and `ZM_PUBLIC_KEY`. `ZM_WEBHOOK_SECRET`
  is an alias. The key pair authenticates internal bridge calls, not Zoom
  webhook delivery. PEM values can use `\n` escapes.
- `ZOOM_RTMS_ENABLED=true` enables the bridge; `auto` starts it when its private
  key is present. Use `false` for standalone-only deployments or an external
  bridge. On unsupported hosts, run the bridge on a supported host and set
  `BASE_SERVER_URL` to the API's `/ws/transcribe` base.
- For an external Python bridge, configure the same private shared
  `ZM_RTMS_METRICS_FILE` path in both processes to include its metrics.
- To roll back to the previously published Node image, disable the Python bridge,
  route the webhook back to the Node service, and scrape its metrics separately.
  Never route one meeting to both bridges.

## Verification

Run `tests/test_zoom_rtms.py` from `server/`. For protocol changes, check capture
with two speakers, handoff, and final captions using the
[cutover checklist](../../AGENTS.md#live-cutover-checklist).
