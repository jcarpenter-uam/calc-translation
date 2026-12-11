"""Delete locally managed artifacts for a revoked Zoom stream."""

import asyncio
import shutil
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import delete

from core.db import AsyncSessionLocal
from models.summaries import Summary
from models.transcripts import Transcript


def revoked_key(prefix: str, session_id: str) -> str:
    return f"{prefix}:zoom:revoked:{session_id}"


def _remove_files(session_id: str) -> None:
    encoded = quote(session_id, safe="")
    # quote() leaves dot segments alone; they must never resolve to a parent directory.
    if encoded in {"", ".", ".."}:
        raise ValueError("Invalid Zoom meeting ID")
    try:
        shutil.rmtree(Path("output", "zoom", encoded))
    except FileNotFoundError:
        pass
    for log in Path("logs", "zoom").glob(f"{encoded}_*.log"):
        log.unlink(missing_ok=True)


async def delete_assets(session_id: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Transcript).where(Transcript.meeting_id == session_id))
        await session.execute(delete(Summary).where(Summary.meeting_id == session_id))
        await session.commit()
    await asyncio.to_thread(_remove_files, session_id)
