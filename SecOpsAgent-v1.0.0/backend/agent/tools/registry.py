"""系统工具注册表：按名称解析 agent 配置中的 tools 列表。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain_core.tools import BaseTool

ToolLike = BaseTool | Callable[..., Any]
_REGISTRY: dict[str, ToolLike] = {}


def register_tool(name: str | None = None):
    """装饰器：将工具登记到全局注册表。"""

    def decorator(fn: ToolLike) -> ToolLike:
        tool_name = name
        if tool_name is None:
            tool_name = getattr(fn, "name", None)
        if tool_name is None:
            tool_name = getattr(fn, "__name__", None)
        if not tool_name:
            raise ValueError("无法确定工具名称，请显式传入 name 参数")
        if isinstance(fn, BaseTool) and name:
            fn.name = tool_name
        _REGISTRY[tool_name] = fn
        return fn

    return decorator


def get_tool(name: str) -> ToolLike | None:
    return _REGISTRY.get(name)


def get_tools(names: list[str]) -> list[ToolLike]:
    tools: list[ToolLike] = []
    for name in names:
        tool = get_tool(name)
        if tool is not None:
            tools.append(tool)
    return tools


def list_tools() -> list[str]:
    return sorted(_REGISTRY.keys())


def describe_tool(name: str) -> dict[str, str]:
    tool = get_tool(name)
    if tool is None:
        return {"name": name, "description": ""}
    return {"name": name, "description": getattr(tool, "description", "") or ""}


def list_tool_descriptions() -> list[dict[str, str]]:
    return [describe_tool(name) for name in list_tools()]


def clear_registry() -> None:
    _REGISTRY.clear()
