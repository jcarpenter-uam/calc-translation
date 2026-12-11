from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from .runtime import ZoomRtms

MAX_WEBHOOK_BYTES = 2 * 1024 * 1024


def _ready_rtms(request: Request) -> ZoomRtms:
    runtime = getattr(request.app.state, "zoom_rtms", None)
    if runtime is None:
        raise HTTPException(status_code=404, detail="Zoom RTMS is disabled")
    if not runtime.ready:
        raise HTTPException(status_code=503, detail="RTMS poller unavailable")
    return runtime


def create_zoom_webhook_router() -> APIRouter:
    router = APIRouter()

    @router.get("/zoom/healthz", include_in_schema=False)
    async def health(request: Request):
        _ready_rtms(request)
        return {"status": "ok"}

    @router.post("/zoom", include_in_schema=False)
    async def webhook(request: Request):
        runtime = _ready_rtms(request)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_WEBHOOK_BYTES:
                raise HTTPException(status_code=413, detail="Webhook too large")
            body.extend(chunk)
        result = await runtime.webhook(bytes(body), request.headers)
        if result.status == 200 and result.body == {"status": "ok"}:
            return PlainTextResponse("OK")
        return JSONResponse(result.body, status_code=result.status)

    return router
