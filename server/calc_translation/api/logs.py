import logging
import asyncio
from collections import deque

from calc_translation.auth.authentication import get_admin_user_payload
from calc_translation.data_paths import server_log_path
from fastapi import APIRouter, Depends, HTTPException, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/logs")

def _tail(lines: int) -> list[str]:
    with open(server_log_path(), "r", encoding="utf-8", errors="ignore") as log_file:
        return list(deque(log_file, maxlen=lines))


@router.get("/", dependencies=[Depends(get_admin_user_payload)])
async def get_server_logs(
    lines: int = Query(100, ge=1, le=1000),
):
    """
    Returns the last N lines of the server log file.
    """
    try:
        return {"logs": await asyncio.to_thread(_tail, lines)}
    except FileNotFoundError:
        return {"logs": ["Log file not found."]}
    except OSError as e:
        logger.error(f"Failed to read log file: {e}")
        raise HTTPException(status_code=500, detail="Could not read logs")


def create_logs_router():
    return router
