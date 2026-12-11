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
- The Electron client is a separate submodule. For shared contract changes,
  inspect the affected desktop flow without editing its build outputs or changing
  its pointer incidentally.

## Verification

From `clients/web/`, use `npm ci`, `npm run lint`, and `npm run build`.
`npm run dev` starts Vite. There is no dedicated web test command.
For join, microphone, auth, caption, or download changes, also check the affected
flow manually and read [API guide](../../server/calc_translation/api/AGENTS.md).
