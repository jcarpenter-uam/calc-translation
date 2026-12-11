# server/calc_translation/ — Shared Runtime And Trust Boundaries

Applies on top of [server/AGENTS.md](../AGENTS.md).

- `config.py` defines application settings. Keep `server/env.example` aligned
  with deployment-facing settings; never populate it with real secrets.
- `data_paths.py` is the shared resolver for runtime data under `DATA_DIR`.
  Use it for both readers and writers, and keep local test artifacts isolated.
- `auth/authentication.py` owns user-cookie and client-token validation.
  `auth/security.py` validates bridge bearer tokens. Do not substitute one type of
  credential for another. For route changes, read [api/AGENTS.md](api/AGENTS.md).
- `storage/database/orm.py` and `storage/database/db.py` set up async SQLAlchemy and the schema initialization path.
  Use existing session factories and keep database I/O async. Use `upsert()` for
  conflict-aware inserts and preserve the deployed PostgreSQL schema when adding
  SQLite-compatible types or statements. SQLite enables foreign keys, WAL for
  files, and a busy timeout.
- `providers/http_client.py` owns the shared HTTP client lifecycle. Reuse it where the
  surrounding service does so. In `observability/logging_setup.py`, preserve operational context
  without exposing credentials, transcript content, or full token-bearing URLs.
- `auth/login.py` resolves configured login providers by domain.
- `meetings/calendar.py` owns calendar sync and readback, and `meetings/standalone.py`
  owns local microphone session admission.
- `observability/metrics.py` samples and renders Prometheus metrics; the API
  route owns the HTTP response and adds current Zoom metrics.
- FastAPI and the optional Zoom SDK share one process. Keep startup/shutdown
  wiring in `app.py` and Zoom lifecycle and metrics in
  [the RTMS guide](providers/zoom_rtms/AGENTS.md).
