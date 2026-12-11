# server/calc_translation/api/ — HTTP And WebSocket Contracts

Applies on top of [server/AGENTS.md](../../AGENTS.md). Route factories are mounted by
`calc_translation/app.py`. Keep public paths, methods, query parameters, status codes, and
payloads stable unless the task explicitly changes the contract.

| Route or area | Owner and boundary |
| --- | --- |
| Auth and session creation | `auth.py` owns login, OAuth callbacks, and join/host authorization. Use `calc_translation/auth/authentication.py` for user and client tokens. |
| `/api/calender/` and `/api/calender/sync` | `calender.py` delegates to `meetings/calendar.py`; preserve the established spelling. |
| `/ws/transcribe/{integration}/{session_id}` | `transcribe.py`; standalone uses the app auth cookie, Zoom uses a signed bridge bearer token. |
| `/ws/view/{integration}/{session_id}` | `viewing.py`; requires both a cookie and a client token for the same user and session. The viewer chooses a language. |
| `/api/session/{integration}/{session_id}/download/vtt` | `sessions.py`; check user and session authorization and resolve the requested transcript without exposing the artifact directory. |
| `/api/internal/zoom-rtms/revoke/{session_id}` | `transcribe.py`; bridge-only, hidden from OpenAPI, and bound to the requested session and revoke action. |
| Administration and metrics | Preserve admin dependencies where applicable. `/api/metrics` is the only Prometheus endpoint in the current application. |

The ingest path receives JSON controls and speaker-labelled base64 audio; viewer
delivery is a separate protocol. Preserve encoded session IDs and distinguish
normal end from disconnection. For changes to message handling or timing, read
[live/AGENTS.md](../meetings/live/AGENTS.md) and the relevant client guide.
Use focused `tests/api/` files for permission and wire-contract changes.
Never include tokens, cookie contents, or vendor credentials in errors or logs.
