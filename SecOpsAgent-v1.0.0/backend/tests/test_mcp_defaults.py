"""MCP 默认配置测试。"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def test_ensure_builtin_servers_removes_legacy_quake(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "mcp.db"
    monkeypatch.setattr(
        "db.database.get_database_url",
        lambda: f"sqlite:///{db_path}",
    )

    import db.database as database

    database._engine = None
    database._SessionLocal = None

    from db.database import init_db
    from mcp_hub import store
    from mcp_hub.defaults import LEGACY_QUAKE_SERVER_ID, ensure_builtin_servers
    from mcp_hub.models import MCPServerConfig

    init_db()
    store.upsert_server(
        MCPServerConfig(
            id=LEGACY_QUAKE_SERVER_ID,
            name="Quake",
            enabled=False,
            transport="streamable_http",
            url="https://quake.360.net/mcp/",
        )
    )
    assert store.get_server(LEGACY_QUAKE_SERVER_ID) is not None

    ensure_builtin_servers()
    assert store.get_server(LEGACY_QUAKE_SERVER_ID) is None
