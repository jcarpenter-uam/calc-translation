import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from calc_translation.api import sessions
from calc_translation.storage.database import orm
from calc_translation.config import Settings
from calc_translation.storage.database.models import CalendarEvent, Meeting, Tenant, TenantAuthConfig, Transcript, User
from calc_translation.meetings.live import connection_manager, receiver_lease
from calc_translation.storage.database import attendees
from calc_translation.storage.live import memory_receiver
from calc_translation.storage.live.memory_cache import MemoryTranscriptCache
from calc_translation.meetings.post_meeting import completion, vtt


@pytest.mark.parametrize("value", [None, "", "  ", "null", "None"])
def test_optional_backend_urls(value):
    settings = Settings(
        _env_file=None,
        DATABASE_URL=value,
        REDIS_URL=value,
        SONIOX_API_KEY="test-key",
        ENCRYPTION_KEY="unused-in-settings-test",
        JWT_SECRET_KEY="test-key",
        MAILER_TENANT_ID="test",
        MAILER_CLIENT_ID="test",
        MAILER_CLIENT_SECRET="test",
        MAILER_SENDER_EMAIL="test@example.test",
    )
    assert settings.DATABASE_URL is None
    assert settings.REDIS_URL is None


def test_default_database_file(monkeypatch, tmp_path):
    path = tmp_path / "data" / "database.db"
    monkeypatch.setattr(orm.settings, "SQLITE_PATH", path)
    assert orm._to_sqlalchemy_database_url(None) == f"sqlite+aiosqlite:///{path}"


@pytest.mark.asyncio
async def test_sqlite_creates_schema_exports_and_persists_records(monkeypatch, tmp_path):
    sqlite_file = tmp_path / "data" / "database.db"
    url = f"sqlite+aiosqlite:///{sqlite_file}"
    db_engine = orm.create_database_engine(url)
    db_sessions = async_sessionmaker(db_engine, expire_on_commit=False)
    monkeypatch.setattr(orm, "engine", db_engine)
    monkeypatch.setattr(attendees, "AsyncSessionLocal", db_sessions)
    monkeypatch.setattr(connection_manager.settings, "REDIS_URL", None)
    monkeypatch.setattr(vtt, "AsyncSessionLocal", db_sessions)
    monkeypatch.chdir(tmp_path)
    cache = MemoryTranscriptCache()
    manager = connection_manager.ConnectionManager(cache)
    starts_at = datetime(2030, 1, 2, 10, 0, tzinfo=timezone(timedelta(hours=2)))

    try:
        await orm.init_orm()
        assert sqlite_file.is_file()
        async with db_sessions() as db:
            db.add_all([User(id="test-viewer"), Tenant(tenant_id="test-tenant")])
            meeting = orm.upsert(Meeting).values(id="test-meeting", platform="standalone")
            await db.execute(meeting.on_conflict_do_nothing(index_elements=[Meeting.id]))
            await db.commit()
            db.add_all([
                CalendarEvent(id="test-event", user_id="test-viewer", start_time=starts_at,
                              full_event_data={"source": "synthetic"}),
                TenantAuthConfig(tenant_id="test-tenant", provider_type="google",
                                 client_id="test", client_secret_encrypted="test"),
            ])
            await db.commit()

        await asyncio.gather(
            manager._record_attendee("test-meeting", "test-viewer"),
            manager._record_attendee("test-meeting", "test-viewer"),
        )
        await cache.process_message("test-meeting", "en", final_message("1_en"))
        await completion.archive_history(cache, "test-meeting", "standalone")
        assert await cache.get_history("test-meeting", "en") == []

        async with db_sessions() as db:
            db.add(CalendarEvent(id="orphan", user_id="no-such-user"))
            with pytest.raises(IntegrityError):
                await db.commit()
    finally:
        await manager.close()
        await db_engine.dispose()

    reopened = orm.create_database_engine(url)
    reopened_sessions = async_sessionmaker(reopened, expire_on_commit=False)
    monkeypatch.setattr(sessions, "AsyncSessionLocal", reopened_sessions)
    try:
        async with reopened_sessions() as db:
            meeting = await db.get(Meeting, "test-meeting")
            assert meeting.attendees == ["test-viewer"]
            assert meeting.language_hints == []
            assert not (await db.get(User, "test-viewer")).is_admin
            calendar = await db.get(CalendarEvent, "test-event")
            assert calendar.start_time == starts_at
            assert calendar.start_time.utcoffset() == timedelta(0)
            assert calendar.full_event_data == {"source": "synthetic"}
            assert not calendar.is_cancelled
            assert (await db.scalar(select(TenantAuthConfig))).id
            assert (await db.scalar(select(Transcript))).file_name == "transcript_en.vtt"

        endpoint = next(route.endpoint for route in sessions.create_sessions_router().routes
                        if route.path.endswith("/download/vtt"))
        response = await endpoint(
            integration="standalone", session_id="test-meeting", language="en",
            user_payload={"sub": "test-viewer"},
            token_payload={"user_id": "test-viewer", "session_id": "test-meeting"},
        )
        assert "Synthetic caption" in Path(response.path).read_text()
    finally:
        await reopened.dispose()


def final_message(message_id: str) -> dict:
    return {"message_id": message_id, "type": "final", "target_language": "en",
            "transcription": "Synthetic caption", "isfinalize": True,
            "vtt_timestamp": "00:00:00.000 --> 00:00:01.000"}


@pytest.mark.asyncio
async def test_memory_cache_replay_corrections_and_limits(monkeypatch):
    cache = MemoryTranscriptCache()
    first = final_message("1_en")
    await cache.process_message("a", "en", {**first, "isfinalize": False})
    assert await cache.get_history("a", "en") == []
    await cache.process_message("a", "en", first)
    await cache.process_message("a", "en", {"message_id": "1_en", "type": "status_update", "ready": True})
    assert (await cache.get_message("a", "en", "1_en"))["ready"]
    await cache.process_message("a", "en", {**first, "type": "correction", "transcription": "Updated"})
    assert (await cache.get_history("a", "en"))[0]["transcription"] == "Updated"

    monkeypatch.setattr(cache, "_language_limit", 240)
    monkeypatch.setattr(cache, "_total_limit", 240)
    second = final_message("2_en")
    await cache.process_message("a", "en", second)
    assert await cache.get_history("a", "en") == [second]
    await cache.process_message("b", "en", final_message("1_en"))
    assert await cache.get_history("a", "en") == []
    assert (await cache.get_usage_stats())["top_entries"][0]["session_id"] == "b"
    await cache.discard_history("b")
    assert (await cache.get_usage_stats())["total_bytes"] == 0


@pytest.mark.asyncio
async def test_memory_leases_expire_and_reject_old_owners(monkeypatch):
    store = memory_receiver.MemoryReceiverState()
    monkeypatch.setattr(receiver_lease, "RECEIVER_REDIS", store)
    clock = [10]
    monkeypatch.setattr(memory_receiver, "time", type("Clock", (), {"monotonic": lambda: clock[0]}))
    first = receiver_lease.ReceiverLease("meeting", "first", ttl_seconds=1)
    second = receiver_lease.ReceiverLease("meeting", "second", ttl_seconds=1)
    assert await first.acquire()
    assert not await store.set(second.key, second.owner_value, ex=1, nx=True)
    clock[0] = 12
    assert await second.acquire()
    assert not await first._compare_and_delete()
    assert not await first._compare_and_expire()
    assert await second._compare_and_delete()
    await store.aclose()


@pytest.mark.asyncio
async def test_local_viewer_delivery_and_language_control(monkeypatch):
    monkeypatch.setattr(connection_manager.settings, "REDIS_URL", None)
    cache = MemoryTranscriptCache()
    manager = connection_manager.ConnectionManager(cache)
    language_requested = asyncio.Event()

    async def on_language(language):
        assert language == "en"
        language_requested.set()

    async def record_attendee(*_args):
        pass

    class Viewer:
        def __init__(self):
            self.messages = asyncio.Queue()

        async def send_json(self, payload):
            self.messages.put_nowait(payload)

    monkeypatch.setattr(manager, "_record_attendee", record_attendee)
    manager.register_language_callback("meeting", on_language)
    viewer = Viewer()
    await manager.start()
    try:
        await manager.register_transcription_session("meeting", "standalone")
        await manager.broadcast_to_session("meeting", final_message("1_en"))
        await manager.connect(viewer, "meeting", "en", "test-viewer")
        await asyncio.wait_for(language_requested.wait(), timeout=1)
        assert (await viewer.messages.get())["message_id"] == "1_en"
        await manager.broadcast_to_session("meeting", final_message("2_en"))
        assert (await asyncio.wait_for(viewer.messages.get(), timeout=1))["message_id"] == "2_en"
        [active] = await manager.get_global_active_sessions()
        assert active["viewers"] == 1
        await manager.disconnect(viewer, "meeting")
        await manager.deregister_transcription_session("meeting")
        assert not await manager.is_session_active_global("meeting")
    finally:
        await manager.close()
