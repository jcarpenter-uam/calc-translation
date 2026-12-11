import asyncio
import base64
import json
import logging
from datetime import datetime
from typing import Dict, Optional, List
from weakref import WeakValueDictionary

from calc_translation.config import settings
from calc_translation.storage.database.db import AsyncSessionLocal
from calc_translation.observability.logging_setup import (
    add_session_log_handler,
    log_step,
    remove_session_log_handler,
    session_id_var,
    speaker_var,
)
from fastapi import WebSocket, WebSocketDisconnect
from calc_translation.storage.database.models.meetings import Meeting
from sqlalchemy import select, update

from .backfill import BackfillService
from calc_translation.meetings.live import receiver_lease
from .language_stream import StreamHandler
from .receiver_lease import ReceiverLease
from calc_translation.meetings.post_meeting import completion
from calc_translation.meetings.post_meeting.revocation import delete_assets, revoked_key
from calc_translation.meetings.post_meeting.summary import SummaryService

logger = logging.getLogger(__name__)

ACTIVE_SESSIONS: Dict[str, "MeetingSession"] = {}
SESSION_LOCKS: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
ACTIVE_RECEIVERS: dict[str, WebSocket] = {}


def session_lock(session_id: str) -> asyncio.Lock:
    lock = SESSION_LOCKS.get(session_id)
    if lock is None:
        lock = SESSION_LOCKS[session_id] = asyncio.Lock()
    return lock


async def close_receiver_resources():
    await completion.drain()
    await receiver_lease.RECEIVER_REDIS.aclose()


async def revoke_zoom_session(session_id: str, viewer_manager):
    await receiver_lease.RECEIVER_REDIS.set(revoked_key(settings.REDIS_KEY_PREFIX, session_id), "1")
    async with session_lock(session_id):
        await completion.cancel(session_id)
        live = ACTIVE_SESSIONS.pop(session_id, None)
        if live:
            live.cancel_cleanup()
            sender = ACTIVE_RECEIVERS.pop(session_id, None)
            try:
                if sender:
                    await sender.close(code=1008, reason="Zoom stream revoked.")
            except RuntimeError:
                logger.debug("Revoked stream %s was already disconnected", session_id)
            await live.close_session(revoked=True)
        else:
            await viewer_manager.cache.discard_history(session_id)
        await delete_assets(session_id)


async def is_zoom_session_revoked(session_id: str) -> bool:
    return bool(await receiver_lease.RECEIVER_REDIS.exists(revoked_key(settings.REDIS_KEY_PREFIX, session_id)))


class MeetingSession:
    """
    Encapsulates the persistent state of a meeting session.
    This survives across WebSocket disconnects/reconnects.
    """

    def __init__(
        self,
        session_id: str,
        integration: str,
        viewer_manager,
        loop,
        lease: ReceiverLease,
        backfill_service: BackfillService,
        summary_service: SummaryService,
    ):
        self.session_id = session_id
        self.integration = integration
        self.viewer_manager = viewer_manager
        self.loop = loop

        self.active_handlers: Dict[str, StreamHandler] = {}
        self.handlers_lock = asyncio.Lock()

        self.start_time = datetime.now()
        self.db_start_written = False
        self.session_log_handler = None

        self.backfill_service = backfill_service
        self.summary_service = summary_service
        self.active_backfill_tasks = set()

        self.cleanup_task: Optional[asyncio.Task] = None
        self.is_closed = False
        self.language_hints: Optional[List[str]] = None
        self.translation_type: str = "one_way"
        self.translation_language_a: Optional[str] = None
        self.translation_language_b: Optional[str] = None
        self.lease = lease

    async def initialize(self):
        """Called only once when the session is first created."""
        self.session_log_handler = add_session_log_handler(
            self.session_id, self.integration
        )

        try:
            async with AsyncSessionLocal() as session:
                meeting_result = await session.execute(
                    select(Meeting).where(Meeting.id == self.session_id)
                )
                current_meeting = meeting_result.scalar_one_or_none()

                if current_meeting:
                    self.language_hints = current_meeting.language_hints
                    self.translation_type = current_meeting.translation_type or "one_way"
                    self.translation_language_a = current_meeting.translation_language_a
                    self.translation_language_b = current_meeting.translation_language_b
                    readable_id = current_meeting.readable_id

                    if readable_id:
                        sibling_result = await session.execute(
                            select(Meeting.id).where(
                                Meeting.readable_id == readable_id,
                                Meeting.platform == self.integration,
                                Meeting.id != self.session_id,
                            )
                        )
                        siblings = sibling_result.all()

                        for row in siblings:
                            old_uuid = row.id
                            await self.viewer_manager.migrate_session(
                                old_uuid, self.session_id
                            )

        except Exception as e:
            logger.error(f"Failed to migrate waiting room sessions: {e}", exc_info=True)

        await self.viewer_manager.register_transcription_session(
            self.session_id,
            self.integration,
            shared_two_way_mode=self._is_two_way_session(),
        )
        await self.lease.start_heartbeat()
        await self.viewer_manager.broadcast_to_session(
            self.session_id,
            {
                "type": "status",
                "status": "active",
                "shared_two_way_mode": self._is_two_way_session(),
            },
        )

        self.viewer_manager.register_language_callback(
            self.session_id, self._add_language_stream_wrapper
        )
        self.viewer_manager.register_language_removal_callback(
            self.session_id, self._remove_language_stream_wrapper
        )

        if self._is_two_way_session() and self.translation_language_a:
            waiting_languages = {self.translation_language_a}
        else:
            waiting_languages = self.viewer_manager.get_waiting_languages(self.session_id)
            waiting_languages.add("en")

        with log_step("SESSION"):
            logger.info(f"Initializing session with languages: {waiting_languages}")

        tasks = [self.add_language_stream(lang) for lang in waiting_languages]
        await asyncio.gather(*tasks)

    def _is_two_way_session(self) -> bool:
        return (
            self.integration == "standalone"
            and self.translation_type == "two_way"
            and bool(self.translation_language_a)
            and bool(self.translation_language_b)
        )

    def _get_translation_config(self) -> Optional[dict]:
        if not self._is_two_way_session():
            return None

        return {
            "type": "two_way",
            "language_a": self.translation_language_a,
            "language_b": self.translation_language_b,
        }

    async def _add_language_stream_wrapper(self, language_code: str):
        await self.add_language_stream(language_code)

    async def _remove_language_stream_wrapper(self, language_code: str):
        await self.remove_language_stream(language_code)

    async def add_language_stream(self, language_code: str):
        if self.is_closed:
            return

        if self._is_two_way_session() and language_code != self.translation_language_a:
            return

        async with self.handlers_lock:
            if language_code in self.active_handlers:
                return

        should_enable_diarization = self.integration == "standalone"

        handler = StreamHandler(
            language_code=language_code,
            session_id=self.session_id,
            viewer_manager=self.viewer_manager,
            loop=self.loop,
            session_start_time=self.start_time,
            initial_utterance_count=0,
            enable_diarization=should_enable_diarization,
            language_hints=self.language_hints,
            translation_config=self._get_translation_config(),
        )

        try:
            await handler.connect()

            async with self.handlers_lock:
                if language_code in self.active_handlers:
                    await handler.close()
                    return

                start_count = 0
                backfill_target_id = None
                should_wait_for_next = False
                history_cutoff = 0

                if "en" in self.active_handlers:
                    english_handler = self.active_handlers["en"]
                    current_en_count = english_handler.utterance_count
                    en_is_mid_utterance = not english_handler.is_new_utterance

                    if en_is_mid_utterance:
                        start_count = current_en_count
                        should_wait_for_next = True
                        backfill_target_id = current_en_count
                        history_cutoff = current_en_count - 1
                        with log_step("SESSION"):
                            logger.info(
                                f"New stream {language_code} joining MID-UTTERANCE #{current_en_count}. Gap backfill scheduled."
                            )
                    else:
                        start_count = current_en_count
                        should_wait_for_next = False
                        backfill_target_id = None
                        history_cutoff = current_en_count
                        with log_step("SESSION"):
                            logger.info(
                                f"New stream {language_code} joining at IDLE state (Last: #{current_en_count})."
                            )

                handler.utterance_count = start_count
                handler.await_next_utterance = should_wait_for_next
                handler.stream_ready.set()

                self.active_handlers[language_code] = handler

                if language_code != "en" and self.backfill_service:
                    if history_cutoff > 0:
                        bf_task = asyncio.create_task(
                            self.backfill_service.run_session_backfill(
                                session_id=self.session_id,
                                target_lang=language_code,
                                viewer_manager=self.viewer_manager,
                                upto_count=history_cutoff,
                            )
                        )
                        self.active_backfill_tasks.add(bf_task)
                        bf_task.add_done_callback(self.active_backfill_tasks.discard)

                    if backfill_target_id is not None:
                        gap_task = asyncio.create_task(
                            self.backfill_service.backfill_gap(
                                session_id=self.session_id,
                                target_lang=language_code,
                                gap_utterance_count=backfill_target_id,
                                viewer_manager=self.viewer_manager,
                            )
                        )
                        self.active_backfill_tasks.add(gap_task)
                        gap_task.add_done_callback(self.active_backfill_tasks.discard)

        except Exception as e:
            logger.error(f"Failed to start stream for {language_code}: {e}")
            await handler.close()

    async def remove_language_stream(self, language_code: str):
        async with self.handlers_lock:
            if language_code in self.active_handlers:
                handler = self.active_handlers.pop(language_code)
                await handler.close()

        if language_code != "en":
            await self.viewer_manager.cache.clear_language_cache(
                self.session_id, language_code
            )

    def update_start_time(self, new_start_time: datetime):
        self.start_time = new_start_time
        for h in self.active_handlers.values():
            h.timestamp_service.start_time = new_start_time

    async def dispatch_audio(self, speaker, audio_chunk):
        async with self.handlers_lock:
            handlers = list(self.active_handlers.values())

        for handler in handlers:
            handler.update_speaker(speaker)
            await handler.send_audio(audio_chunk)

    async def close_session(self, *, revoked=False):
        """Performs final cleanup and database updates."""
        if self.is_closed:
            return
        self.is_closed = True

        logger.info(f"Closing session {self.session_id} permanently.")

        try:
            async with AsyncSessionLocal() as session:
                await session.execute(
                    update(Meeting)
                    .where(Meeting.id == self.session_id)
                    .values(ended_at=datetime.now())
                )
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to update meeting end time: {e}")

        async with self.handlers_lock:
            close_tasks = [h.close() for h in self.active_handlers.values()]
            if close_tasks:
                await asyncio.gather(*close_tasks)
            self.active_handlers.clear()

        backfills = list(self.active_backfill_tasks)
        for task in backfills:
            task.cancel()
        if backfills:
            await asyncio.gather(*backfills, return_exceptions=True)

        if revoked:
            await self.viewer_manager.cache.discard_history(self.session_id)
        else:
            await completion.archive_history(self.viewer_manager.cache, self.session_id, self.integration)

        end_payload = {"type": "session_end", "message": "Session concluded."}
        await self.viewer_manager.broadcast_to_session(self.session_id, end_payload)

        if not revoked:
            completion.schedule(self.session_id, self.integration, self.summary_service)

        await self.viewer_manager.deregister_transcription_session(self.session_id)
        await self.lease.stop(release=True)
        if self.session_log_handler:
            remove_session_log_handler(self.session_log_handler)

    def schedule_cleanup(self, delay_seconds=15):
        """Schedules a forced close if no reconnect happens."""
        if self.cleanup_task:
            return

        async def _cleanup_job():
            try:
                logger.info(
                    f"Session {self.session_id} disconnected unexpectedly. "
                    f"Waiting {delay_seconds}s for reconnect..."
                )

                waited = 0
                step = 10

                while waited < delay_seconds:
                    wait_time = min(step, delay_seconds - waited)
                    await asyncio.sleep(wait_time)
                    waited += wait_time

                    if waited < delay_seconds:
                        async with self.handlers_lock:
                            for handler in self.active_handlers.values():
                                try:
                                    await handler.send_keepalive()
                                    logger.debug("Sending keep-alive to soniox")
                                except Exception as e:
                                    logger.warning(
                                        f"Failed to send keepalive for {handler.language_code}: {e}"
                                    )

                logger.warning(
                    f"Session {self.session_id} timed out waiting for reconnect. Destroying."
                )

                async with session_lock(self.session_id):
                    if ACTIVE_SESSIONS.get(self.session_id) is self:
                        del ACTIVE_SESSIONS[self.session_id]
                    await self.close_session()

            except asyncio.CancelledError:
                logger.info(f"Session {self.session_id} reconnected. Cleanup aborted.")

        self.cleanup_task = asyncio.create_task(_cleanup_job())

    def cancel_cleanup(self):
        """Cancels any pending cleanup task."""
        if self.cleanup_task:
            self.cleanup_task.cancel()
            self.cleanup_task = None


async def handle_receiver_session(
    websocket: WebSocket,
    integration: str,
    session_id: str,
    viewer_manager,
    backfill_service: BackfillService,
    summary_service: SummaryService,
):
    session_token = session_id_var.set(session_id)
    loop = asyncio.get_running_loop()
    graceful_exit = False
    meeting_session = None
    attached = False
    instance_id = getattr(viewer_manager, "_instance_id", "unknown-instance")
    lease = ReceiverLease(session_id=session_id, owner_instance=instance_id)

    try:
        async with session_lock(session_id):
            if session_id in ACTIVE_RECEIVERS:
                await websocket.close(code=1013, reason="Session already has an audio sender.")
                return
            if session_id in ACTIVE_SESSIONS:
                meeting_session = ACTIVE_SESSIONS[session_id]
                acquired = await meeting_session.lease.acquire(wait_timeout_seconds=1)
                if not acquired:
                    logger.warning(
                        f"Local receiver session {session_id} no longer owns lease."
                    )
                    await websocket.close(
                        code=1013,
                        reason="Session ownership moved to another server instance.",
                    )
                    return
                meeting_session.cancel_cleanup()
                logger.info(f"Resuming existing session: {session_id}")
            else:
                acquired = await lease.acquire(
                    wait_timeout_seconds=settings.RECEIVER_LEASE_WAIT_SECONDS
                )
                if not acquired:
                    logger.warning(
                        f"Receiver lease unavailable for {session_id}. "
                        "Another instance is currently handling this session."
                    )
                    await websocket.close(
                        code=1013,
                        reason="Session is currently active on another server instance.",
                    )
                    return

                logger.info(f"Initializing new session: {session_id}")
                meeting_session = MeetingSession(
                    session_id,
                    integration,
                    viewer_manager,
                    loop,
                    lease=lease,
                    backfill_service=backfill_service,
                    summary_service=summary_service,
                )
                try:
                    await meeting_session.initialize()
                except Exception:
                    await lease.stop()
                    raise
                ACTIVE_SESSIONS[session_id] = meeting_session
            ACTIVE_RECEIVERS[session_id] = websocket
            attached = True

        while True:
            raw_message = await websocket.receive_text()
            try:
                message = json.loads(raw_message)
            except ValueError:
                await websocket.close(code=1007, reason="Expected JSON audio or control message.")
                break
            if not isinstance(message, dict):
                await websocket.close(code=1007, reason="Expected a JSON object.")
                break

            if "type" in message:
                msg_type = message["type"]

                if msg_type == "session_start":
                    new_zero_point = datetime.now()
                    logger.info(
                        f"Received session_start. Resetting session zero point to {new_zero_point}."
                    )

                    try:
                        async with AsyncSessionLocal() as session:
                            await session.execute(
                                update(Meeting)
                                .where(Meeting.id == session_id)
                                .values(started_at=new_zero_point)
                            )
                            await session.commit()
                        meeting_session.db_start_written = True
                    except Exception as e:
                        logger.error(f"Failed to update meeting start time: {e}")

                    meeting_session.update_start_time(new_zero_point)
                    continue

                elif msg_type == "session_reconnected":
                    logger.info(
                        "Received session_reconnected. Resuming without time reset."
                    )
                    continue

                elif msg_type == "session_end":
                    logger.info("Received session_end. Closing connection gracefully.")
                    graceful_exit = True
                    break

            audio_b64 = message.get("audio")
            if not audio_b64:
                continue
            try:
                audio_chunk = base64.b64decode(audio_b64, validate=True)
            except (ValueError, TypeError):
                await websocket.close(code=1007, reason="Invalid base64 audio.")
                break

            if not meeting_session.db_start_written:
                try:
                    fallback_time = meeting_session.start_time
                    logger.info(
                        f"Using fallback zero point (start message missing): {fallback_time}"
                    )
                    async with AsyncSessionLocal() as session:
                        await session.execute(
                            update(Meeting)
                            .where(Meeting.id == session_id)
                            .values(started_at=fallback_time)
                        )
                        await session.commit()
                    meeting_session.db_start_written = True
                except Exception as e:
                    logger.error(f"Failed to update meeting start time (fallback): {e}")

            current_speaker = message.get("userName", "Unknown")
            speaker_var.set(current_speaker)
            await meeting_session.dispatch_audio(current_speaker, audio_chunk)

    except WebSocketDisconnect:
        if not graceful_exit:
            logger.warning(
                f"WebSocket disconnected abruptly for {session_id}. Scheduling cleanup."
            )
    except Exception as e:
        logger.error(f"Error in transcribe endpoint: {e}", exc_info=True)
    finally:
        speaker_var.set(None)
        session_id_var.reset(session_token)

        if attached:
            async with session_lock(session_id):
                if ACTIVE_RECEIVERS.get(session_id) is websocket:
                    ACTIVE_RECEIVERS.pop(session_id, None)
                    if graceful_exit:
                        ACTIVE_SESSIONS.pop(session_id, None)
                        await meeting_session.close_session()
                    else:
                        meeting_session.schedule_cleanup(delay_seconds=45)
