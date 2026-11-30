"""将 LangGraph 流式输出转换为结构化 SSE 事件。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterator

from langchain_core.messages import AIMessage, AIMessageChunk

from agent.trace import (
    MAX_THINKING_LENGTH,
    THINKING_TRUNCATION_MARKER,
    parse_turn_trace,
    slice_turn_messages,
)

THINKING_REPETITION_MARKER = "\n\n...（推理内容出现循环重复，已省略后续重复部分）"
REPETITION_MIN_LEN = 50


def compute_delta(accumulated: str, incoming: str) -> tuple[str, str]:
    if not incoming:
        return "", accumulated
    if not accumulated:
        return incoming, incoming
    if incoming.startswith(accumulated):
        return incoming[len(accumulated) :], incoming
    if accumulated.startswith(incoming):
        return "", accumulated
    return incoming, accumulated + incoming


def extract_thinking_chunk(chunk: Any) -> str:
    if chunk is None:
        return ""
    kwargs = getattr(chunk, "additional_kwargs", None) or {}
    for key in ("reasoning_content", "reasoning", "thinking"):
        value = kwargs.get(key)
        if isinstance(value, str) and value:
            return value
    response_meta = getattr(chunk, "response_metadata", None) or {}
    for key in ("reasoning_content", "reasoning", "thinking"):
        value = response_meta.get(key)
        if isinstance(value, str) and value:
            return value
    content = getattr(chunk, "content", "")
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if not isinstance(block, dict):
                continue
            block_type = block.get("type", "")
            if block_type in {"thinking", "reasoning"}:
                text = block.get("thinking") or block.get("reasoning") or block.get("text", "")
                if text:
                    parts.append(str(text))
        return "".join(parts)
    return ""


def extract_token(chunk: Any) -> str:
    if chunk is None:
        return ""
    content = getattr(chunk, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text", "")
                if text:
                    parts.append(str(text))
        return "".join(parts)
    return ""


def extract_state_values(chunk: Any) -> dict[str, Any] | None:
    if not isinstance(chunk, dict):
        return None
    if "messages" in chunk or "__interrupt__" in chunk:
        return chunk
    for value in chunk.values():
        if isinstance(value, dict) and ("messages" in value or "__interrupt__" in value):
            return value
    return None


def normalize_stream_chunk(raw: Any) -> tuple[str, Any]:
    if isinstance(raw, tuple):
        if len(raw) == 2 and isinstance(raw[0], str):
            return raw[0], raw[1]
        if len(raw) == 3 and isinstance(raw[1], str):
            return raw[1], raw[2]
    return "values", raw


@dataclass
class _ThinkingStreamTracker:
    accumulated: str = ""
    streamed: bool = False
    active: bool = False
    _halted: bool = False

    def push(self, incoming: str) -> str:
        if self._halted or not incoming:
            return ""
        delta, new_accumulated = compute_delta(self.accumulated, incoming)
        halted_delta = self._maybe_halt(new_accumulated)
        if halted_delta is not None:
            return halted_delta
        self.accumulated = new_accumulated
        if delta:
            self.streamed = True
            self.active = True
        return delta

    def _maybe_halt(self, text: str) -> str | None:
        if self._halted:
            return ""
        max_block = min(500, len(text) // 2)
        if max_block >= REPETITION_MIN_LEN:
            for block_len in range(REPETITION_MIN_LEN, max_block + 1):
                tail = text[-block_len:]
                prior = text[:-block_len]
                if tail in prior:
                    idx = prior.index(tail)
                    self.accumulated = text[:idx] + THINKING_REPETITION_MARKER
                    self._halted = True
                    return THINKING_REPETITION_MARKER
        if len(text) > MAX_THINKING_LENGTH:
            self.accumulated = (
                text[:MAX_THINKING_LENGTH]
                + THINKING_TRUNCATION_MARKER.format(length=len(text))
            )
            self._halted = True
            return THINKING_TRUNCATION_MARKER.format(length=len(text))
        return None

    def close(self) -> bool:
        was_active = self.active
        self.active = False
        return was_active

    def reset_turn(self) -> None:
        self.accumulated = ""
        self.streamed = False
        self.active = False
        self._halted = False


def iter_chat_stream_events(
    graph: Any,
    inputs: dict[str, Any],
    config: dict[str, Any],
    *,
    agent_id: str,
    thread_id: str,
) -> Iterator[dict[str, Any]]:
    yield {"event": "start", "agent_id": agent_id, "thread_id": thread_id}

    seen_steps = 0
    emitted_tokens = False
    final_state: dict[str, Any] | None = None
    thinking = _ThinkingStreamTracker()

    def _emit_thinking_done() -> Iterator[dict[str, Any]]:
        if thinking.close():
            yield {"event": "thinking_done"}

    stream = graph.stream(
        inputs,
        config=config,
        stream_mode=["values", "messages"],
    )

    for raw in stream:
        mode, payload = normalize_stream_chunk(raw)

        if mode == "messages":
            msg_chunk = payload[0] if isinstance(payload, tuple) else payload
            if isinstance(msg_chunk, AIMessageChunk):
                thinking_piece = extract_thinking_chunk(msg_chunk)
                if thinking_piece:
                    delta = thinking.push(thinking_piece)
                    if delta:
                        yield {"event": "thinking_delta", "content": delta}

                token = extract_token(msg_chunk)
                if token:
                    yield from _emit_thinking_done()
                    yield {"event": "process_delta", "content": token}
            continue

        if mode != "values":
            continue

        state = extract_state_values(payload)
        if state is None:
            continue

        final_state = state
        messages = state.get("messages") or []
        turn_messages = slice_turn_messages(messages)
        steps, final_message = parse_turn_trace(turn_messages)

        if len(steps) > seen_steps:
            for step in steps[seen_steps:]:
                step_type = step.get("type")
                if step_type == "thinking" and thinking.streamed:
                    continue
                if step_type != "thinking":
                    yield from _emit_thinking_done()
                yield {"event": "step", "step": step}
                if step_type == "tool_call":
                    thinking.reset_turn()
            seen_steps = len(steps)

    if final_state is None:
        yield {"event": "error", "message": "Agent 未返回结果"}
        return

    messages = final_state.get("messages") or []
    turn_messages = slice_turn_messages(messages)
    steps, final_message = parse_turn_trace(turn_messages)

    yield from _emit_thinking_done()

    if final_message and not emitted_tokens:
        yield {"event": "token", "content": final_message}

    yield {
        "event": "done",
        "agent_id": agent_id,
        "thread_id": thread_id,
        "message": final_message or "（无回复内容）",
        "steps": steps,
        "status": "completed",
    }


def _collect_tool_calls(turn_messages: list[Any]) -> list[dict[str, Any]]:
    tool_calls: list[dict[str, Any]] = []
    for msg in turn_messages:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            tool_calls.extend(msg.tool_calls)
    return tool_calls
