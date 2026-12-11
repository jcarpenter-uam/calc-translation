from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from calc_translation.auth.authentication import get_current_user_payload
from calc_translation.meetings import calendar
from calc_translation.observability.logging_setup import log_step


class CalendarEvent(BaseModel):
    id: str
    subject: str | None
    start_time: datetime | None
    end_time: datetime | None
    location: str | None
    join_url: str | None
    body_content: str | None
    web_link: str | None
    organizer: str | None
    is_cancelled: bool


def create_calender_router() -> APIRouter:
    """
    Creates the REST API router for users calenders.
    """
    router = APIRouter(
        prefix="/api/calender",
    )
    LOG_STEP = "API-CALENDER"

    # NOTE: Requires User Auth
    @router.get("/sync", response_model=List[CalendarEvent])
    async def sync_calendar(payload: dict = Depends(get_current_user_payload)):
        """
        Syncs calendar events from either Microsoft or Google depending on user integration.
        Stores them in the DB and returns the list.
        """
        with log_step(LOG_STEP):
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(status_code=401, detail="Invalid user session.")

            try:
                events = await calendar.sync_events(user_id)
            except calendar.NoCalendarIntegration as exc:
                raise HTTPException(status_code=403, detail="No calendar integration found.") from exc
            return [CalendarEvent(**event) for event in events]

    # NOTE: Requires User Auth
    @router.get("/", response_model=List[CalendarEvent])
    async def get_calendar(
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        payload: dict = Depends(get_current_user_payload),
    ):
        with log_step(LOG_STEP):
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(status_code=401, detail="Invalid user session.")

            events = await calendar.list_events(user_id, start, end)
            return [CalendarEvent(**event) for event in events]

    return router
