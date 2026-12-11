import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import psutil
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from core.rtms_metrics import RTMS_METRICS_INTERVAL_SECONDS
from services.post_meeting.artifacts import write_text_atomically

from .ingest import Ingest
from .streams import StreamManager

MAX_WEBHOOK_BYTES = 2 * 1024 * 1024
logger = logging.getLogger(__name__)


def _escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def create_app(sdk, secret: str, ingest: Ingest, *, metrics_file: Path) -> FastAPI:
    sdk_loop = sdk.EventLoop()
    manager = StreamManager(sdk, sdk_loop, ingest)
    handler = sdk.webhook_handler_async(manager.event, secret=secret, verify=True)
    process = psutil.Process()
    process.cpu_percent()
    started_at = time.monotonic()

    def collect_metrics() -> str:
        now = time.monotonic()
        memory = process.memory_info()
        lines = [
            f"calc_translation_zoom_process_uptime_seconds {int(now - started_at)}",
            f"calc_translation_zoom_process_resident_memory_bytes {memory.rss}",
            f"calc_translation_zoom_process_cpu_percent {process.cpu_percent()}",
            f"calc_translation_zoom_system_load_average_1m {os.getloadavg()[0]}",
            f"calc_translation_zoom_active_streams {len(manager.streams)}",
            f"calc_translation_zoom_active_meetings {len(manager.primary)}",
        ]
        for stream in manager.streams.values():
            role = "primary" if manager.primary.get(stream.meeting_id) == stream.stream_id else "standby"
            labels = (
                f'stream_id="{_escape_label(stream.stream_id)}",meeting_uuid="{_escape_label(stream.meeting_id)}",'
                f'role="{role}",worker_pid="{process.pid}"'
            )
            lines.extend([
                f"calc_translation_zoom_worker_up{{{labels}}} {int(stream.client is not None)}",
                f"calc_translation_zoom_worker_duration_seconds{{{labels}}} {int(now - stream.started_at)}",
                f"calc_translation_zoom_dropped_audio_frames_total{{{labels}}} {stream.dropped_audio}",
            ])
        return "\n".join(lines) + "\n"

    async def publish_metrics():
        try:
            await asyncio.to_thread(write_text_atomically, metrics_file, collect_metrics())
        except OSError:
            logger.warning("Could not publish RTMS metrics snapshot", exc_info=True)

    async def refresh_metrics(poller: asyncio.Task):
        while not poller.done():
            await asyncio.sleep(RTMS_METRICS_INTERVAL_SECONDS)
            if not poller.done():
                await publish_metrics()

    @asynccontextmanager
    async def lifespan(app):
        app.state.poller = asyncio.create_task(sdk_loop.run_async())
        await publish_metrics()
        metrics_task = asyncio.create_task(refresh_metrics(app.state.poller))
        try:
            yield
        finally:
            metrics_task.cancel()
            with suppress(asyncio.CancelledError):
                await metrics_task
            await manager.close()
            sdk_loop.stop()
            await app.state.poller

    app = FastAPI(lifespan=lifespan)

    @app.get("/healthz")
    async def health():
        if app.state.poller.done():
            raise HTTPException(status_code=503, detail="RTMS poller unavailable")
        return {"status": "ok"}

    @app.post("/zoom")
    async def webhook(request: Request):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_WEBHOOK_BYTES:
                raise HTTPException(status_code=413, detail="Webhook too large")
            body.extend(chunk)
        result = await handler(bytes(body), request.headers)
        if result.status == 200 and result.body == {"status": "ok"}:
            return PlainTextResponse("OK")
        return JSONResponse(result.body, status_code=result.status)

    return app
