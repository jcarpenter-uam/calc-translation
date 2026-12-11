from collections.abc import Callable

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from calc_translation.meetings.live.connection_manager import ConnectionManager
from calc_translation.observability.metrics import MetricsSampler


def create_metrics_router(
    viewer_manager: ConnectionManager,
    *,
    collect_zoom_metrics: Callable[[], str] | None = None,
):
    router = APIRouter()
    sampler = MetricsSampler(viewer_manager)
    router.add_event_handler("startup", sampler.start)
    router.add_event_handler("shutdown", sampler.close)

    @router.get("/api/metrics", response_class=PlainTextResponse)
    async def get_prometheus_metrics():
        body = await sampler.render()
        if collect_zoom_metrics is not None:
            body += collect_zoom_metrics()
        return PlainTextResponse(
            content=body,
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    return router
