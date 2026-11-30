"""SecOpsAgent — Markdown 声明式多 Agent 网络安全运营。"""

from __future__ import annotations

from typing import Any

__all__ = [
    "AgentService",
    "get_agent_service",
    "run_ops",
    "run_ops_structured",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from agent import service as _service

        return getattr(_service, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
