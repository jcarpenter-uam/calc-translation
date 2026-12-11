# server/calc_translation/providers/ — Provider Adapters

Applies on top of [server/AGENTS.md](../../AGENTS.md). Keep vendor I/O, tokens,
and provider-specific response handling on the backend.

- `zoom.py` handles Zoom OAuth and meeting lookup; it does not receive RTMS
  media. For webhooks, media, and failover read [zoom_rtms/AGENTS.md](zoom_rtms/AGENTS.md).
- `entra.py` and `google.py` support login and calendar workflows. Coordinate
  changes with `api/auth.py`, `api/calender.py`, and the relevant token validation
  code. Keep provider credentials and redirects scoped to their integration.
- `calendar.py` handles Microsoft and Google calendar I/O and response normalization.
- `soniox.py` and `qwen.py` serve [live meetings](../meetings/live/AGENTS.md).
  `ollama_chat.py` and `graph_mail.py` serve [post-meeting workflows](../meetings/post_meeting/AGENTS.md).
  Keep meeting policy, prompts, and attendee delivery decisions with the callers.

Verify current vendor contracts before changing provider behavior. Use mock
responses and synthetic events in automated tests; live smoke tests are separate.
