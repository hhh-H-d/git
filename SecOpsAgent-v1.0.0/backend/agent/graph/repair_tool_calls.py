"""修复中断后遗留的 tool_calls，避免 OpenAI 兼容 API 400。"""

from __future__ import annotations

import logging
from typing import Any

from langchain.agents.middleware.types import AgentMiddleware, AgentState
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

logger = logging.getLogger(__name__)

_INTERRUPTED_TOOL_RESULT = "[工具调用已中断或未执行]"


def repair_orphan_tool_calls(messages: list[BaseMessage]) -> list[BaseMessage]:
    if not messages:
        return messages

    repaired = list(messages)
    inserts: list[tuple[int, ToolMessage]] = []

    i = 0
    while i < len(repaired):
        msg = repaired[i]
        if not isinstance(msg, AIMessage) or not msg.tool_calls:
            i += 1
            continue

        required_ids = {tc["id"] for tc in msg.tool_calls if tc.get("id")}
        if not required_ids:
            i += 1
            continue

        j = i + 1
        answered_ids: set[str] = set()
        while j < len(repaired):
            follow = repaired[j]
            if isinstance(follow, (AIMessage, HumanMessage)):
                break
            if isinstance(follow, ToolMessage) and follow.tool_call_id:
                answered_ids.add(follow.tool_call_id)
            j += 1

        missing = required_ids - answered_ids
        next_msg = repaired[j] if j < len(repaired) else None
        if missing and isinstance(next_msg, HumanMessage):
            for tc in msg.tool_calls:
                tool_call_id = tc.get("id")
                if tool_call_id in missing:
                    inserts.append(
                        (
                            j,
                            ToolMessage(
                                content=_INTERRUPTED_TOOL_RESULT,
                                tool_call_id=tool_call_id,
                                name=tc.get("name"),
                            ),
                        )
                    )
            logger.warning(
                "检测到未完成的 tool_calls（%s），已插入占位 ToolMessage",
                sorted(missing),
            )
        i = j if j > i else i + 1

    if not inserts:
        return messages

    for pos, tool_msg in sorted(inserts, key=lambda item: item[0], reverse=True):
        repaired.insert(pos, tool_msg)
    return repaired


class RepairOrphanToolCallsMiddleware(AgentMiddleware):
    def before_model(self, state: AgentState, runtime) -> dict[str, Any] | None:
        messages = state.get("messages") or []
        repaired = repair_orphan_tool_calls(messages)
        if repaired is messages:
            return None
        return {"messages": repaired}

    async def abefore_model(self, state: AgentState, runtime) -> dict[str, Any] | None:
        return self.before_model(state, runtime)


def build_repair_orphan_tool_calls_middleware() -> RepairOrphanToolCallsMiddleware:
    return RepairOrphanToolCallsMiddleware()
