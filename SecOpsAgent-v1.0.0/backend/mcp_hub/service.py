"""MCP 服务层：CRUD、连通测试、工具装配。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from langchain_core.tools import BaseTool

from mcp_hub import store
from mcp_hub.bridge import wrap_server_tools
from mcp_hub.client import format_mcp_error, list_tools, test_connection
from mcp_hub.defaults import ensure_builtin_servers
from mcp_hub.models import MCPServerConfig, MCPServerCreate, MCPServerUpdate


def _clear_graphs() -> None:
    try:
        from agent.factory import clear_agent_graph_cache

        clear_agent_graph_cache()
    except Exception:  # noqa: BLE001
        pass


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_servers() -> list[MCPServerConfig]:
    ensure_builtin_servers()
    return store.list_servers()


def get_server(server_id: str) -> MCPServerConfig | None:
    return store.get_server(server_id)


def _normalize_headers(headers: dict[str, str] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in (headers or {}).items():
        clean_key = (key or "").strip().strip('"').strip("'")
        clean_val = (value or "").strip().strip('"').strip("'")
        if clean_key:
            out[clean_key] = clean_val
    return out


def create_server(body: MCPServerCreate) -> MCPServerConfig:
    data = body.model_dump()
    data["headers"] = _normalize_headers(data.get("headers"))
    server = MCPServerConfig(id=store.new_server_id(), **data)
    server = store.upsert_server(server)
    _clear_graphs()
    return server


def update_server(server_id: str, body: MCPServerUpdate) -> MCPServerConfig:
    existing = store.get_server(server_id)
    if existing is None:
        raise ValueError(f"未找到 MCP Server: {server_id}")
    data = existing.model_dump()
    patch = body.model_dump(exclude_unset=True)
    if "headers" in patch and patch["headers"] is not None:
        patch["headers"] = _normalize_headers(patch["headers"])
    data.update(patch)
    server = MCPServerConfig.model_validate(data)
    store.upsert_server(server)
    _clear_graphs()
    return server


def delete_server(server_id: str) -> None:
    if not store.delete_server(server_id):
        raise ValueError(f"未找到 MCP Server: {server_id}")
    _clear_graphs()


def refresh_server(server_id: str) -> MCPServerConfig:
    server = store.get_server(server_id)
    if server is None:
        raise ValueError(f"未找到 MCP Server: {server_id}")
    try:
        tools = list_tools(server)
        server.cached_tools = tools
        server.last_error = ""
        server.last_synced_at = _now_iso()
    except Exception as exc:  # noqa: BLE001
        server.last_error = format_mcp_error(exc)
        server.last_synced_at = _now_iso()
        store.upsert_server(server)
        raise RuntimeError(format_mcp_error(exc)) from exc
    store.upsert_server(server)
    _clear_graphs()
    return server


def test_server(server_id: str) -> dict[str, Any]:
    server = store.get_server(server_id)
    if server is None:
        raise ValueError(f"未找到 MCP Server: {server_id}")
    result = test_connection(server)
    from mcp_hub.models import MCPToolInfo

    server.cached_tools = [MCPToolInfo.model_validate(t) for t in result["tools"]]
    server.last_error = ""
    server.last_synced_at = _now_iso()
    store.upsert_server(server)
    _clear_graphs()
    return result


def public_server(server: MCPServerConfig) -> dict[str, Any]:
    return {
        "id": server.id,
        "name": server.name,
        "enabled": server.enabled,
        "transport": server.transport,
        "command": server.command,
        "args": server.args,
        "env": server.env,
        "url": server.url,
        "headers": server.headers,
        "timeout": server.timeout,
        "verify_ssl": server.verify_ssl,
        "attach_to_agents": server.attach_to_agents,
        "attach_agent_ids": server.attach_agent_ids,
        "native_tool_names": server.native_tool_names,
        "tool_prefix": server.tool_prefix,
        "cached_tools": [t.model_dump() for t in server.cached_tools],
        "tool_count": len(server.cached_tools),
        "last_error": server.last_error,
        "last_synced_at": server.last_synced_at,
    }


def _should_attach_server(server: MCPServerConfig, agent_id: str, *, mcp_enabled: bool) -> bool:
    if server.attach_agent_ids and agent_id in server.attach_agent_ids:
        return True
    if server.attach_to_agents and mcp_enabled:
        return True
    return False


def get_mcp_tools_for_agent(agent_id: str, *, mcp_enabled: bool) -> list[BaseTool]:
    """按 Agent ID 返回应挂载的 MCP 工具。"""
    ensure_builtin_servers()
    tools: list[BaseTool] = []
    seen: set[str] = set()
    for server in store.list_servers():
        if not server.enabled or not server.cached_tools:
            continue
        if not _should_attach_server(server, agent_id, mcp_enabled=mcp_enabled):
            continue
        for tool in wrap_server_tools(server):
            name = getattr(tool, "name", None)
            if not name or name in seen:
                continue
            tools.append(tool)
            seen.add(name)
    return tools


def get_attached_mcp_tools() -> list[BaseTool]:
    """兼容旧接口：等价于挂载到网络安全运营经理的工具。"""
    from agent.loader import load_all_agents

    agents = load_all_agents()
    supervisor = agents.get("网络安全运营经理")
    if supervisor is None:
        return []
    return get_mcp_tools_for_agent(supervisor.id, mcp_enabled=bool(supervisor.mcp))


def list_attached_tool_summaries() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for server in store.list_servers():
        if not server.enabled:
            continue
        for tool in server.cached_tools:
            out.append(
                {
                    "name": tool.qualified_name or tool.name,
                    "description": f"[MCP:{server.name}] {tool.description or tool.name}",
                    "server_id": server.id,
                    "server_name": server.name,
                }
            )
    return out
