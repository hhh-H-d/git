"""Agent 调用辅助。"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from langgraph.graph.state import CompiledStateGraph

from agent.runtime.cancel import JobCancelled, raise_if_cancelled
from agent.runtime.dialogue import reset_current_agent, set_current_agent
from agent.runtime.chat_context import build_chat_inputs
from agent.runtime.job_events import emit_stream_event
from agent.stream_events import iter_chat_stream_events
from agent.trace import parse_turn_trace, slice_turn_messages
from llm.runtime_config import get_llm_config


def invoke_agent_with_dialogue(
    agent: CompiledStateGraph,
    task: str,
    *,
    agent_name: str,
    stage: str | None = None,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    token = set_current_agent(agent_name)
    try:
        raise_if_cancelled()
        result = agent.invoke(
            build_chat_inputs(task, history),
            config={"callbacks": []},
        )
        turn_messages = slice_turn_messages(result.get("messages") or [])
        steps, final_message = parse_turn_trace(turn_messages)
        emit_stream_event(
            {
                "event": "done",
                "agent_id": agent_name,
                "message": final_message,
                "steps": steps,
                "status": "completed",
            },
            stage=stage,
        )
        result["message"] = final_message
        result["steps"] = steps
        return result
    except JobCancelled:
        emit_stream_event(
            {"event": "error", "message": "任务已取消。"},
            stage=stage,
        )
        raise
    finally:
        reset_current_agent(token)


def stream_agent_with_dialogue(
    agent: CompiledStateGraph,
    task: str,
    *,
    agent_name: str,
    stage: str | None = None,
    history: list[dict[str, Any]] | None = None,
    thread_id: str | None = None,
) -> Iterator[dict[str, Any]]:
    """流式执行 Agent，推送结构化事件（step/token/done）。"""
    token = set_current_agent(agent_name)
    cfg = get_llm_config()
    inputs = build_chat_inputs(task, history)
    config: dict[str, Any] = {"callbacks": []}
    stream_thread = (thread_id or agent_name).strip() or agent_name
    try:
        raise_if_cancelled()
        if cfg.stream_enabled:
            final_payload: dict[str, Any] = {}
            for event in iter_chat_stream_events(
                agent,
                inputs,
                config,
                agent_id=agent_name,
                thread_id=stream_thread,
            ):
                emit_stream_event(event, stage=stage)
                if event.get("event") == "done":
                    final_payload = event
            yield {
                "message": final_payload.get("message", ""),
                "steps": final_payload.get("steps", []),
            }
        else:
            result = agent.invoke(inputs, config=config)
            turn_messages = slice_turn_messages(result.get("messages") or [])
            steps, final_message = parse_turn_trace(turn_messages)
            done_event = {
                "event": "done",
                "agent_id": agent_name,
                "message": final_message,
                "steps": steps,
                "status": "completed",
            }
            emit_stream_event(done_event, stage=stage)
            yield {"message": final_message, "steps": steps, "messages": result.get("messages")}
    except JobCancelled:
        emit_stream_event({"event": "error", "message": "任务已取消。"}, stage=stage)
        raise
    finally:
        reset_current_agent(token)
