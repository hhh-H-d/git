"""MCP 配置持久化（SQLite system_settings）。"""

from __future__ import annotations

import json
import secrets
from typing import Any

from db.database import session_scope
from db.models import SystemSetting
from mcp_hub.models import MCPServerConfig

MCP_SETTINGS_KEY = "mcp_servers"


def new_server_id() -> str:
    return secrets.token_hex(8)


def _load_raw() -> list[dict[str, Any]]:
    with session_scope() as session:
        row = session.get(SystemSetting, MCP_SETTINGS_KEY)
        if row is None or not (row.value or "").strip():
            return []
        try:
            data = json.loads(row.value)
        except json.JSONDecodeError:
            return []
        return data if isinstance(data, list) else []


def _save_raw(items: list[dict[str, Any]]) -> None:
    payload = json.dumps(items, ensure_ascii=False)
    with session_scope() as session:
        row = session.get(SystemSetting, MCP_SETTINGS_KEY)
        if row is None:
            session.add(SystemSetting(key=MCP_SETTINGS_KEY, value=payload))
        else:
            row.value = payload


def list_servers() -> list[MCPServerConfig]:
    out: list[MCPServerConfig] = []
    for item in _load_raw():
        try:
            out.append(MCPServerConfig.model_validate(item))
        except Exception:  # noqa: BLE001
            continue
    return out


def get_server(server_id: str) -> MCPServerConfig | None:
    for server in list_servers():
        if server.id == server_id:
            return server
    return None


def save_servers(servers: list[MCPServerConfig]) -> list[MCPServerConfig]:
    _save_raw([s.model_dump(mode="json") for s in servers])
    return list_servers()


def upsert_server(server: MCPServerConfig) -> MCPServerConfig:
    servers = list_servers()
    for i, existing in enumerate(servers):
        if existing.id == server.id:
            servers[i] = server
            save_servers(servers)
            return server
    servers.append(server)
    save_servers(servers)
    return server


def delete_server(server_id: str) -> bool:
    servers = list_servers()
    next_servers = [s for s in servers if s.id != server_id]
    if len(next_servers) == len(servers):
        return False
    save_servers(next_servers)
    return True
