import pytest

from calc_translation import data_paths


@pytest.fixture(autouse=True)
def isolate_runtime_files(monkeypatch, tmp_path):
    monkeypatch.setattr(data_paths.settings, "DATA_DIR", tmp_path / "data")
