"""Soniox stream recovery and caption assembly for one meeting language."""

import asyncio
import logging
from datetime import datetime
from typing import List, Optional

from calc_translation.observability.logging_setup import log_step, message_id_var, session_id_var, speaker_var

from calc_translation.meetings.post_meeting.vtt import TimestampService

from calc_translation.providers.soniox import (
    SonioxConnectionError,
    SonioxError,
    SonioxFatalError,
    SonioxResult,
    SonioxService,
)

logger = logging.getLogger(__name__)


class StreamHandler:
    """
    Manages the state and connection for a single Soniox stream (per target language).
    """

    def __init__(
        self,
        language_code: str,
        session_id: str,
        viewer_manager,
        loop,
        session_start_time: datetime,
        initial_utterance_count: int = 0,
        enable_diarization: bool = False,
        language_hints: Optional[List[str]] = None,
        translation_config: Optional[dict] = None,
    ):
        self.language_code = language_code
        self.session_id = session_id
        self.viewer_manager = viewer_manager
        self.loop = loop

        self.service: Optional[SonioxService] = None
        self.utterance_count = initial_utterance_count
        self.enable_diarization = enable_diarization
        self.language_hints = language_hints
        self.translation_config = translation_config

        self.is_new_utterance = True
        self.await_next_utterance = False

        self.current_speaker = "Unknown"
        self.current_message_id = None

        self.timestamp_service = TimestampService(start_time=session_start_time)
        self.connect_time = None

        self.stream_ready = asyncio.Event()

        self.reconnect_task: Optional[asyncio.Task] = None
        self.is_reconnecting = False

    def update_speaker(self, speaker: str):
        self.current_speaker = speaker
        if self.service:
            self.service.current_speaker = speaker

    async def _on_service_error(self, error: SonioxError):
        if isinstance(error, SonioxFatalError):
            with log_step("SONIOX"):
                logger.error(
                    f"Fatal Transcription Error ({self.language_code}): {error}."
                )

        elif isinstance(error, SonioxConnectionError):
            with log_step("SONIOX"):
                logger.warning(
                    f"Restartable Connection Error ({self.language_code}): {error}. Initiating reconnect..."
                )

            if not self.is_reconnecting and not self.reconnect_task:
                self.reconnect_task = asyncio.create_task(self.reconnect_service())

    async def reconnect_service(self):
        """Attempts to reconnect to Soniox with exponential backoff."""
        self.is_reconnecting = True
        attempt = 1
        max_retries = 5

        try:
            if self.service:
                await self.service.finalize_stream()

            while attempt <= max_retries:
                try:
                    logger.info(
                        f"Soniox Reconnect Attempt {attempt}/{max_retries} for {self.language_code}..."
                    )

                    await self.connect()

                    logger.info(
                        f"Soniox Reconnect Successful for {self.language_code}."
                    )
                    return

                except Exception as e:
                    wait_time = min(2**attempt, 30)
                    logger.warning(
                        f"Reconnect failed ({e}). Retrying in {wait_time}s..."
                    )
                    await asyncio.sleep(wait_time)
                    attempt += 1

            logger.error(
                f"Failed to reconnect Soniox ({self.language_code}) after {max_retries} attempts."
            )

        finally:
            self.is_reconnecting = False
            self.reconnect_task = None

    async def _on_service_close(self, code: int, reason: str):
        with log_step("SONIOX"):
            logger.info(
                f"Transcription service ({self.language_code}) closed. Code: {code}, Reason: {reason}"
            )

    async def _on_transcription_message(self, result: SonioxResult):
        await self.stream_ready.wait()

        session_token = session_id_var.set(self.session_id)
        speaker_token = speaker_var.set(self.current_speaker)

        try:
            if self.await_next_utterance:
                if result.is_final:
                    with log_step("SESSION"):
                        logger.debug(
                            f"Stream {self.language_code} finished skipping mid-utterance. "
                            f"Now synced. Next ID will be #{self.utterance_count + 1}."
                        )
                    self.await_next_utterance = False
                    self.is_new_utterance = True
                return

            has_text = (result.transcription and result.transcription.strip()) or (
                result.translation and result.translation.strip()
            )

            if self.is_new_utterance and not result.is_final and has_text:
                self.utterance_count += 1
                self.current_message_id = f"{self.utterance_count}_{self.language_code}"
                self.is_new_utterance = False

                message_id_var.set(self.current_message_id)
                with log_step("UTTERANCE"):
                    logger.debug(
                        f"Starting pipeline for utterance ({self.language_code})."
                    )

            if not self.current_message_id:
                if result.is_final:
                    self.is_new_utterance = True
                return

            has_text = (result.transcription and result.transcription.strip()) or (
                result.translation and result.translation.strip()
            )

            if has_text:
                payload_type = "final" if result.is_final else "partial"

                vtt_timestamp = None
                if payload_type == "partial":
                    self.timestamp_service.mark_utterance_start(
                        self.current_message_id, result.start_ms
                    )

                if payload_type == "final":
                    vtt_timestamp = self.timestamp_service.complete_utterance(
                        self.current_message_id, result.end_ms
                    )

                final_speaker_name = (
                    result.speaker if result.speaker else self.current_speaker
                )

                payload = {
                    "message_id": self.current_message_id,
                    "transcription": result.transcription,
                    "translation": result.translation,
                    "source_language": result.source_language,
                    "target_language": result.target_language,
                    "speaker": final_speaker_name,
                    "type": payload_type,
                    "isfinalize": result.is_final,
                    "vtt_timestamp": vtt_timestamp,
                }
                await self.viewer_manager.broadcast_to_session(self.session_id, payload)

            if result.is_final:
                with log_step("UTTERANCE"):
                    logger.debug(
                        f"Finished pipeline for utterance ({self.language_code})."
                    )

                self.is_new_utterance = True
                self.current_message_id = None
                message_id_var.set(None)

        finally:
            speaker_var.reset(speaker_token)
            session_id_var.reset(session_token)

    async def connect(self):
        self.service = SonioxService(
            on_message_callback=self._on_transcription_message,
            on_error_callback=self._on_service_error,
            on_close_callback=self._on_service_close,
            loop=self.loop,
            target_language=self.language_code,
            session_id=self.session_id,
            enable_speaker_diarization=self.enable_diarization,
            language_hints=self.language_hints,
            translation_config=self.translation_config,
        )
        self.connect_time = datetime.now()
        await self.service.connect()

    async def send_audio(self, audio_chunk: bytes):
        if self.service:
            await self.service.send_chunk(audio_chunk)

    async def send_keepalive(self):
        """Sends a keepalive JSON message to prevent Soniox timeout."""
        if self.service:
            await self.service.send_json({"type": "keepalive"})

    async def close(self):
        if self.reconnect_task:
            self.reconnect_task.cancel()
            await asyncio.gather(self.reconnect_task, return_exceptions=True)
        if self.service:
            await self.service.finalize_stream()
            if self.service.receive_task:
                try:
                    await asyncio.wait_for(self.service.receive_task, timeout=10)
                except TimeoutError:
                    logger.warning("Timed out draining Soniox stream %s", self.language_code)
                except Exception:
                    logger.exception("Failed to drain Soniox stream %s", self.language_code)
