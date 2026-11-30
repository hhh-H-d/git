"""Quake 配置读取测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from agent.trace import _tool_result_status


def test_tool_result_status_detects_errors() -> None:
    assert _tool_result_status("") == "error"
    assert _tool_result_status("Error calling tool: u3025") == "error"
    assert _tool_result_status('{"ok": false, "error": "401"}') == "error"
    assert _tool_result_status('{"ok": true, "total": 1}') == "success"


def test_get_quake_api_key_from_credentials(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "quake-creds.db"
    monkeypatch.setattr(
        "db.database.get_database_url",
        lambda: f"sqlite:///{db_path}",
    )

    import db.database as database

    database._engine = None
    database._SessionLocal = None

    from db.database import init_db
    from db.credentials import save_credentials
    from agent.tools.quake_config import get_quake_api_key

    init_db()
    save_credentials(quake_api_key="settings-quake-token-abc")
    assert get_quake_api_key() == "settings-quake-token-abc"
