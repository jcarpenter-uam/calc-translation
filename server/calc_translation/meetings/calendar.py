"""Synchronize and list a user's stored meeting calendar."""

import logging
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import and_, select

from calc_translation.providers import calendar as provider_calendar
from calc_translation.storage.database.db import AsyncSessionLocal
from calc_translation.storage.database.models.calendar_events import CalendarEvent as CalendarEventModel
from calc_translation.storage.database.models.integrations import Integration
from calc_translation.storage.database.orm import upsert

logger = logging.getLogger(__name__)


class NoCalendarIntegration(Exception):
    """The user does not have a supported calendar integration."""


async def sync_events(user_id: str):
    platforms = []
    async with AsyncSessionLocal() as session:
        rows = await session.execute(
            select(Integration.platform).where(Integration.user_id == user_id)
        )
        platforms = [r.platform for r in rows]

    today_date = datetime.now(timezone.utc).date()
    start_dt = datetime.combine(today_date, time.min).replace(
        tzinfo=timezone.utc
    )
    end_dt = start_dt + timedelta(days=30)

    ms_start_str = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    ms_end_str = end_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    raw_events = []
    provider_type = "none"

    if "microsoft" in platforms:
        provider_type = "microsoft"
        ms_data = await provider_calendar.fetch_microsoft_events(
            user_id, ms_start_str, ms_end_str
        )
        if ms_data:
            raw_events = [provider_calendar.parse_microsoft_event(e) for e in ms_data]

    if "google" in platforms:
        provider_type = "google"
        g_data = await provider_calendar.fetch_google_events(user_id, start_dt, end_dt)
        if g_data:
            g_parsed = []
            for e in g_data:
                p = provider_calendar.parse_google_event(e)
                if p:
                    g_parsed.append(p)
            raw_events.extend(g_parsed)

    if not raw_events and provider_type == "none":
        raise NoCalendarIntegration

    parsed_events = []

    async with AsyncSessionLocal() as session:
        for ev in raw_events:
            if not ev["join_url"]:
                logger.debug(
                    f"Skipping event '{ev['subject']}': No Zoom link. (Loc: {ev.get('location')})"
                )
                continue

            display_loc = ev["location"]
            if display_loc and (
                display_loc.startswith("http") or "zoom.us" in display_loc
            ):
                display_loc = "Zoom Meeting"

            stmt = upsert(CalendarEventModel).values(
                id=ev["id"],
                user_id=user_id,
                subject=ev["subject"],
                body_content=ev["body"],
                start_time=ev["start"],
                end_time=ev["end"],
                location=display_loc,
                join_url=ev["join_url"],
                web_link=ev["web_link"],
                organizer=ev["organizer"],
                is_cancelled=ev["is_cancelled"],
                full_event_data=ev["raw"],
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[CalendarEventModel.id],
                set_={
                    "subject": stmt.excluded.subject,
                    "body_content": stmt.excluded.body_content,
                    "start_time": stmt.excluded.start_time,
                    "end_time": stmt.excluded.end_time,
                    "location": stmt.excluded.location,
                    "join_url": stmt.excluded.join_url,
                    "web_link": stmt.excluded.web_link,
                    "organizer": stmt.excluded.organizer,
                    "is_cancelled": stmt.excluded.is_cancelled,
                    "full_event_data": stmt.excluded.full_event_data,
                },
            )
            await session.execute(stmt)

            parsed_events.append(
                dict(
                    id=ev["id"],
                    subject=ev["subject"],
                    body_content=ev["body"],
                    start_time=ev["start"],
                    end_time=ev["end"],
                    location=display_loc,
                    join_url=ev["join_url"],
                    web_link=ev["web_link"],
                    organizer=ev["organizer"],
                    is_cancelled=ev["is_cancelled"],
                )
            )
        await session.commit()

    logger.info(
        f"Synced {len(parsed_events)} events via {provider_type} for {user_id}."
    )
    return parsed_events


async def list_events(user_id: str, start: datetime | None, end: datetime | None):
    clauses = [CalendarEventModel.user_id == user_id]
    if start is not None:
        clauses.append(CalendarEventModel.start_time >= start)
    if end is not None:
        clauses.append(CalendarEventModel.start_time <= end)
    async with AsyncSessionLocal() as session:
        rows = await session.execute(
            select(CalendarEventModel)
            .where(and_(*clauses))
            .order_by(CalendarEventModel.start_time.asc())
        )
        records = rows.scalars().all()

    events = []
    for row in records:
        events.append(
            dict(
                id=row.id,
                subject=row.subject,
                body_content=row.body_content,
                start_time=row.start_time,
                end_time=row.end_time,
                location=row.location,
                join_url=row.join_url,
                web_link=row.web_link,
                organizer=row.organizer,
                is_cancelled=row.is_cancelled,
            )
        )

    return events
