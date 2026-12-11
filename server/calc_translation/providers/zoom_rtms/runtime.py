"""Own the optional Zoom SDK, poller, and metrics inside the API process."""

import asyncio
import logging
import os
import time

import psutil

from calc_translation.config import Settings

from .ingest import Ingest
from .streams import StreamManager

logger = logging.getLogger(__name__)


def _escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class ZoomRtms:
    def __init__(self, sdk, secret: str, ingest: Ingest, *, client_id: str = "", client_secret: str = ""):
        self._sdk_loop = sdk.EventLoop()
        self.manager = StreamManager(
            sdk, self._sdk_loop, ingest, client_id=client_id, client_secret=client_secret,
        )
        self.webhook = sdk.webhook_handler_async(self.manager.event, secret=secret, verify=True)
        self._poller: asyncio.Task | None = None
        self._process = psutil.Process()
        self._process.cpu_percent()
        self._started_at = time.monotonic()

    @property
    def ready(self) -> bool:
        return self._poller is not None and not self._poller.done()

    @staticmethod
    def _poller_finished(task: asyncio.Task) -> None:
        if not task.cancelled() and (error := task.exception()) is not None:
            logger.error("Zoom RTMS poller stopped unexpectedly", exc_info=error)

    async def start(self) -> None:
        if self._poller is None:
            self._poller = asyncio.create_task(self._sdk_loop.run_async(), name="zoom-rtms-poller")
            self._poller.add_done_callback(self._poller_finished)
            # The SDK clears its stop flag on entry; start it before shutdown can signal it.
            await asyncio.sleep(0)

    async def close(self) -> None:
        try:
            await self.manager.close()
        finally:
            self._sdk_loop.stop()
            if self._poller is not None:
                await asyncio.gather(self._poller, return_exceptions=True)
                self._poller = None

    def collect_metrics(self) -> str:
        lines = [f"calc_translation_zoom_poller_up {int(self.ready)}"]
        if not self.ready:
            return "\n".join(lines) + "\n"

        now = time.monotonic()
        lines.extend([
            f"calc_translation_zoom_process_uptime_seconds {int(now - self._started_at)}",
            f"calc_translation_zoom_process_resident_memory_bytes {self._process.memory_info().rss}",
            f"calc_translation_zoom_process_cpu_percent {self._process.cpu_percent()}",
            f"calc_translation_zoom_system_load_average_1m {os.getloadavg()[0]}",
            f"calc_translation_zoom_active_streams {len(self.manager.streams)}",
            f"calc_translation_zoom_active_meetings {len(self.manager.primary)}",
        ])
        for stream in self.manager.streams.values():
            role = "primary" if self.manager.primary.get(stream.meeting_id) == stream.stream_id else "standby"
            labels = (
                f'stream_id="{_escape_label(stream.stream_id)}",meeting_uuid="{_escape_label(stream.meeting_id)}",'
                f'role="{role}",worker_pid="{self._process.pid}"'
            )
            lines.extend([
                f"calc_translation_zoom_worker_up{{{labels}}} {int(stream.client is not None)}",
                f"calc_translation_zoom_worker_duration_seconds{{{labels}}} {int(now - stream.started_at)}",
                f"calc_translation_zoom_dropped_audio_frames_total{{{labels}}} {stream.dropped_audio}",
            ])
        return "\n".join(lines) + "\n"


def create_zoom_rtms(config: Settings) -> ZoomRtms | None:
    mode = config.ZOOM_RTMS_ENABLED.strip().lower()
    if not (mode in {"1", "true"} or (mode == "auto" and config.ZM_PRIVATE_KEY)):
        return None

    secret = config.ZM_RTMS_WEBHOOK_SECRET or config.ZM_WEBHOOK_SECRET
    if not all((secret, config.ZM_PRIVATE_KEY, config.ZM_PUBLIC_KEY, config.ZM_RTMS_CLIENT, config.ZM_RTMS_SECRET)):
        raise RuntimeError("Zoom RTMS requires a webhook secret, key pair, client ID, and client secret")

    try:
        import rtms
    except ImportError as exc:
        raise RuntimeError("Zoom RTMS requires the Python SDK on a supported platform") from exc

    return ZoomRtms(
        rtms,
        secret,
        Ingest(config.BASE_SERVER_URL, config.ZM_PRIVATE_KEY),
        client_id=config.ZM_RTMS_CLIENT,
        client_secret=config.ZM_RTMS_SECRET,
    )
