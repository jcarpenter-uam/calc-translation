import logging

from calc_translation.observability.logging_setup import setup_logging

setup_logging()

from calc_translation.config import settings
from calc_translation.providers.http_client import close_http_client, init_http_client

logger = logging.getLogger(__name__)

logger.info(f"Configuration loaded. Log level set to: {settings.LOGGING_LEVEL}")

from calc_translation.api.auth import create_auth_router
from calc_translation.api.bug_reports import create_bug_report_router
from calc_translation.api.calender import create_calender_router
from calc_translation.api.logs import create_logs_router
from calc_translation.api.metrics import create_metrics_router
from calc_translation.api.reviews import create_review_router
from calc_translation.api.sessions import create_sessions_router
from calc_translation.api.tenants import create_tenant_router
from calc_translation.api.transcribe import create_transcribe_router, create_zoom_control_router
from calc_translation.api.users import create_user_router
from calc_translation.api.viewing import create_viewer_router
from calc_translation.storage.database import db
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from calc_translation.providers.zoom_rtms.runtime import create_zoom_rtms
from calc_translation.providers.zoom_rtms.webhook import create_zoom_webhook_router
from calc_translation.meetings.live.backfill import BackfillService
from calc_translation.storage.live.cache import TranscriptCache
from calc_translation.meetings.live.connection_manager import ConnectionManager
from calc_translation.storage.live.memory_cache import MemoryTranscriptCache
from calc_translation.meetings.live.receiver import close_receiver_resources
from calc_translation.meetings.post_meeting.summary import SummaryService

app = FastAPI(
    title="CALC Transcription and Translation API",
    description="A WebSocket API to stream audio for real-time transcription and translation.",
)


@app.on_event("startup")
async def startup_event():
    """
    On application startup, initialize the database.
    This ensures the DB file and tables are ready before handling requests.
    """
    app.state.backfill_service = BackfillService()
    app.state.summary_service = SummaryService()
    await init_http_client()
    await db.init_db()
    await transcript_cache.ping()
    await viewer_manager.start()
    app.state.zoom_rtms = create_zoom_rtms(settings)
    if app.state.zoom_rtms is not None:
        await app.state.zoom_rtms.start()


transcript_cache = TranscriptCache() if settings.REDIS_URL else MemoryTranscriptCache()
viewer_manager = ConnectionManager(cache=transcript_cache)


@app.on_event("shutdown")
async def shutdown_event():
    if getattr(app.state, "zoom_rtms", None) is not None:
        await app.state.zoom_rtms.close()
        app.state.zoom_rtms = None
    await close_receiver_resources()
    await viewer_manager.close()
    await transcript_cache.close()
    await db.close_db()
    await close_http_client()

transcribe_router = create_transcribe_router(viewer_manager=viewer_manager)
app.include_router(transcribe_router)
app.include_router(create_zoom_control_router(viewer_manager))
app.include_router(create_zoom_webhook_router())

viewer_router = create_viewer_router(viewer_manager=viewer_manager)
app.include_router(viewer_router)

sessions_router = create_sessions_router()
app.include_router(sessions_router)

tenant_router = create_tenant_router()
app.include_router(tenant_router)

user_router = create_user_router()
app.include_router(user_router)

auth_router = create_auth_router()
app.include_router(auth_router)

bug_reports_router = create_bug_report_router()
app.include_router(bug_reports_router)

logs_router = create_logs_router()
app.include_router(logs_router)

def collect_zoom_metrics() -> str:
    runtime = getattr(app.state, "zoom_rtms", None)
    return runtime.collect_metrics() if runtime is not None else ""


metrics_router = create_metrics_router(viewer_manager, collect_zoom_metrics=collect_zoom_metrics)
app.include_router(metrics_router)

reviews_router = create_review_router()
app.include_router(reviews_router)

calender_router = create_calender_router()
app.include_router(calender_router)


@app.get("/healthz", include_in_schema=False)
async def health():
    return {"status": "ok"}


app.mount(
    "/icon.png",
    StaticFiles(directory="web/dist", html=True, check_dir=False),
    name="icon",
)

app.mount(
    "/assets",
    StaticFiles(directory="web/dist/assets", check_dir=False),
    name="assets",
)

app.mount(
    "/translations",
    StaticFiles(directory="web/dist/translations", check_dir=False),
    name="translations",
)


@app.get("/{full_path:path}", response_class=FileResponse)
async def serve_spa(request: Request, full_path: str):
    """
    Serve the single-page application's index.html for any path
    not handled by API routes or static file mounts.
    """
    if full_path.split("/", 1)[0] in {"api", "ws"}:
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse("web/dist/index.html")
