"""Job 事件槽。"""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Any, Callable, Protocol


class JobEventSink(Protocol):
    def __call__(
        self,
        *,
        kind: str,
        message: str = "",
        stage: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Any: ...


_sink: ContextVar[JobEventSink | None] = ContextVar("secops_job_event_sink", default=None)


def set_job_event_sink(sink: JobEventSink | None) -> Token:
    return _sink.set(sink)


def reset_job_event_sink(token: Token) -> None:
    _sink.reset(token)


def emit_agent(
    agent: str,
    *,
    phase: str,
    parent: str | None = None,
    status: str = "running",
    message: str = "",
    stage: str | None = None,
    **extra: Any,
) -> None:
    sink = _sink.get()
    if sink is None:
        return
    payload = {"agent": agent, "phase": phase, "parent": parent, "status": status, **extra}
    sink(kind="agent", message=message, stage=stage, payload=payload)


def emit_stream_event(event: dict[str, Any], *, stage: str | None = None) -> None:
    sink = _sink.get()
    if sink is None:
        return
    sink(
        kind=str(event.get("event") or "stream"),
        message="",
        stage=stage,
        payload=event,
    )
