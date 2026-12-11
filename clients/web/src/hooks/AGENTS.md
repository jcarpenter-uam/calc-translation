# clients/web/src/hooks/ — Session And Data Lifecycles

Applies on top of [web AGENTS.md](../../AGENTS.md).

- `use-join-meeting.js` and the session route/navigation hooks coordinate meeting
  authorization and navigation. Preserve existing link handling, URL encoding,
  and the backend's session/user token contract.
- `use-host-audio.js` owns microphone capture and the standalone ingest socket.
  Clean up audio resources, timers, and sockets on stop or unmount.
- `use-transcript-stream.js` adapts the [shared viewer hook](../../../ui/AGENTS.md)
  to browser logging. The shared hook owns the socket, reconnects, caption
  state, backfill status, and download availability. Keep waiting, interrupted,
  and ended states distinct and preserve routing when changing languages.
- Use existing API helpers in `src/lib/api-client.js` for REST requests.
  Cancel stale requests, timers, and socket handlers when the active session or
  language changes; do not log session tokens.

Read [API guide](../../../../server/calc_translation/api/AGENTS.md) and
[live/AGENTS.md](../../../../server/calc_translation/meetings/live/AGENTS.md) before changing a
wire format, close-code interpretation, or replay behavior. Run web lint and
build and verify the affected session flow.
