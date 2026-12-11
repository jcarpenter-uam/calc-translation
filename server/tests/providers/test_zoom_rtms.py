import asyncio
import hashlib
import hmac
import json
import sys
import time
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI, WebSocketException
from websockets.asyncio.server import serve

from calc_translation.providers.zoom_rtms.ingest import END, Ingest
from calc_translation.providers.zoom_rtms.streams import Stream, StreamManager
from calc_translation.providers.zoom_rtms.runtime import ZoomRtms, create_zoom_rtms
from calc_translation.providers.zoom_rtms.webhook import create_zoom_webhook_router
from calc_translation.api import transcribe
from calc_translation.meetings.post_meeting import revocation


def event(name, stream="s1", stamp=1, **payload):
    return {
        "event": f"meeting.rtms_{name}",
        "event_ts": stamp,
        "payload": {
            "rtms_stream_id": stream,
            "meeting_uuid": "meeting",
            "operator_id": "host",
            "server_urls": "wss://rtms.zoom.us",
            **payload,
        },
    }


@pytest.mark.asyncio
async def test_duplicate_start_refresh_and_standby_promotion(monkeypatch):
    finalized = []

    async def forward(stream, resumed):
        while await stream.audio.get() is not END:
            pass
        finalized.append(stream.stream_id)

    manager = StreamManager(None, None, SimpleNamespace(forward=forward))
    joined = []
    monkeypatch.setattr(manager, "_connect", lambda stream: joined.append(stream.payload["server_urls"]))

    await manager.event(event("started"))
    await manager.event(event("started"))
    await manager.event(event("started", stamp=2, server_urls="wss://new.rtms.zoom.us"))
    await manager.event(event("started", stream="s2"))
    assert joined == ["wss://rtms.zoom.us", "wss://new.rtms.zoom.us", "wss://rtms.zoom.us"]
    await manager.event(event("stopped", stamp=3, stop_reason=1))
    assert manager.primary == {"meeting": "s2"}
    assert finalized == []
    await manager.event(event("stopped", stream="s2", stamp=4, stop_reason=6))
    assert finalized == ["s2"]
    assert manager.streams == {}


@pytest.mark.asyncio
async def test_interruption_and_revocation_do_not_finalize(monkeypatch):
    finalized = []
    revoked = []

    async def forward(stream, resumed):
        if await stream.audio.get() is END:
            finalized.append(stream.stream_id)

    async def revoke(meeting_id, host_id):
        revoked.append((meeting_id, host_id))

    manager = StreamManager(None, None, SimpleNamespace(forward=forward, revoke=revoke))
    monkeypatch.setattr(manager, "_connect", lambda stream: None)
    retried = []
    monkeypatch.setattr(manager, "_retry", lambda stream: retried.append(stream.stream_id))
    await manager.event(event("started"))
    await manager.event(event("interrupted", stamp=2))
    await manager.event(event("stopped", stamp=3, stop_reason=24))
    await manager.event(event("stopped", stamp=4, stop_reason=8))
    assert retried == ["s1", "s1"]
    assert revoked == [("meeting", "host")]
    assert not finalized


@pytest.mark.asyncio
async def test_ingest_preserves_start_audio_and_end_wire_format(monkeypatch):
    received = []

    async def backend(websocket):
        async for message in websocket:
            received.append(json.loads(message))

    async with serve(backend, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        ingest = Ingest(f"ws://127.0.0.1:{port}/ws/transcribe", "unused")
        monkeypatch.setattr(ingest, "token", lambda *_: "fake-test-token")
        stream = Stream("s1", "meeting", "host", {})
        stream.audio.put_nowait(("Speaker", b"\x00\x01"))
        stream.audio.put_nowait(END)
        await asyncio.wait_for(ingest.forward(stream, resumed=False), timeout=3)
    assert received == [
        {"type": "session_start", "payload": {"meeting_uuid": "meeting", "streamId": "s1"}},
        {"userName": "Speaker", "audio": "AAE="},
        {"type": "session_end"},
    ]


def test_pinned_sdk_verifies_webhook_and_url_challenge():
    rtms = pytest.importorskip("rtms")
    secret = "synthetic-test-secret"
    stamp = str(int(time.time()))
    body = b'{"event":"endpoint.url_validation","payload":{"plainToken":"testToken"}}'
    digest = hmac.new(secret.encode(), f"v0:{stamp}:".encode() + body, hashlib.sha256).hexdigest()
    runtime = ZoomRtms(rtms, secret, Ingest("ws://127.0.0.1:8000/ws/transcribe", ""))

    @asynccontextmanager
    async def lifespan(app):
        app.state.zoom_rtms = runtime
        await runtime.start()
        try:
            yield
        finally:
            await runtime.close()

    app = FastAPI(lifespan=lifespan)
    app.include_router(create_zoom_webhook_router())
    with TestClient(app) as client:
        assert client.get("/zoom/healthz").status_code == 200
        assert client.post("/zoom", content=body).status_code == 401
        response = client.post("/zoom", content=body, headers={
            "x-zm-request-timestamp": stamp,
            "x-zm-signature": f"v0={digest}",
        })
        assert response.status_code == 200
        assert response.json()["plainToken"] == "testToken"
        assert client.get("/metrics").status_code == 404
        assert "calc_translation_zoom_active_meetings 0" in runtime.collect_metrics()
    assert not runtime.ready


def test_standalone_does_not_load_zoom_sdk(monkeypatch):
    monkeypatch.setitem(sys.modules, "rtms", None)
    assert create_zoom_rtms(SimpleNamespace(ZOOM_RTMS_ENABLED="false")) is None
    assert create_zoom_rtms(SimpleNamespace(ZOOM_RTMS_ENABLED="auto", ZM_PRIVATE_KEY="")) is None

    app = FastAPI()
    app.include_router(create_zoom_webhook_router())
    with TestClient(app) as client:
        assert client.post("/zoom", json={}).status_code == 404
        assert client.get("/zoom/healthz").status_code == 404


@pytest.mark.asyncio
async def test_zoom_metrics_follow_live_stream_state():
    stop = asyncio.Event()

    class Loop:
        async def run_async(self):
            await stop.wait()

        def stop(self):
            stop.set()

    sdk = SimpleNamespace(EventLoop=Loop, webhook_handler_async=lambda *args, **kwargs: None)
    runtime = ZoomRtms(sdk, "synthetic", Ingest("ws://127.0.0.1:8000/ws/transcribe", ""))
    await runtime.start()
    try:
        stream = Stream("stream", "meeting", "host", {}, dropped_audio=3)
        runtime.manager.streams["stream"] = stream
        runtime.manager.primary["meeting"] = stream.stream_id
        assert "calc_translation_zoom_active_meetings 1" in runtime.collect_metrics()
        assert "calc_translation_zoom_dropped_audio_frames_total{" in runtime.collect_metrics()
        runtime.manager.streams.clear()
        runtime.manager.primary.clear()
        assert "calc_translation_zoom_active_meetings 0" in runtime.collect_metrics()
    finally:
        await asyncio.wait_for(runtime.close(), timeout=1)
    assert runtime.collect_metrics() == "calc_translation_zoom_poller_up 0\n"


def test_revocation_requires_action_and_session_bound_token(monkeypatch):
    async def revoke(session_id, manager):
        assert session_id == "meeting"
        assert manager == "viewer"

    def claims(token):
        if token == "expired":
            raise WebSocketException(code=1008)
        return {"action": token, "resource": "meeting"}

    monkeypatch.setattr(transcribe, "validate_server_token", claims)
    monkeypatch.setattr(transcribe, "revoke_zoom_session", revoke)
    app = FastAPI()
    app.include_router(transcribe.create_zoom_control_router("viewer"))
    with TestClient(app) as client:
        path = "/api/internal/zoom-rtms/revoke/meeting"
        assert client.post(path).status_code == 401
        assert client.post(path, headers={"Authorization": "Bearer expired"}).status_code == 401
        assert client.post(path, headers={"Authorization": "Bearer ingest"}).status_code == 403
        assert client.post(path, headers={"Authorization": "Bearer revoke"}).status_code == 204


def test_revocation_removes_only_matching_session_artifacts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for relative in (
        "data/sessions/zoom/session%2Fid/transcript_en.vtt",
        "data/sessions/zoom/session%2Fid/summary_en.txt",
        "data/sessions/zoom/other/transcript_en.vtt",
        "data/logs/sessions/zoom/session%2Fid_2026-12-11.log",
        "data/logs/sessions/zoom/other_2026-12-11.log",
    ):
        file = tmp_path / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("synthetic test")

    revocation._remove_files("session/id")
    assert not (tmp_path / "data/sessions/zoom/session%2Fid").exists()
    assert not (tmp_path / "data/logs/sessions/zoom/session%2Fid_2026-12-11.log").exists()
    assert (tmp_path / "data/sessions/zoom/other/transcript_en.vtt").exists()
    assert (tmp_path / "data/logs/sessions/zoom/other_2026-12-11.log").exists()
