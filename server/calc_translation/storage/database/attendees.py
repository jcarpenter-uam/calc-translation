"""Persist viewer attendance using the configured database dialect."""

import logging

from sqlalchemy import text

from .db import AsyncSessionLocal
from .orm import using_sqlite

logger = logging.getLogger(__name__)


async def record_attendee(session_id: str, user_id: str):
    """
    Helper to safely add a user to the meeting's attendee list in the DB.
    """
    if not user_id:
        return
    try:
        async with AsyncSessionLocal() as session:
            if using_sqlite():
                statement = """
                    UPDATE meetings
                    SET attendees = json_insert(COALESCE(attendees, '[]'), '$[#]', :user_id)
                    WHERE id = :session_id AND NOT EXISTS (
                        SELECT 1 FROM json_each(meetings.attendees) WHERE value = :user_id
                    )
                """
            else:
                statement = """
                    UPDATE meetings
                    SET attendees = array_append(COALESCE(attendees, '{}'), :user_id)
                    WHERE id = :session_id AND (:user_id <> ALL(COALESCE(attendees, '{}')))
                """
            await session.execute(text(statement), {"user_id": user_id, "session_id": session_id})
            await session.commit()
            logger.debug(f"Recorded attendee {user_id} for session {session_id}")
    except Exception as e:
        logger.error(f"Failed to record attendee {user_id} in DB: {e}")
