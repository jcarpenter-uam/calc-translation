# server/services/post_meeting/ — Artifacts And Delivery

Applies on top of [server/AGENTS.md](../../AGENTS.md). Normal session completion
comes from [live services](../live/AGENTS.md), not directly from a bridge reconnect.

- `vtt.py` aligns timestamps and exports WebVTT. `artifacts.py` writes complete
  files atomically so a reader cannot see a partial export. SQLite or PostgreSQL stores
  transcript and summary records; the actual files live under `DATA_DIR/sessions/`.
  Resolve them through `core/data_paths.py` for export, readback, and revocation.
- Downloading through an API replica requires a shared artifact mount. Preserve
  the authenticated download contract from [api/AGENTS.md](../../api/AGENTS.md)
  and the existing naming and language selection behavior.
- `summary.py` reads the completed transcript and uses Ollama for localized
  summaries. `email.py` uses Microsoft Graph to send attendee mail.
  Keep credentials on the server, and keep blocking file operations off the
  event loop.
- Set `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and an `OLLAMA_API_KEY` when needed.
  `localhost` inside the app container is not a separate Ollama service.
  Configure the Graph mail credentials and sender using the `MAILER_*` entries
  in [server/env.example](../../env.example).
- Shutdown gives post-meeting work a bounded drain time. It is not a durable
  queue: abrupt termination may interrupt summary or email delivery. Do not
  document successful completion or exactly-once delivery without evidence.
- `revocation.py` removes locally managed artifacts for a revoked Zoom session.
  The receiver stops its local work and discards history. Verify cleanup is
  limited to the intended session and do not claim to retract delivered email.

Use synthetic transcript files in temporary directories and mock Graph and
Ollama. The focused tests are `test_services_vtt.py`, `test_services_summary.py`,
`test_services_email.py`, `test_api_sessions.py`, and `test_zoom_rtms.py` under
`server/tests/`.
