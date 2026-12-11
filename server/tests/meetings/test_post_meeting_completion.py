import asyncio
from types import SimpleNamespace

import pytest

from calc_translation.meetings.post_meeting import completion


@pytest.mark.asyncio
async def test_cancel_stops_summary_before_attendee_mail(monkeypatch):
    started = asyncio.Event()
    stopped = asyncio.Event()
    emailed = []

    async def summarize(*_):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    async def email(*args):
        emailed.append(args)

    monkeypatch.setattr(completion, "email_attendees", email)
    completion.schedule("revoked-session", "zoom", SimpleNamespace(
        generate_summaries_for_attendees=summarize,
    ))
    try:
        await asyncio.wait_for(started.wait(), timeout=1)
    finally:
        await asyncio.wait_for(completion.cancel("revoked-session"), timeout=1)

    assert stopped.is_set()
    assert not emailed


@pytest.mark.asyncio
async def test_drain_waits_for_summary_and_mail(monkeypatch):
    calls = []

    async def summarize(session_id, integration):
        calls.append(("summary", session_id, integration))

    async def email(session_id, integration):
        calls.append(("email", session_id, integration))

    monkeypatch.setattr(completion, "email_attendees", email)
    completion.schedule("ended-session", "standalone", SimpleNamespace(
        generate_summaries_for_attendees=summarize,
    ))
    await asyncio.wait_for(completion.drain(), timeout=1)

    assert calls == [
        ("summary", "ended-session", "standalone"),
        ("email", "ended-session", "standalone"),
    ]
