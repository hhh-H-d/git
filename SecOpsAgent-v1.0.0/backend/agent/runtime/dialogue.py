"""Job 对话事件。"""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Any

from agent.runtime.job_events import _sink

_current_agent: ContextVar[str] = ContextVar("secops_current_agent", default="supervisor")


def set_current_agent(agent: str) -> Token:
    return _current_agent.set(agent)


def reset_current_agent(token: Token) -> None:
    _current_agent.reset(token)


def emit_dialogue(
    *,
    role: str,
    content: str = "",
    agent: str | None = None,
    tool_name: str | None = None,
    status: str | None = None,
    message: str = "",
    stage: str | None = None,
    tool_call_id: str | None = None,
    max_chars: int = 4000,
) -> None:
    sink = _sink.get()
    if sink is None:
        return
    text = content or ""
    if len(text) > max_chars:
        text = f"{text[:max_chars]}\n…(已截断)"
    sink(
        kind="dialogue",
        message=message,
        stage=stage,
        payload={
            "role": role,
            "content": text,
            "agent": agent or _current_agent.get(),
            "tool_name": tool_name,
            "status": status,
            "tool_call_id": tool_call_id,
        },
    )
