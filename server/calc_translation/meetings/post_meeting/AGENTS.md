# server/calc_translation/meetings/post_meeting/ — Artifacts And Delivery

Applies on top of [server/AGENTS.md](../../../AGENTS.md). Normal session completion
comes from [live services](../live/AGENTS.md), not directly from a bridge reconnect.

- `vtt.py` aligns timestamps and exports WebVTT. `artifacts.py` writes complete
  files atomically so a reader cannot see a partial export. SQLite or PostgreSQL stores
  transcript and summary records; the actual files live under `DATA_DIR/sessions/`.
  Resolve them through `calc_translation/data_paths.py` for export, readback, and revocation.
- Downloading through an API replica requires a shared artifact mount. Preserve
  the authenticated download contract from [api/AGENTS.md](../../api/AGENTS.md)
  and the existing naming and language selection behavior.
- `summary.py` reads the completed transcript and uses Ollama for localized
  summaries. `email.py` prepares attendee mail and delegates delivery to Microsoft Graph.
  The Ollama and Graph clients live in `providers/`.
  Keep credentials on the server, and keep blocking file operations off the
  event loop.
- Set `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and an `OLLAMA_API_KEY` when needed.
  `localhost` inside the app container is not a separate Ollama service.
  Configure the Graph mail credentials and sender using the `MAILER_*` entries
  in [server/env.example](../../../env.example).
- `completion.py` connects transcript export to the live cache flush, schedules
  summaries and email after a normal end, tracks work
  for revocation, and gives pending tasks a bounded drain time on shutdown. It
  is not a durable queue: abrupt termination may interrupt summary or email delivery. Do not
  document successful completion or exactly-once delivery without evidence.
- `revocation.py` removes locally managed artifacts for a revoked Zoom session.
  The receiver stops its local work and discards history. Verify cleanup is
  limited to the intended session and do not claim to retract delivered email.

Use synthetic transcript files in temporary directories and mock Graph and
Ollama. The focused tests are in `server/tests/meetings/`, plus
`server/tests/api/test_api_sessions.py` and `server/tests/providers/test_zoom_rtms.py`.
