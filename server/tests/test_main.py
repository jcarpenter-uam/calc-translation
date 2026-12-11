import pytest
from fastapi import HTTPException
from fastapi.responses import FileResponse

from calc_translation import app as main


@pytest.mark.asyncio
@pytest.mark.parametrize("enable_zoom", [False, True])
async def test_startup_and_shutdown_events(monkeypatch, enable_zoom):
    calls = []

    class FakeBackfill:
        pass

    class FakeSummary:
        pass

    class FakeCache:
        async def ping(self):
            calls.append("cache.ping")

        async def close(self):
            calls.append("cache.close")

    class FakeViewer:
        async def start(self):
            calls.append("viewer.start")

        async def close(self):
            calls.append("viewer.close")

    class FakeZoom:
        async def start(self):
            calls.append("zoom.start")

        async def close(self):
            calls.append("zoom.close")

    async def fake_init_http():
        calls.append("http.init")

    async def fake_close_http():
        calls.append("http.close")

    async def fake_init_db():
        calls.append("db.init")

    async def fake_close_db():
        calls.append("db.close")

    async def fake_close_receiver():
        calls.append("receiver.close")

    monkeypatch.setattr(main, "BackfillService", FakeBackfill)
    monkeypatch.setattr(main, "SummaryService", FakeSummary)
    monkeypatch.setattr(main, "transcript_cache", FakeCache())
    monkeypatch.setattr(main, "viewer_manager", FakeViewer())
    monkeypatch.setattr(main, "init_http_client", fake_init_http)
    monkeypatch.setattr(main, "close_http_client", fake_close_http)
    monkeypatch.setattr(main.db, "init_db", fake_init_db)
    monkeypatch.setattr(main.db, "close_db", fake_close_db)
    monkeypatch.setattr(main, "close_receiver_resources", fake_close_receiver)
    monkeypatch.setattr(main, "create_zoom_rtms", lambda _settings: FakeZoom() if enable_zoom else None)

    await main.startup_event()
    assert isinstance(main.app.state.backfill_service, FakeBackfill)
    assert isinstance(main.app.state.summary_service, FakeSummary)
    assert calls[:4] == ["http.init", "db.init", "cache.ping", "viewer.start"]

    await main.shutdown_event()
    assert calls[-5:] == ["receiver.close", "viewer.close", "cache.close", "db.close", "http.close"]
    assert calls[4:-5] == (["zoom.start", "zoom.close"] if enable_zoom else [])


@pytest.mark.asyncio
async def test_serve_spa_returns_index_file():
    resp = await main.serve_spa(request=None, full_path="deep/path")
    assert isinstance(resp, FileResponse)
    assert resp.path == "web/dist/index.html"


@pytest.mark.asyncio
async def test_unknown_api_path_does_not_return_the_spa():
    with pytest.raises(HTTPException) as exc_info:
        await main.serve_spa(request=None, full_path="api/unknown")
    assert exc_info.value.status_code == 404


def test_main_app_routes_include_expected_paths():
    paths = {route.path for route in main.app.routes}
    assert "/api/metrics" in paths
    assert "/zoom" in paths
    assert "/zoom/healthz" in paths
    assert "/{full_path:path}" in paths
