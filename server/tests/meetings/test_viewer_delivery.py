import asyncio

import pytest

from calc_translation.meetings.live.viewer_delivery import ViewerDelivery


@pytest.mark.asyncio
async def test_slow_viewer_does_not_delay_healthy_viewer():
    release = asyncio.Event()
    delivered = asyncio.Event()

    class Slow:
        async def send_json(self, payload):
            await release.wait()

    class Fast:
        async def send_json(self, payload):
            assert payload["type"] == "final"
            delivered.set()

    slow, fast = ViewerDelivery(Slow()), ViewerDelivery(Fast())
    slow.start()
    fast.start()
    slow.enqueue({"type": "final"})
    fast.enqueue({"type": "final"})
    await asyncio.wait_for(delivered.wait(), timeout=1)
    assert slow.writer and not slow.writer.done()
    await asyncio.gather(slow.close(), fast.close())


@pytest.mark.asyncio
async def test_buffer_evicts_stale_partials_before_final_captions():
    sent = []

    class Viewer:
        async def send_json(self, payload):
            sent.append(payload)

    delivery = ViewerDelivery(Viewer(), limit=2)
    first, last = {"type": "final", "message_id": "1"}, {"type": "final", "message_id": "2"}
    delivery.enqueue(first)
    delivery.enqueue({"type": "partial", "message_id": "2"})
    delivery.enqueue(last)
    delivery.start()
    await delivery.writer
    assert sent == [first, last]
