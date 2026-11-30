"""将前端会话历史组装为 LangGraph 输入 messages。"""

from __future__ import annotations

from typing import Any, Literal

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

ChatRole = Literal["user", "assistant"]

_MAX_HISTORY_MESSAGES = 40
_MAX_MESSAGE_CHARS = 12000


def _clip(text: str, limit: int = _MAX_MESSAGE_CHARS) -> str:
    t = (text or "").strip()
    if len(t) <= limit:
        return t
    return t[:limit] + "\n…（上下文过长，已截断）"


def build_chat_messages(
    message: str,
    history: list[dict[str, Any]] | None = None,
) -> list[BaseMessage]:
    """history: [{role: user|assistant, content: str}, ...]"""
    msgs: list[BaseMessage] = []
    for item in (history or [])[-_MAX_HISTORY_MESSAGES:]:
        role = str(item.get("role") or "").strip().lower()
        content = _clip(str(item.get("content") or ""))
        if not content:
            continue
        if role == "user":
            msgs.append(HumanMessage(content=content))
        elif role == "assistant":
            msgs.append(AIMessage(content=content))
    current = _clip(message)
    if not current:
        raise ValueError("message 不能为空")
    msgs.append(HumanMessage(content=current))
    return msgs


def build_chat_inputs(
    message: str,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, list[BaseMessage]]:
    return {"messages": build_chat_messages(message, history)}
