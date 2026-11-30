"""MCP Server 管理 API。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from mcp_hub import service as mcp_service
from mcp_hub.client import format_mcp_error
from mcp_hub.models import MCPServerCreate, MCPServerUpdate

router = APIRouter(prefix="/mcp", tags=["mcp"])


@router.get("/servers")
def list_mcp_servers():
    return [mcp_service.public_server(s) for s in mcp_service.list_servers()]


@router.post("/servers")
def create_mcp_server(body: MCPServerCreate):
    if body.transport == "stdio" and not (body.command or "").strip():
        raise HTTPException(400, "stdio 模式必须填写 command")
    if body.transport in {"sse", "streamable_http"} and not (body.url or "").strip():
        raise HTTPException(400, f"{body.transport} 模式必须填写 url")
    server = mcp_service.create_server(body)
    return mcp_service.public_server(server)


@router.get("/servers/{server_id}")
def get_mcp_server(server_id: str):
    server = mcp_service.get_server(server_id)
    if server is None:
        raise HTTPException(404, f"未找到 MCP Server: {server_id}")
    return mcp_service.public_server(server)


@router.put("/servers/{server_id}")
def update_mcp_server(server_id: str, body: MCPServerUpdate):
    try:
        server = mcp_service.update_server(server_id, body)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return mcp_service.public_server(server)


@router.delete("/servers/{server_id}")
def delete_mcp_server(server_id: str):
    try:
        mcp_service.delete_server(server_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True}


@router.post("/servers/{server_id}/test")
def test_mcp_server(server_id: str):
    try:
        return mcp_service.test_server(server_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, f"连接失败: {format_mcp_error(exc)}") from exc


@router.post("/servers/{server_id}/refresh")
def refresh_mcp_server(server_id: str):
    try:
        server = mcp_service.refresh_server(server_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(400, f"刷新失败: {format_mcp_error(exc)}") from exc
    return mcp_service.public_server(server)


@router.get("/tools")
def list_mcp_tools():
    return mcp_service.list_attached_tool_summaries()
