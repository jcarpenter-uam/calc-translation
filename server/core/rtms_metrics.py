"""Local handoff for RTMS metrics between the two application processes."""

import logging
import os
import time
from pathlib import Path

DEFAULT_RTMS_METRICS_FILE = ".zoom-rtms-metrics"
RTMS_METRICS_INTERVAL_SECONDS = 1
RTMS_METRICS_MAX_AGE_SECONDS = 5

logger = logging.getLogger(__name__)


def read_rtms_metrics(path: Path) -> str:
    """Omit samples from a missing or stopped bridge."""
    try:
        with path.open(encoding="utf-8") as snapshot:
            if time.time() - os.fstat(snapshot.fileno()).st_mtime > RTMS_METRICS_MAX_AGE_SECONDS:
                return ""
            return snapshot.read()
    except FileNotFoundError:
        return ""
    except OSError:
        logger.debug("Could not read RTMS metrics snapshot", exc_info=True)
        return ""
