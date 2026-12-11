# clients/ui/ — Shared React Renderer

Applies on top of the [root guide](../../AGENTS.md). The package is imported by
the Vite browser app and the Electron renderer; it is never loaded by Electron
main or preload.

- Keep shared components independent of platform context. Receive selections,
  identity, actions, and data through props. Browser HTTP clients and desktop
  IPC adapters belong to their respective apps. Do not import `electron`,
  `electron-log`, or either app's contexts here.
- The shared transcript hook owns the viewer WebSocket protocol and caption
  state. Callers supply the URL, logger, unauthorized callback, and whether to
  pause (the desktop wrapper pauses while another window owns the stream).
  Never put a session token or a token-bearing URL in logs. Preserve partial
  updates, utterance ordering, and replay. See the [API guide](../../server/calc_translation/api/AGENTS.md).
- `translations/` is the source for both renderers. Web builds publish these
  files at `/translations/`; desktop bundles them for use without a separate
  localization request. Desktop-only wording for an existing key goes in its
  `desktop-overrides.json`. Keep tour selector IDs supplied by the app.
- Both apps explicitly scan this package with Tailwind. Keep classes statically
  discoverable, and verify the shared styles in both builds.

From the root, run `npm run lint`, `npm run test:ui`, `npm run build:web`, and
`npm run build:desktop`. Use synthetic data when checking session or admin UI.
