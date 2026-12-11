import asyncio
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from .ingest import END, Ingest

logger = logging.getLogger(__name__)
RECOVERABLE_REASONS = {*range(10, 20), 24} - {18}


@dataclass
class Stream:
    stream_id: str
    meeting_id: str
    host_id: str
    payload: dict
    started_at: float = field(default_factory=time.monotonic)
    audio: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=100))
    client: object = None
    forwarder: asyncio.Task | None = None
    retry: asyncio.TimerHandle | None = None
    join_timeout: asyncio.TimerHandle | None = None
    attempts: int = 0
    dropped_audio: int = 0


class StreamManager:
    def __init__(self, sdk, sdk_loop, ingest: Ingest, *, client_id: str = "", client_secret: str = ""):
        self.sdk = sdk
        self.sdk_loop = sdk_loop
        self.ingest = ingest
        self.client_id = client_id
        self.client_secret = client_secret
        self.streams: dict[str, Stream] = {}
        self.primary: dict[str, str] = {}
        self.seen_events: OrderedDict = OrderedDict()
        self.last_event: dict[str, int] = {}
        self.lock = asyncio.Lock()

    async def event(self, data: dict) -> None:
        event = data.get("event")
        if event not in {"meeting.rtms_started", "meeting.rtms_interrupted", "meeting.rtms_stopped"}:
            return
        payload = data.get("payload")
        if not isinstance(payload, dict):
            return
        stream_id = payload.get("rtms_stream_id")
        if not isinstance(stream_id, str) or not stream_id:
            return
        async with self.lock:
            stamp = data.get("event_ts")
            key = (event, stream_id, stamp, str(payload.get("server_urls")), str(payload.get("stop_reason")))
            if isinstance(stamp, int):
                if key in self.seen_events or stamp < self.last_event.get(stream_id, 0):
                    return
            stream = self.streams.get(stream_id)
            if event == "meeting.rtms_started":
                if not all(isinstance(payload.get(key), str) and payload[key] for key in
                           ("meeting_uuid", "operator_id", "server_urls")):
                    return
                if stream:
                    stream.payload = payload
                    stream.attempts = 0
                else:
                    stream = Stream(stream_id, payload["meeting_uuid"], payload["operator_id"], payload)
                    self.streams[stream_id] = stream
                    if stream.meeting_id not in self.primary:
                        self._promote(stream, resumed=False)
                self._connect(stream)
            elif event == "meeting.rtms_interrupted" and stream:
                if isinstance(payload.get("server_urls"), str) and payload["server_urls"]:
                    stream.payload = {**stream.payload, "server_urls": payload["server_urls"]}
                self._retry(stream)
            elif event == "meeting.rtms_stopped":
                meeting_id = stream.meeting_id if stream else payload.get("meeting_uuid")
                reason = payload.get("stop_reason")
                if reason == 8 and isinstance(meeting_id, str) and meeting_id:
                    await self._end_meeting(meeting_id, finalize=False)
                    await self.ingest.revoke(meeting_id, stream.host_id if stream else "revoked")
                elif reason == 6 and isinstance(meeting_id, str):
                    await self._end_meeting(meeting_id)
                elif stream and isinstance(reason, int) and reason in RECOVERABLE_REASONS:
                    self._retry(stream)
                elif stream:
                    await self._remove(stream, finalize=True)
            if isinstance(stamp, int):
                self.last_event[stream_id] = stamp
                self.seen_events[key] = None
                if len(self.seen_events) > 4096:
                    (_, expired, _, _, _), _ = self.seen_events.popitem(last=False)
                    if expired not in self.streams and not any(k[1] == expired for k in self.seen_events):
                        self.last_event.pop(expired, None)

    def _promote(self, stream: Stream, resumed: bool):
        self.primary[stream.meeting_id] = stream.stream_id
        stream.forwarder = asyncio.create_task(self.ingest.forward(stream, resumed))

    def _leave(self, stream: Stream):
        if stream.join_timeout:
            stream.join_timeout.cancel()
            stream.join_timeout = None
        client, stream.client = stream.client, None
        if client is not None:
            try:
                client.leave()
            except Exception:
                logger.exception("Could not leave RTMS stream %s", stream.stream_id)

    def _connect(self, stream: Stream):
        if stream.retry:
            stream.retry.cancel()
            stream.retry = None
        self._leave(stream)
        loop = asyncio.get_running_loop()
        client = self.sdk.Client()
        stream.client = client

        def on_audio(data, size, timestamp, metadata):
            if stream.client is client and self.primary.get(stream.meeting_id) == stream.stream_id:
                if stream.audio.full():
                    stream.audio.get_nowait()
                    stream.dropped_audio += 1
                stream.audio.put_nowait((metadata.user_name or "Zoom RTMS", bytes(data)))

        def on_join(reason):
            if stream.client is not client:
                return
            if stream.join_timeout:
                stream.join_timeout.cancel()
                stream.join_timeout = None
            if reason == self.sdk.RTMS_SDK_OK:
                stream.attempts = 0
            else:
                self._retry(stream)

        def on_leave(reason):
            if stream.client is client:
                if reason in {6, 8}:
                    task = loop.create_task(self.event({
                        "event": "meeting.rtms_stopped",
                        "payload": {"rtms_stream_id": stream.stream_id, "stop_reason": reason},
                    }))
                    task.add_done_callback(self._report_task_error)
                else:
                    self._retry(stream)

        try:
            params = self.sdk.AudioParams()
            params.content_type = self.sdk.AudioContentType.RAW_AUDIO
            params.codec = self.sdk.AudioCodec.L16
            params.sample_rate = self.sdk.AudioSampleRate.SR_16K
            params.channel = self.sdk.AudioChannel.MONO
            params.data_opt = self.sdk.AudioDataOption.AUDIO_MULTI_STREAMS
            params.duration = 20
            params.frame_size = 320
            if client.set_audio_params(params) is False:
                raise RuntimeError("RTMS rejected the configured PCM audio format")
            client.on_audio_data(on_audio)
            client.on_join_confirm(on_join)
            client.on_leave(on_leave)
            client.on_media_connection_interrupted(
                lambda *_: self._retry(stream) if stream.client is client else None
            )
            self.sdk_loop.add(client)
            stream.join_timeout = loop.call_later(15, self._retry, stream)
            client.join(stream.payload, client=self.client_id, secret=self.client_secret)
        except Exception:
            logger.exception("Failed to join Zoom RTMS stream %s", stream.stream_id)
            self._retry(stream)

    @staticmethod
    def _report_task_error(task: asyncio.Task) -> None:
        if not task.cancelled() and task.exception():
            logger.error("RTMS background operation failed", exc_info=task.exception())

    def _retry(self, stream: Stream):
        if stream.retry or self.streams.get(stream.stream_id) is not stream:
            return
        self._leave(stream)
        if stream.attempts >= 5:
            task = asyncio.create_task(self._exhausted(stream))
            task.add_done_callback(self._report_task_error)
            return
        delay = min(3 * 2**stream.attempts, 30)
        stream.attempts += 1
        stream.retry = asyncio.get_running_loop().call_later(delay, self._connect, stream)

    async def _exhausted(self, stream: Stream):
        async with self.lock:
            if self.streams.get(stream.stream_id) is stream and stream.client is None:
                await self._remove(stream, finalize=False)

    async def _stop(self, stream: Stream, finalize: bool):
        if stream.retry:
            stream.retry.cancel()
        self._leave(stream)
        if stream.forwarder:
            if finalize and not stream.forwarder.done():
                if stream.audio.full():
                    stream.audio.get_nowait()
                stream.audio.put_nowait(END)
                try:
                    await asyncio.wait_for(stream.forwarder, timeout=5)
                except TimeoutError:
                    logger.warning("Timed out ending translation ingest for %s", stream.stream_id)
            else:
                stream.forwarder.cancel()
                await asyncio.gather(stream.forwarder, return_exceptions=True)

    async def _remove(self, stream: Stream, finalize: bool):
        self.streams.pop(stream.stream_id, None)
        if self.primary.get(stream.meeting_id) != stream.stream_id:
            await self._stop(stream, False)
            return
        self.primary.pop(stream.meeting_id, None)
        standby = next((s for s in self.streams.values() if s.meeting_id == stream.meeting_id), None)
        await self._stop(stream, finalize and standby is None)
        if standby:
            self._promote(standby, resumed=True)

    async def _end_meeting(self, meeting_id: str, finalize: bool = True):
        streams = [s for s in self.streams.values() if s.meeting_id == meeting_id]
        primary = self.primary.pop(meeting_id, None)
        for stream in streams:
            self.streams.pop(stream.stream_id, None)
        await asyncio.gather(*(self._stop(s, finalize and s.stream_id == primary) for s in streams))

    async def close(self):
        async with self.lock:
            for meeting_id in {s.meeting_id for s in self.streams.values()}:
                await self._end_meeting(meeting_id, finalize=False)
