"""将 MCP 工具桥接为 LangChain StructuredTool。"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field, create_model

from mcp_hub.client import call_tool, format_mcp_error, is_valid_api_tool_name, qualify_tool_name
from mcp_hub.models import MCPServerConfig, MCPToolInfo


def _json_type_to_python(prop: dict[str, Any]) -> type[Any]:
    t = prop.get("type")
    if isinstance(t, list):
        # nullable union e.g. ["string", "null"]
        non_null = [x for x in t if x != "null"]
        t = non_null[0] if non_null else "string"
    if t == "string":
        return str
    if t == "integer":
        return int
    if t == "number":
        return float
    if t == "boolean":
        return bool
    if t == "array":
        return list
    if t == "object":
        return dict
    return Any


def _normalize_mcp_arguments(kwargs: dict[str, Any]) -> dict[str, Any]:
    """将 LangChain 入参规范为 MCP 服务端要求的顶层字段。"""
    clean = {k: v for k, v in kwargs.items() if v is not None}
    if not clean:
        return {}

    if isinstance(clean.get("params"), dict):
        return {"params": clean["params"]}
    if isinstance(clean.get("param"), dict):
        return {"param": clean["param"]}
    if isinstance(clean.get("request"), dict):
        return {"request": clean["request"]}

    legacy = clean.get("payload")
    if isinstance(legacy, dict):
        if "start_time" in legacy or "end_time" in legacy:
            return {"params": legacy}
        if "query_type" in legacy:
            return {"param": legacy}
        return {"request": legacy}

    if "start_time" in clean or "end_time" in clean:
        return {"params": clean}
    if "query_type" in clean:
        return {"param": clean}
    if "search" in clean or "startTime" in clean or "endTime" in clean:
        return {"request": clean}
    return clean


def schema_to_args_model(model_name: str, schema: dict[str, Any] | None) -> type[BaseModel]:
    schema = schema or {}
    props = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    fields: dict[str, Any] = {}
    for key, prop in props.items():
        if not isinstance(prop, dict):
            prop = {}
        typ = _json_type_to_python(prop)
        desc = prop.get("description") or ""
        if key in required:
            fields[key] = (typ, Field(description=desc))
        else:
            default = prop.get("default", None)
            fields[key] = (typ | None, Field(default=default, description=desc))
    if not fields:
        fields["params"] = (
            dict | None,
            Field(
                default=None,
                description="统计类 XDR 工具：含 start_time、end_time 等字段的对象",
            ),
        )
        fields["param"] = (
            dict | None,
            Field(
                default=None,
                description="dbproxy 类工具：含 query_type、query 等字段的对象",
            ),
        )
        fields["request"] = (
            dict | None,
            Field(
                default=None,
                description="漏洞情报类工具：按工具说明封装 query/search 等字段",
            ),
        )
    safe = "".join(ch if ch.isalnum() else "_" for ch in model_name) or "MCPArgs"
    return create_model(safe, **fields)  # type: ignore[call-overload]


def wrap_mcp_tool(
    server: MCPServerConfig,
    tool: MCPToolInfo,
    *,
    taken: set[str] | None = None,
) -> BaseTool:
    cached = (tool.qualified_name or "").strip()
    if cached and is_valid_api_tool_name(cached) and (not taken or cached not in taken):
        qualified = cached
    else:
        qualified = qualify_tool_name(server, tool.name, taken)
    if taken is not None:
        taken.add(qualified)
    remote_name = tool.name
    input_schema = tool.input_schema
    args_model = schema_to_args_model(f"{qualified}_Args", input_schema)
    server_snapshot = server.model_copy(deep=True)

    def _run(**kwargs: Any) -> str:
        arguments = _normalize_mcp_arguments(kwargs)
        try:
            text = call_tool(server_snapshot, remote_name, arguments)
        except Exception as exc:  # noqa: BLE001
            text = json.dumps(
                {
                    "ok": False,
                    "tool": remote_name,
                    "error": format_mcp_error(exc),
                },
                ensure_ascii=False,
            )
        return text

    description = tool.description or f"MCP tool {tool.name} from {server.name}"
    if remote_name != qualified and remote_name not in description:
        description = f"{description}（MCP 原名: {remote_name}）"

    return StructuredTool.from_function(
        func=_run,
        name=qualified,
        description=description,
        args_schema=args_model,
    )


def wrap_server_tools(server: MCPServerConfig) -> list[BaseTool]:
    tools: list[BaseTool] = []
    taken: set[str] = set()
    for info in server.cached_tools or []:
        try:
            tools.append(wrap_mcp_tool(server, info, taken=taken))
        except Exception:  # noqa: BLE001
            continue
    return tools
