"""Viewer session lifecycle and waiting-room resolution."""

import logging

from calc_translation.storage.database.db import AsyncSessionLocal
from calc_translation.observability.logging_setup import log_step, session_id_var
from fastapi import WebSocket, WebSocketDisconnect, status
from calc_translation.providers.zoom import get_meeting_data
from calc_translation.storage.database.models.meetings import Meeting
from sqlalchemy import select

from .connection_manager import ConnectionManager

logger = logging.getLogger(__name__)


async def handle_viewer_session(
    websocket: WebSocket,
    session_id: str,
    viewer_manager: ConnectionManager,
    language_code: str,
    user_id: str,
):
    """
    Handles the business logic for a single viewer's WebSocket session.
    Also handles "early join" logic where we verify the meeting via Zoom API if not in DB.
    """
    resolved_session_id = session_id
    shared_two_way_mode = False
    session_token = session_id_var.set(session_id)
    registered = False

    try:
        with log_step("WEBSOCKET"):
            if not await viewer_manager.is_session_active_global(session_id):
                logger.info(
                    f"Session '{session_id}' not currently active. Checking DB for meeting record..."
                )
                meeting_exists = False
                readable_id = None
                platform = None
                async with AsyncSessionLocal() as session:
                    result = await session.execute(
                        select(Meeting).where(Meeting.id == session_id)
                    )
                    row = result.scalar_one_or_none()
                    if row:
                        meeting_exists = True
                        shared_two_way_mode = bool(
                            row.platform == "standalone"
                            and row.translation_type == "two_way"
                        )

                        # TODO: START OF JANK SOLUTION
                        # It needs to be improved when im not on a deadline
                        readable_id = row.readable_id
                        platform = row.platform

                    if readable_id and platform:
                        sibling_result = await session.execute(
                            select(Meeting.id)
                            .where(
                                Meeting.readable_id == readable_id,
                                Meeting.platform == platform,
                                Meeting.id != session_id,
                            )
                            .order_by(Meeting.started_at.desc())
                        )
                        siblings = sibling_result.all()

                        for sibling in siblings:
                            candidate_session_id = sibling.id
                            if await viewer_manager.is_session_active_global(
                                candidate_session_id
                            ):
                                logger.info(
                                    f"Found active sibling session. Redirecting {session_id} -> {candidate_session_id}"
                                )
                                resolved_session_id = candidate_session_id
                                session_id_var.set(resolved_session_id)
                                break
                        # TODO: END OF JANK SOLUTION

                if not meeting_exists:
                    logger.info(
                        f"Meeting '{session_id}' not found in DB. Attempting to fetch from Zoom API..."
                    )
                    try:
                        resolved_session_id = await get_meeting_data(
                            meeting_identifier=session_id,
                            is_waiting_room=True,
                            user_id=user_id,
                        )
                        logger.info(
                            f"Resolved meeting '{session_id}' to UUID '{resolved_session_id}'."
                        )

                    except Exception as e:
                        logger.warning(
                            f"Viewer failed to connect: Session '{session_id}' not found and Zoom fetch failed: {e}"
                        )
                        await websocket.close(code=4004, reason="Session not found")
                        return

                if resolved_session_id != session_id:
                    logger.info(
                        f"Switching session context from {session_id} to {resolved_session_id}"
                    )
                    session_id_var.set(resolved_session_id)

            registered = True
            await viewer_manager.connect(
                websocket, resolved_session_id, language_code, user_id
            )

            session_meta = await viewer_manager.get_session_metadata_global(
                resolved_session_id
            )
            if session_meta:
                shared_two_way_mode = bool(session_meta.get("shared_two_way_mode"))

            status_msg = (
                "active"
                if await viewer_manager.is_session_active_global(resolved_session_id)
                else "waiting"
            )

            logger.debug(
                f"Viewer connected to session '{resolved_session_id}' (Status: {status_msg}) with language '{language_code}'."
            )

            payload = {
                "type": "status",
                "status": status_msg,
                "shared_two_way_mode": shared_two_way_mode,
            }
            send_status = getattr(viewer_manager, "send_viewer_status", None)
            if send_status:
                await send_status(websocket, payload)
            else:
                await websocket.send_json(payload)

            while True:
                await websocket.receive_text()

    except WebSocketDisconnect:
        with log_step("WEBSOCKET"):
            logger.debug(f"Viewer disconnected from session '{resolved_session_id}'.")

    except Exception as e:
        with log_step("WEBSOCKET"):
            logger.error(
                f"An unexpected error occurred in viewer session '{resolved_session_id}': {e}",
                exc_info=True,
            )

    finally:
        try:
            if registered:
                await viewer_manager.disconnect(websocket, resolved_session_id)
        finally:
            session_id_var.reset(session_token)
