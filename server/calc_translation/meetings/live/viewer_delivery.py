"""Bounded, independent caption delivery for each viewer."""

import asyncio
import logging
from collections import deque
from contextlib import suppress

logger = logging.getLogger(__name__)


async def deliver_to_viewers(sockets, languages, deliveries, payload: dict, *, shared: bool):
    target = payload.get("target_language")
    direct = []
    for socket in sockets:
        if shared or not target or languages.get(socket) == target:
            delivery = deliveries.get(socket)
            if delivery:
                delivery.enqueue(payload)
            else:
                direct.append(socket)
    if direct:
        await asyncio.gather(*(socket.send_json(payload) for socket in direct), return_exceptions=True)


class ViewerDelivery:
    """Keep a viewer's slow network writes off the caption and Redis paths."""

    def __init__(self, websocket, limit: int = 128):
        self.websocket = websocket
        self.limit = limit
        self.pending = deque()
        self.writer: asyncio.Task | None = None
        self.ready = False
        self.closed = False
        self.overflowed = False

    def enqueue(self, payload: dict) -> None:
        if self.closed or self.overflowed:
            return
        if len(self.pending) >= self.limit:
            # A partial is a replaceable preview; final and control messages are not.
            for index, queued in enumerate(self.pending):
                if queued.get("type") == "partial":
                    del self.pending[index]
                    break
            else:
                if payload.get("type") == "partial":
                    return
                self.overflowed = True
        if not self.overflowed:
            self.pending.append(payload)
        self._start_writer()

    def start(self) -> None:
        self.ready = True
        self._start_writer()

    def _start_writer(self) -> None:
        if self.ready and self.writer is None and (self.pending or self.overflowed):
            self.writer = asyncio.create_task(self._drain())

    async def _drain(self) -> None:
        try:
            while self.pending and not self.overflowed:
                await asyncio.wait_for(self.websocket.send_json(self.pending.popleft()), timeout=5)
            if self.overflowed:
                raise TimeoutError("Viewer delivery queue is full")
        except Exception:
            self.closed = True
            self.pending.clear()
            logger.debug("Closing unresponsive viewer", exc_info=True)
            with suppress(Exception):
                await asyncio.wait_for(
                    self.websocket.close(code=1013, reason="Viewer fell behind; reconnect to replay captions."),
                    timeout=2,
                )
        finally:
            self.writer = None

    async def close(self) -> None:
        self.closed = True
        self.pending.clear()
        if self.writer:
            self.writer.cancel()
            with suppress(asyncio.CancelledError):
                await self.writer
