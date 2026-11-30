"""防止工具结果撑爆上下文。"""

from __future__ import annotations

import json
from typing import Any

from langchain.agents.middleware import wrap_tool_call
from langchain.agents.middleware.types import AgentMiddleware
from langchain_core.language_models import BaseChatModel
from langgraph.types import Command

MAX_TOOL_RESULT_CHARS = 24_000
MAX_SUBAGENT_RESULT_CHARS = 40_000


def truncate_text(text: str, limit: int, *, label: str = "内容") -> str:
    if limit <= 0 or len(text) <= limit:
        return text
    head = max(0, limit - 120)
    return (
        f"{text[:head]}\n"
        f"…({label}已截断，原文 {len(text)} 字符；请缩小范围或分页后重试)"
    )


def build_context_middleware(model: BaseChatModel) -> list[AgentMiddleware]:  # noqa: ARG001
    @wrap_tool_call
    def truncate_tool_results(request, handler):
        result = handler(request)
        if isinstance(result, Command):
            return result
        content = getattr(result, "content", None)
        if isinstance(content, str) and len(content) > MAX_TOOL_RESULT_CHARS:
            result.content = truncate_text(content, MAX_TOOL_RESULT_CHARS, label="工具返回")
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text = block.get("text", "")
                    if isinstance(text, str) and len(text) > MAX_TOOL_RESULT_CHARS:
                        block["text"] = truncate_text(
                            text, MAX_TOOL_RESULT_CHARS, label="工具返回"
                        )
        return result

    return [truncate_tool_results]


def compact_json_lists(payload: dict[str, Any], keep: int = 20) -> dict[str, Any]:
    out = dict(payload)
    for key in ("assets", "findings", "targets", "results", "items"):
        val = out.get(key)
        if isinstance(val, list) and len(val) > keep:
            out[key] = val[:keep]
            out[f"{key}_truncated"] = True
            out[f"{key}_total"] = len(val)
    return out
