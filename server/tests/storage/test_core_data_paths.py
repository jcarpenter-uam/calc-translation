import pytest

from calc_translation import data_paths


def test_paths_share_the_configured_data_root(tmp_path, monkeypatch):
    root = tmp_path / "data"
    monkeypatch.setattr(data_paths.settings, "SQLITE_PATH", None)

    assert data_paths.database_path() == root / "database.db"
    assert data_paths.session_artifacts_dir("zoom", "session/part") == root / "sessions/zoom/session%2Fpart"
    assert data_paths.session_logs_dir("standalone") == root / "logs/sessions/standalone"
    assert data_paths.server_log_path() == root / "logs/server.log"
    assert data_paths.bug_report_dir(1) == root / "bug-reports/1"


@pytest.mark.parametrize("invalid", ["", ".", ".."])
def test_session_paths_reject_dot_segments(invalid):
    with pytest.raises(ValueError):
        data_paths.session_artifacts_dir("zoom", invalid)
