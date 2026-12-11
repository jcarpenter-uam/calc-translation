"""Generate summaries and deliver transcripts after a meeting ends."""

import asyncio
import logging
from functools import partial

from calc_translation.storage.database.db import AsyncSessionLocal
from calc_translation.storage.database.models.meetings import Meeting
from calc_translation.storage.database.models.users import User
from sqlalchemy import select

from .email import EmailService
from .summary import SummaryService
from .vtt import create_vtt_file

logger = logging.getLogger(__name__)
_tasks: dict[str, asyncio.Task] = {}


async def archive_history(cache, session_id: str, integration: str):
    await cache.flush_history(session_id, partial(create_vtt_file, session_id, integration))


def schedule(session_id: str, integration: str, summary_service: SummaryService):
    async def run():
        try:
            await summary_service.generate_summaries_for_attendees(session_id, integration)
            await email_attendees(session_id, integration)
        except Exception as e:
            logger.error("Post-processing error for session %s: %s", session_id, e, exc_info=True)

    def forget(done):
        if _tasks.get(session_id) is done:
            _tasks.pop(session_id, None)

    task = asyncio.create_task(run())
    _tasks[session_id] = task
    task.add_done_callback(forget)


async def cancel(session_id: str):
    task = _tasks.get(session_id)
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def drain():
    if _tasks:
        _, pending = await asyncio.wait(list(_tasks.values()), timeout=10)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)


async def email_attendees(session_id: str, integration: str):
    """Helper to fetch attendees and delegate email logic."""
    try:
        async with AsyncSessionLocal() as session:
            meeting_result = await session.execute(
                select(Meeting).where(Meeting.id == session_id)
            )
            meeting_details = meeting_result.scalar_one_or_none()

            attendees = []
            if meeting_details and meeting_details.attendees:
                attendee_result = await session.execute(
                    select(User.id, User.email, User.language_code).where(
                        User.id.in_(meeting_details.attendees)
                    )
                )
                attendees = attendee_result.mappings().all()

        if not attendees:
            logger.info(f"No attendees to email for session {session_id}.")
            return

        topic = meeting_details.topic if meeting_details else None

        platform = meeting_details.platform if meeting_details else integration

        started_at = meeting_details.started_at if meeting_details else None

        is_two_way_standalone = bool(
            meeting_details
            and meeting_details.platform == "standalone"
            and meeting_details.translation_type == "two_way"
        )

        email_service = EmailService()
        await email_service.send_session_transcripts(
            session_id=session_id,
            integration=platform,
            attendees=attendees,
            topic=topic,
            meeting_start_time=started_at,
            is_two_way_standalone=is_two_way_standalone,
        )

    except Exception as e:
        logger.error(f"Error in _email_attendees: {e}", exc_info=True)
