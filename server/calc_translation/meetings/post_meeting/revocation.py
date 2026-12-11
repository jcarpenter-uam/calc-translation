"""Delete locally managed artifacts for a revoked Zoom stream."""

import asyncio
import shutil

from sqlalchemy import delete

from calc_translation.data_paths import session_artifacts_dir, session_logs_dir
from calc_translation.storage.database.db import AsyncSessionLocal
from calc_translation.storage.database.models.summaries import Summary
from calc_translation.storage.database.models.transcripts import Transcript


def revoked_key(prefix: str, session_id: str) -> str:
    return f"{prefix}:zoom:revoked:{session_id}"


def _remove_files(session_id: str) -> None:
    directory = session_artifacts_dir("zoom", session_id)
    try:
        shutil.rmtree(directory)
    except FileNotFoundError:
        pass
    for log in session_logs_dir("zoom").glob(f"{directory.name}_*.log"):
        log.unlink(missing_ok=True)


async def delete_assets(session_id: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(delete(Transcript).where(Transcript.meeting_id == session_id))
        await session.execute(delete(Summary).where(Summary.meeting_id == session_id))
        await session.commit()
    await asyncio.to_thread(_remove_files, session_id)
