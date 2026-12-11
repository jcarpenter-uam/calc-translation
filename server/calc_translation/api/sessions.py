import asyncio
import logging
import os
from datetime import datetime

from calc_translation.auth.authentication import get_current_user_payload, validate_client_token
from calc_translation.data_paths import session_artifacts_dir
from calc_translation.storage.database.db import AsyncSessionLocal
from calc_translation.observability.logging_setup import log_step
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from calc_translation.storage.database.models.meetings import Meeting
from calc_translation.storage.database.models.transcripts import Transcript
from sqlalchemy import select

logger = logging.getLogger(__name__)

def create_sessions_router() -> APIRouter:
    """
    Creates the REST API router for session management,
    including active session viewing and transcript downloads.
    """
    router = APIRouter(
        prefix="/api/session",
    )
    LOG_STEP = "API-SESSION"

    # NOTE: Requires User Auth AND Session Token
    @router.get(
        "/{integration}/{session_id:path}/download/vtt",
    )
    async def download_session_vtt(
        integration: str,
        session_id: str,
        language: str = Query(
            ..., description="The language code for the transcript to download"
        ),
        user_payload: dict = Depends(get_current_user_payload),
        token_payload: dict = Depends(validate_client_token),
    ):
        """
        Allows a user to download the WebVTT (transcript.vtt) file
        for a completed session.
        SECURED: Checks that the cookie user matches the token user.
        """
        with log_step(LOG_STEP):
            cookie_user_id = user_payload.get("sub")
            token_user_id = token_payload.get("user_id") or token_payload.get("sub")

            token_session_id = token_payload.get("session_id") or token_payload.get(
                "resource"
            )

            logger.info(
                f"Download Request: User '{cookie_user_id}' for Session '{session_id}' (Language: {language})"
            )

            if cookie_user_id != token_user_id:
                logger.warning(
                    f"Download Denied: Cookie user '{cookie_user_id}' != Token user '{token_user_id}'"
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You are not authorized to access this session download.",
                )

            if token_session_id != session_id:
                logger.warning(
                    f"Download Denied: Token session '{token_session_id}' != URL session '{session_id}'"
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid token for this specific session ID.",
                )
            try:
                language_code = language
                resolved_session_id = session_id
                file_name = None
                meeting_date_for_filename = datetime.now()

                async with AsyncSessionLocal() as session:
                    m_result = await session.execute(
                        select(Meeting).where(Meeting.id == session_id)
                    )
                    m_row = m_result.scalar_one_or_none()

                    is_shared_two_way_mode = bool(
                        m_row
                        and m_row.platform == "standalone"
                        and m_row.translation_type == "two_way"
                    )
                    if is_shared_two_way_mode:
                        language_code = "two_way"
                    if m_row:
                        meeting_date_for_filename = (
                            m_row.started_at or m_row.meeting_time or meeting_date_for_filename
                        )

                    if m_row and m_row.readable_id:
                        t_result = await session.execute(
                            select(
                                Transcript.file_name,
                                Transcript.meeting_id,
                                Meeting.started_at,
                                Meeting.meeting_time,
                            )
                            .join(Meeting, Transcript.meeting_id == Meeting.id)
                            .where(
                                Meeting.readable_id == m_row.readable_id,
                                Transcript.language_code == language_code,
                                Meeting.platform == m_row.platform,
                            )
                            .order_by(Transcript.creation_date.desc())
                            .limit(1)
                        )
                        t_row = t_result.first()

                        if t_row:
                            file_name = t_row.file_name
                            resolved_session_id = t_row.meeting_id
                            meeting_date_for_filename = (
                                t_row.started_at
                                or t_row.meeting_time
                                or meeting_date_for_filename
                            )
                            logger.info(
                                f"Resolved latest transcript via readable_id: {session_id} -> {resolved_session_id}"
                            )

                    if not file_name:
                        t_result = await session.execute(
                            select(Transcript.file_name).where(
                                Transcript.meeting_id == session_id,
                                Transcript.language_code == language_code,
                            )
                        )
                        t_row = t_result.first()
                        if t_row:
                            file_name = t_row.file_name

                if not file_name:
                    logger.warning(
                        f"Transcript record not found in DB for session: {session_id} (Lang: {language_code})"
                    )
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Transcript ({language_code}) not found. The session may be invalid or processing not complete.",
                    )

                file_path = session_artifacts_dir(integration, resolved_session_id) / file_name

                if not await asyncio.to_thread(os.path.isfile, file_path):
                    logger.warning(f"Transcript file not found on disk: {file_path}")
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Transcript file not found on disk. It may have been moved or deleted.",
                    )

                logger.debug(
                    f"User '{cookie_user_id}' downloading transcript. File: {file_path}"
                )

                date_token = meeting_date_for_filename.strftime("%m-%d-%y")

                return FileResponse(
                    path=file_path,
                    filename=f"{integration}_{date_token}_{language_code}.vtt",
                    media_type="text/vtt",
                )

            except HTTPException as e:
                logger.warning(
                    f"Failed download attempt by user '{cookie_user_id}' for session '{session_id}': {e.detail}"
                )
                raise
            except Exception as e:
                logger.error(
                    f"Unexpected error for user '{cookie_user_id}' downloading session '{session_id}': {e}",
                    exc_info=True,
                )
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"An error occurred while retrieving the file: {e}",
                )

    return router
