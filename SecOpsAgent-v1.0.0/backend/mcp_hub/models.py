"""MCP 服务配置模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

MCPTransport = Literal["stdio", "sse", "streamable_http"]


class MCPToolInfo(BaseModel):
    name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)
    qualified_name: str = ""


class MCPServerConfig(BaseModel):
    """一条 MCP Server 配置（stdio / SSE / Streamable HTTP）。"""

    id: str
    name: str
    enabled: bool = True
    transport: MCPTransport = "stdio"
    # stdio
    command: str = ""
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    # sse / streamable_http
    url: str = ""
    headers: dict[str, str] = Field(default_factory=dict)
    timeout: float = 60.0
    verify_ssl: bool = True
    # 挂载到 frontmatter mcp:true 的主 Agent（如网络安全运营经理）
    attach_to_agents: bool = True
    # 额外挂载到指定 Agent ID（如资产侦查Agent）
    attach_agent_ids: list[str] = Field(default_factory=list)
    # 保持 MCP 原始工具名（如 quake_search），不加 mcp_{id}_ 前缀
    native_tool_names: bool = False
    # 工具名前缀，避免冲突；默认 mcp_{id}_
    tool_prefix: str = ""
    cached_tools: list[MCPToolInfo] = Field(default_factory=list)
    last_error: str = ""
    last_synced_at: str | None = None


class MCPServerCreate(BaseModel):
    name: str
    enabled: bool = True
    transport: MCPTransport = "stdio"
    command: str = ""
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    url: str = ""
    headers: dict[str, str] = Field(default_factory=dict)
    timeout: float = 60.0
    verify_ssl: bool = True
    attach_to_agents: bool = True
    attach_agent_ids: list[str] = Field(default_factory=list)
    native_tool_names: bool = False
    tool_prefix: str = ""


class MCPServerUpdate(BaseModel):
    name: str | None = None
    enabled: bool | None = None
    transport: MCPTransport | None = None
    command: str | None = None
    args: list[str] | None = None
    env: dict[str, str] | None = None
    url: str | None = None
    headers: dict[str, str] | None = None
    timeout: float | None = None
    verify_ssl: bool | None = None
    attach_to_agents: bool | None = None
    attach_agent_ids: list[str] | None = None
    native_tool_names: bool | None = None
    tool_prefix: str | None = None
