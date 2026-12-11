# server/core/ — Shared Runtime And Trust Boundaries

Applies on top of [server/AGENTS.md](../AGENTS.md).

- `config.py` defines application settings. Keep `server/env.example` aligned
  with deployment-facing settings; never populate it with real secrets.
- `authentication.py` owns user-cookie and client-token validation.
  `security.py` validates bridge bearer tokens. Do not substitute one type of
  credential for another. For route changes, read [api/AGENTS.md](../api/AGENTS.md).
- `orm.py` and `db.py` set up async SQLAlchemy and the schema initialization path.
  Use existing session factories and keep database I/O async. Use `upsert()` for
  conflict-aware inserts and preserve the deployed PostgreSQL schema when adding
  SQLite-compatible types or statements. SQLite enables foreign keys, WAL for
  files, and a busy timeout.
- `http_client.py` owns the shared HTTP client lifecycle. Reuse it where the
  surrounding service does so. In `logging_setup.py`, preserve operational context
  without exposing credentials, transcript content, or full token-bearing URLs.
- `process_supervisor.py` is the container entrypoint. It restarts the optional
  RTMS child independently of FastAPI and forwards shutdown to both processes.
  Verify process startup/termination when changing its behavior.
- `rtms_metrics.py` reads the locally shared bridge snapshot. Omit absent or stale
  samples; they must not prevent the API's `/api/metrics` from responding.
