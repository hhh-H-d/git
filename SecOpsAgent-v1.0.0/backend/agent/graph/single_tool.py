"""单工具调用约束：禁止一次模型回复发起多个并行工具。"""

from __future__ import annotations

import logging
from typing import Any

from langchain.agents.middleware.types import AgentMiddleware, AgentState
from langchain_core.messages import AIMessage

logger = logging.getLogger(__name__)


class SingleToolCallMiddleware(AgentMiddleware):
    """限制每轮模型回复最多执行一个工具调用。"""

    def after_model(self, state: AgentState, runtime) -> dict[str, Any] | None:
        messages = state.get("messages") or []
        if not messages:
            return None

        last_ai: AIMessage | None = None
        for msg in reversed(messages):
            if isinstance(msg, AIMessage):
                last_ai = msg
                break

        if not last_ai or not last_ai.tool_calls or len(last_ai.tool_calls) <= 1:
            return None

        kept = last_ai.tool_calls[0]
        dropped = last_ai.tool_calls[1:]
        logger.warning(
            "检测到并行工具调用（%d 个），仅保留第一个 [%s]，丢弃: %s",
            len(last_ai.tool_calls),
            kept.get("name"),
            [tc.get("name") for tc in dropped],
        )
        last_ai.tool_calls = [kept]
        return {"messages": [last_ai]}

    async def aafter_model(self, state: AgentState, runtime) -> dict[str, Any] | None:
        return self.after_model(state, runtime)


def build_single_tool_call_middleware() -> SingleToolCallMiddleware:
    return SingleToolCallMiddleware()
