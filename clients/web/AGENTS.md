# clients/web/ — React Web Client

Applies on top of [root AGENTS.md](../../AGENTS.md).

## Shape And Conventions

- `src/main.jsx` starts the client and `src/App.jsx` owns route composition
  and route-level lazy loading. Product pages live in `src/pages/`, reusable UI
  in `src/components/`, shared state in `src/context/`, and data/session hooks in
  [src/hooks/](src/hooks/AGENTS.md).
- Keep JSX components focused, use function components and hooks, and follow
  the nearby double-quote, semicolon, and Tailwind conventions.
- Reuse `src/lib/api-client.js` for request and error handling. Keep app auth
  and join guards aligned with backend checks; UI guards are not authorization.
  Never call provider APIs with service credentials or log token-bearing URLs.
- `dist/` is generated. FastAPI serves the built SPA in production; use the
  Vite development workflow for local UI iteration.
- Reuse `@calc-translation/ui` for shared controls and rendering. Keep browser
  requests, auth providers, and route composition local; see the
  [shared UI guide](../ui/AGENTS.md). Vite serves the common catalogs at
  `/translations/<language>.json` in development and emits them in `dist/`.

## Verification

From the repository root, run `npm ci --workspace=clients/web --workspace=clients/ui`,
`npm run lint`, and `npm run build:web`. `npm run dev:web` starts Vite.
`npm run test:ui` runs the shared renderer tests.
For join, microphone, auth, caption, or download changes, also check the affected
flow manually and read [API guide](../../server/calc_translation/api/AGENTS.md).
