"""Resolve application-owned files below the runtime data directory."""

from pathlib import Path
from urllib.parse import quote

from calc_translation.config import settings


def _directory_component(value: str) -> str:
    if value in {"", ".", ".."}:
        raise ValueError("Invalid data directory component")
    return quote(value, safe="")


def database_path() -> Path:
    return settings.SQLITE_PATH or settings.DATA_DIR / "database.db"


def server_log_path() -> Path:
    return settings.DATA_DIR / "logs" / "server.log"


def session_logs_dir(integration: str) -> Path:
    return settings.DATA_DIR / "logs" / "sessions" / _directory_component(integration)


def session_artifacts_dir(integration: str, session_id: str) -> Path:
    return settings.DATA_DIR / "sessions" / _directory_component(integration) / _directory_component(session_id)


def bug_report_dir(report_id: int) -> Path:
    return settings.DATA_DIR / "bug-reports" / str(report_id)
