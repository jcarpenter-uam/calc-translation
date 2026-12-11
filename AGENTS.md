# CALC Translation — Agent Development Guide

This is the repository-wide guide for coding agents. Read the relevant area guides below
before editing. They supplement this file and their parent guides. For cross-area work,
read each affected area's guide, even if it is outside the edited files' parent directories.
Verify behavior in source and tests before documenting it.

## What This Project Is

CALC Translation provides live transcription and translated captions for Zoom meetings and
standalone microphone sessions. It supports late-join backfill, WebVTT downloads, localized
summaries and email, calendar integration, and administration.

- `server/`: FastAPI with async SQLAlchemy, SQLite or PostgreSQL, and local live storage
  or Redis. `server/main.py` starts
  the API and serves the built web client. The Python Zoom RTMS bridge is a separate process.
- `clients/web/`: npm-managed React/Vite application. Entrypoints are
  `clients/web/src/main.jsx` and `clients/web/src/App.jsx`.
- `clients/desktop/`: Electron client in a separate Git submodule and release repository.
  Its native boundaries are `src/main/` and `src/preload/`, relative to the submodule.

## Invariants That Apply Everywhere

- **Keep trust on the backend.** Clients call CALC, not provider APIs with service
  credentials. Keep user auth, session tokens, bridge credentials, and provider credentials
  distinct. Never log credentials, tokens, cookies, raw audio, or credential-bearing URLs.
- **Preserve public contracts during internal refactors.** Check REST methods and paths,
  WebSocket messages and close codes, JSON fields, stored formats, and environment names.
  The `calender` spelling is an existing contract, not a typo to fix incidentally.
- **Separate an interrupted stream from a finished meeting.** Reconnects and Zoom standby
  promotion must not finalize the transcript or send attendee mail. Preserve caption
  ordering, final text, and replay when optimizing delivery.
- **Use the correct storage boundary.** SQLite or PostgreSQL stores durable records.
  Live history and ownership use process-local memory without Redis; only configured
  Redis coordinates across API instances. Memory mode requires one API worker and one
  replica. Transcript downloads across replicas require the same output mount.
- **Edit source, not generated or private files.** Do not commit `server/env`, credentials,
  meeting artifacts, logs, generated bundles, or install outputs. Treat the desktop
  submodule as a separate repository; do not change its checkout or pointer incidentally.

## Verification

Use synthetic data for fixtures, provider responses, logs, and expected output. Do not
reuse real meeting audio, transcripts, email addresses, identifiers, or credentials.
Real protocol constants may be used where they define the contract.

| Change | Verification |
| --- | --- |
| Backend | In `server/`, run focused pytest first; from root run `make server-test-gates` when appropriate. |
| Live audio or captions | Run the relevant backend tests and `make server-ttft-test`. Do not call deterministic TTFT a production benchmark. |
| Web | In `clients/web/`, run `npm run lint` and `npm run build`. |
| Desktop | In `clients/desktop/`, run `npm run build`; verify affected Windows or overlay workflows manually when available. |
| Container or process wiring | Validate Compose and test the affected service(s) from a clean Git build context. |
| Documentation only | Check links, paths, and stated contracts against source; run `git diff --check`. |

GitHub Actions runs backend coverage and deterministic TTFT gates plus web lint/build.
The 100% production coverage target is available separately in the Makefile. Live
provider checks are opt-in; report when they were not run.

## Delivery And Contributions

- Keep changes focused. Update the owning `AGENTS.md` in the same change when
  responsibilities, contracts, or commands change. Link across areas instead of duplicating
  guidance. Keep technical and deployment instructions in the owning `AGENTS.md`;
  `README.md` describes the application for users.
- **Branches:** use a short kebab-case summary, e.g. `isolate-caption-delivery`.
- **Commits:** prefer `<type>: <outcome>`, e.g. `fix: preserve captions during Zoom failover`.
  Use the GitHub workflow for this repository, not ERP's GitLab-specific conventions.

## Deployment

The root `Dockerfile` builds the web client, then runs FastAPI on `8000` and the optional
Zoom RTMS bridge on `8080` under `server/core/process_supervisor.py`. Route the signed
Zoom webhook to `:8080/zoom`. Scrape only `:8000/api/metrics` for both processes.
PostgreSQL and Redis are optional external services. The default deployment keeps
SQLite at `/server/data/database.db` and live state in memory. Check
[server/AGENTS.md](server/AGENTS.md#container-deployment) for configuration, upgrades,
and live acceptance. Release builds use the committed Git context.

## Routing Table — Working Here → Read These Guides

| Area | Guide | Covers |
| --- | --- | --- |
| Backend startup, DB, storage, and runtime tooling | [server/AGENTS.md](server/AGENTS.md) | Configuration, composition root, tests, backend routing |
| Configuration, security, logging, and process lifecycles | [server/core/AGENTS.md](server/core/AGENTS.md) | Shared boundaries and process supervision |
| REST, ingest or viewer WebSocket routes | [server/api/AGENTS.md](server/api/AGENTS.md) | Wire contracts, auth, logs, metrics |
| Meeting audio, Redis, and caption delivery | [server/services/live/AGENTS.md](server/services/live/AGENTS.md) | Soniox, ordering, replay, leases, reconnects |
| Transcript files, summaries, and attendee mail | [server/services/post_meeting/AGENTS.md](server/services/post_meeting/AGENTS.md) | Artifacts, shutdown, revocation |
| Provider integrations | [server/integrations/AGENTS.md](server/integrations/AGENTS.md) | Zoom meeting lookup, Entra, Google, standalone |
| Zoom RTMS webhook or bridge | [server/integrations/zoom_rtms/AGENTS.md](server/integrations/zoom_rtms/AGENTS.md) | Ingest format, failover, revocation, metrics |
| Web UI, routes, auth state, API calls | [clients/web/AGENTS.md](clients/web/AGENTS.md) | Web layout, dev commands, session hooks |
| Web join, microphone and viewer hooks | [clients/web/src/hooks/AGENTS.md](clients/web/src/hooks/AGENTS.md) | Capture, reconnect, replay, UI state |
| Desktop | [clients/desktop/README.md](clients/desktop/README.md), plus the affected backend guides | Desktop distribution and separate repository boundary |
