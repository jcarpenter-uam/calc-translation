# server/services/live/ — Audio, Caption Delivery, And Replay

Applies on top of [server/AGENTS.md](../../AGENTS.md). Read the
[API](../../api/AGENTS.md), [RTMS](../../integrations/zoom_rtms/AGENTS.md), or
[web hooks guide](../../../clients/web/src/hooks/AGENTS.md) for changes that
cross those boundaries.

- `receiver.py` owns audio ingest and the meeting lifecycle. Receiver ownership
  uses a Redis lease when configured or a process-local lease in `memory_receiver.py`.
  Do not hold a lock that
  blocks unrelated meetings while waiting on a provider or Redis.
- `soniox.py` is the real-time provider adapter: WebSocket Bearer auth, `stt-rt-v6`,
  and 16 kHz mono PCM. Preserve one- and two-way translation, speaker attribution,
  timestamps, and final caption draining. The existing retry opens a replacement
  stream; do not assume Soniox-native lossless stream resume is enabled.
  Set `SONIOX_API_KEY` on the server, never in a client.
- `cache.py` and `memory_cache.py` store bounded transcript history. Preserve the
  same replay and export behavior in both backends. The memory fallback enforces
  per-language and total limits and is lost when the API process exits.
  `backfill.py` uses Qwen with `ALIBABA_API_KEY` to
  translate missing earlier content. Coordinate changes to replay and language
  selection so partials do not replace newer finals or duplicate them.
- `connection_manager.py` coordinates events via Redis Pub/Sub when configured
  and dispatches them locally otherwise. Actual sockets and outbound queues are
  always local. `viewer.py` owns viewer lifecycle.
  `viewer_delivery.py` isolates slow viewers; partials may be evicted under
  pressure, but finals must remain available for replay.
- Normal end hands off to [post-meeting services](../post_meeting/AGENTS.md).
  Reconnect, promotion, cancellation, and expiry are distinct lifecycle events.

Use the focused receiver, Soniox, cache, backfill, connection-manager,
and viewer-delivery tests under `server/tests/`. Use `make server-ttft-test`
from the root for first-token changes; measure viewer-visible latency separately.
