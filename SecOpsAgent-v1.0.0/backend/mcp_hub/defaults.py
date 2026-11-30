"""MCP 内置服务器维护（清理遗留内置项）。"""

from __future__ import annotations

from mcp_hub import store

# 历史内置 Quake MCP id；启动时删除，测绘改走 internet_asset_discovery + 凭据
LEGACY_QUAKE_SERVER_ID = "quake"


def ensure_builtin_servers() -> None:
    """移除已废弃的内置 Quake MCP（若仍存在）。"""
    store.delete_server(LEGACY_QUAKE_SERVER_ID)
