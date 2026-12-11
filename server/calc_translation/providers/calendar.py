"""Fetch and normalize Microsoft and Google calendar events."""

import logging
from datetime import datetime, timezone

from .entra import get_valid_microsoft_token
from .google import get_valid_google_token
from .http_client import get_http_client

logger = logging.getLogger(__name__)


async def fetch_microsoft_events(user_id: str, start_str: str, end_str: str):
    access_token = await get_valid_microsoft_token(user_id)
    if not access_token:
        return None

    url = (
        f"https://graph.microsoft.com/v1.0/me/calendarView"
        f"?startDateTime={start_str}"
        f"&endDateTime={end_str}"
        f"&$top=50"
        f"&$orderby=start/dateTime"
    )

    client = get_http_client()
    response = await client.get(
        url, headers={"Authorization": f"Bearer {access_token}"}
    )

    if response.status_code != 200:
        logger.error(f"Microsoft Graph API Error: {response.text}")
        return None

    data = response.json()
    return data.get("value", [])

async def fetch_google_events(user_id: str, start_dt: datetime, end_dt: datetime):
    access_token = await get_valid_google_token(user_id)
    if not access_token:
        return None

    time_min = start_dt.isoformat().replace("+00:00", "Z")
    time_max = end_dt.isoformat().replace("+00:00", "Z")

    url = (
        f"https://www.googleapis.com/calendar/v3/calendars/primary/events"
        f"?timeMin={time_min}"
        f"&timeMax={time_max}"
        f"&singleEvents=true"
        f"&orderBy=startTime"
    )

    client = get_http_client()
    response = await client.get(
        url, headers={"Authorization": f"Bearer {access_token}"}
    )

    if response.status_code != 200:
        logger.error(f"Google Calendar API Error: {response.text}")
        return None

    data = response.json()
    return data.get("items", [])

def parse_microsoft_event(event):
    event_id = event.get("id")
    subject = event.get("subject")
    is_cancelled = event.get("isCancelled", False)

    start_raw = (event.get("start") or {}).get("dateTime")
    end_raw = (event.get("end") or {}).get("dateTime")

    start_time = (
        datetime.fromisoformat(start_raw).replace(tzinfo=timezone.utc)
        if start_raw
        else None
    )
    end_time = (
        datetime.fromisoformat(end_raw).replace(tzinfo=timezone.utc)
        if end_raw
        else None
    )

    location_obj = event.get("location") or {}
    location = location_obj.get("displayName")
    if not location:
        locs = event.get("locations", [])
        if locs:
            location = locs[0].get("displayName")

    web_link = event.get("webLink")
    organizer = event.get("organizer", {}).get("emailAddress", {}).get("name")
    body_content = (event.get("body") or {}).get("content")

    join_url = None
    if location and "zoom.us" in location:
        join_url = location

    return {
        "id": event_id,
        "subject": subject,
        "body": body_content,
        "start": start_time,
        "end": end_time,
        "location": location,
        "join_url": join_url,
        "web_link": web_link,
        "organizer": organizer,
        "is_cancelled": is_cancelled,
        "raw": event,
    }

def parse_google_event(event):
    try:
        event_id = event.get("id")
        subject = event.get("summary")
        status = event.get("status")
        is_cancelled = status == "cancelled"

        start_raw = event.get("start", {}).get("dateTime")
        end_raw = event.get("end", {}).get("dateTime")

        start_time = None
        if start_raw:
            try:
                dt = datetime.fromisoformat(start_raw)
                start_time = dt.astimezone(timezone.utc)
            except ValueError:
                if start_raw.endswith("Z"):
                    start_raw = start_raw[:-1] + "+00:00"
                    dt = datetime.fromisoformat(start_raw)
                    start_time = dt.astimezone(timezone.utc)
                else:
                    start_time = datetime.fromisoformat(start_raw).replace(
                        tzinfo=timezone.utc
                    )

        end_time = None
        if end_raw:
            try:
                dt = datetime.fromisoformat(end_raw)
                end_time = dt.astimezone(timezone.utc)
            except ValueError:
                if end_raw.endswith("Z"):
                    end_raw = end_raw[:-1] + "+00:00"
                    dt = datetime.fromisoformat(end_raw)
                    end_time = dt.astimezone(timezone.utc)
                else:
                    end_time = datetime.fromisoformat(end_raw).replace(
                        tzinfo=timezone.utc
                    )

        location = event.get("location")
        web_link = event.get("htmlLink")
        organizer = event.get("organizer", {}).get("email")
        body_content = event.get("description")

        join_url = None
        if location and "zoom.us" in location:
            join_url = location

        return {
            "id": event_id,
            "subject": subject,
            "body": body_content,
            "start": start_time,
            "end": end_time,
            "location": location,
            "join_url": join_url,
            "web_link": web_link,
            "organizer": organizer,
            "is_cancelled": is_cancelled,
            "raw": event,
        }
    except Exception as e:
        logger.error(
            f"Error parsing google event {event.get('id')}: {e}", exc_info=True
        )
        return None
