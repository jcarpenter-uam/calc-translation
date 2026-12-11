# server/integrations/ — Provider Adapters

Applies on top of [server/AGENTS.md](../AGENTS.md). Keep vendor I/O, tokens,
and provider-specific response handling on the backend.

- `zoom.py` handles Zoom OAuth and meeting lookup; it does not receive RTMS
  media. For webhooks, media, and failover read [zoom_rtms/AGENTS.md](zoom_rtms/AGENTS.md).
- `entra.py` and `google.py` support login and calendar workflows. Coordinate
  changes with `api/auth.py`, `api/calender.py`, and the relevant token validation
  code. Keep provider credentials and redirects scoped to their integration.
- `standalone.py` authorizes locally hosted microphone sessions without an RTMS bridge.
- Soniox and Qwen processing live in [services/live](../services/live/AGENTS.md).
  Ollama and Graph email live in [services/post_meeting](../services/post_meeting/AGENTS.md).

Verify current vendor contracts before changing provider behavior. Use mock
responses and synthetic events in automated tests; live smoke tests are separate.
