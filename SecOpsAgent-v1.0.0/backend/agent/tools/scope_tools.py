"""扫描覆盖工具。"""

from __future__ import annotations

import json

from langchain.tools import tool
from agent.tools.registry import register_tool

from agent.runtime.scope import get_scope


def _dumps(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


@register_tool("scope_mark_discovered")
@tool("scope_mark_discovered")
def scope_mark_discovered(target: str, source: str = "quake") -> str:
    """标记已发现的目标资产。

    Args:
        target: URL 或 IP:port。
        source: 发现来源，如 quake、manual。
    """
    rec = get_scope().mark_discovered(target, source=source)
    return _dumps({"ok": True, "target": rec})


@register_tool("scope_mark_scanned")
@tool("scope_mark_scanned")
def scope_mark_scanned(target: str, reason: str = "") -> str:
    """标记已完成 fscan 扫描的目标。"""
    rec = get_scope().mark_scanned(target, reason=reason)
    return _dumps({"ok": True, "target": rec})


@register_tool("scope_summary")
@tool("scope_summary")
def scope_summary() -> str:
    """返回扫描覆盖摘要：已发现/已扫描/跳过/失败数量。"""
    return _dumps(get_scope().summary())


SCOPE_TOOLS = [scope_mark_discovered, scope_mark_scanned, scope_summary]
