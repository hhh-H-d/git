"""系统工具包：导入时自动注册全部内置工具。"""

from agent.tools import fscan_tools  # noqa: F401
from agent.tools import discovery_tools  # noqa: F401
from agent.tools import evidence_tools  # noqa: F401
from agent.tools import quake_tools  # noqa: F401
from agent.tools import scope_tools  # noqa: F401
from agent.tools import skill_loader  # noqa: F401
from agent.tools import system_time_tools  # noqa: F401
from agent.tools.registry import (
    describe_tool,
    get_tool,
    get_tools,
    list_tool_descriptions,
    list_tools,
    register_tool,
)
from agent.tools.workspace import clear_workspace, get_workspace, set_workspace

__all__ = [
    "get_tool",
    "get_tools",
    "list_tools",
    "list_tool_descriptions",
    "describe_tool",
    "register_tool",
    "set_workspace",
    "get_workspace",
    "clear_workspace",
]
