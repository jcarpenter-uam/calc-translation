# server/calc_translation/meetings/live/ — Audio, Caption Delivery, And Replay

Applies on top of [server/AGENTS.md](../../../AGENTS.md). Read the
[API](../../api/AGENTS.md), [RTMS](../../providers/zoom_rtms/AGENTS.md), or
[web hooks guide](../../../../clients/web/src/hooks/AGENTS.md) for changes that
cross those boundaries.

- `receiver.py` owns audio ingest and the meeting lifecycle. `receiver_lease.py`
  owns lease acquisition, renewal, and release, using Redis when configured or
  `storage/live/memory_receiver.py` otherwise.
  Do not hold a lock that
  blocks unrelated meetings while waiting on a provider or Redis.
- `language_stream.py` manages one language stream and assembles its captions.
  `providers/soniox.py` is the real-time provider adapter: WebSocket Bearer auth, `stt-rt-v6`,
  and 16 kHz mono PCM. Preserve one- and two-way translation, speaker attribution,
  timestamps, and final caption draining. The existing retry opens a replacement
  stream; do not assume Soniox-native lossless stream resume is enabled.
  Set `SONIOX_API_KEY` on the server, never in a client.
- `storage/live/cache.py` and `memory_cache.py` store bounded transcript history. Preserve the
  same replay and export behavior in both backends. The memory fallback enforces
  per-language and total limits and is lost when the API process exits.
  `backfill.py` uses `providers/qwen.py` with `ALIBABA_API_KEY` to
  translate missing earlier content. Coordinate changes to replay and language
  selection so partials do not replace newer finals or duplicate them.
- `connection_manager.py` coordinates session membership, metadata, and language
  demand. `storage/live/session_events.py` handles Redis Pub/Sub envelopes, and
  `storage/database/attendees.py` persists attendance. `viewer.py` owns viewer lifecycle.
  `viewer_delivery.py` filters and dispatches local captions and isolates slow
  viewers; partials may be evicted under pressure, but finals must remain available
  for replay.
- Normal end hands off to [post-meeting services](../post_meeting/AGENTS.md).
  Reconnect, promotion, cancellation, and expiry are distinct lifecycle events.

Use focused tests under `server/tests/meetings/` and the Soniox and cache tests
under `server/tests/providers/` and `server/tests/storage/`. Use `make
server-ttft-test` from the root for first-token changes; measure viewer-visible
latency separately.
