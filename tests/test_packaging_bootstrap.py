from __future__ import annotations

import os
from pathlib import Path


def test_configure_runtime_env_sets_paddlex_cache(monkeypatch, tmp_path: Path):
    meipass = tmp_path / "meipass"
    meipass.mkdir()
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys._MEIPASS", str(meipass), raising=False)
    monkeypatch.delenv("PADDLE_PDX_CACHE_HOME", raising=False)

    from app import configure_runtime_env

    configure_runtime_env()
    assert Path(os.environ["PADDLE_PDX_CACHE_HOME"]) == meipass / ".paddlex"
