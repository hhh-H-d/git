"""从 LangGraph 消息历史解析 ReAct 执行步骤（供会话 UI 展示）。"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.messages.utils import messages_from_dict

TRACE_MARKER = "__itops_trace__"
MAX_TOOL_RESULT_CHARS = 4000
MAX_THINKING_LENGTH = 5000
THINKING_TRUNCATION_MARKER = "\n\n...（推理过程过长，已截断；原始长度 {length} 字符）"


def normalize_messages(messages: list[Any]) -> list[Any]:
    """将 LangGraph state 中的 dict 消息转为 LangChain Message 对象。"""
    if not messages:
        return []
    if all(isinstance(m, (AIMessage, HumanMessage, ToolMessage)) for m in messages):
        return list(messages)
    if any(isinstance(m, dict) for m in messages):
        try:
            return messages_from_dict(messages)
        except Exception:
            return list(messages)
    return list(messages)


def slice_turn_messages(messages: list[Any]) -> list[Any]:
    last_human = -1
    msgs = normalize_messages(messages)
    for idx, msg in enumerate(msgs):
        if isinstance(msg, HumanMessage):
            last_human = idx
    if last_human < 0:
        return list(msgs)
    return list(msgs[last_human + 1 :])


def extract_thinking(msg: AIMessage) -> str | None:
    thinking = None
    kwargs = getattr(msg, "additional_kwargs", None) or {}
    for key in ("reasoning_content", "reasoning", "thinking"):
        value = kwargs.get(key)
        if isinstance(value, str) and value.strip():
            thinking = value.strip()
            break

    if thinking is None:
        response_meta = getattr(msg, "response_metadata", None) or {}
        for key in ("reasoning_content", "reasoning", "thinking"):
            value = response_meta.get(key)
            if isinstance(value, str) and value.strip():
                thinking = value.strip()
                break

    if thinking is None:
        content = msg.content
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
            if parts:
                thinking = "\n".join(parts).strip()

    if thinking and len(thinking) > MAX_THINKING_LENGTH:
        thinking = thinking[:MAX_THINKING_LENGTH] + THINKING_TRUNCATION_MARKER.format(
            length=len(thinking)
        )
    return thinking


def extract_text_content(msg: AIMessage) -> str:
    content = msg.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        texts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text", "")
                if text:
                    texts.append(str(text))
        return "\n".join(texts).strip()
    return str(content).strip()


def _truncate(text: str, limit: int = MAX_TOOL_RESULT_CHARS) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "\n…（已截断）"


def _tool_result_status(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return "error"
    lower = text.lower()
    if text.startswith("[MCP Error]") or "error calling tool" in lower:
        return "error"
    if "u3025" in text or "401" in text or "未配置" in text:
        return "error"
    if '"ok": false' in lower or '"ok":false' in lower or '"iserror": true' in lower:
        return "error"
    if text.startswith("{") and '"error"' in text and '"ok": true' not in lower:
        try:
            payload = json.loads(text)
            if isinstance(payload, dict) and payload.get("ok") is False:
                return "error"
        except json.JSONDecodeError:
            pass
    return "success"


def try_parse_subagent_trace(content: str) -> dict[str, Any] | None:
    text = (content or "").strip()
    if not text.startswith("{"):
        return None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict) or not payload.get(TRACE_MARKER):
        return None
    steps = payload.get("steps")
    if not isinstance(steps, list):
        steps = []
    return {"summary": str(payload.get("summary", "")), "steps": steps}


def build_subagent_trace_payload(summary: str, steps: list[dict[str, Any]]) -> str:
    """子智能体工具返回：供主 Agent 阅读的 summary + 嵌套 steps。"""
    return json.dumps(
        {
            TRACE_MARKER: True,
            "summary": summary,
            "steps": steps,
        },
        ensure_ascii=False,
    )


def parse_turn_trace(turn_messages: list[Any]) -> tuple[list[dict[str, Any]], str]:
    steps: list[dict[str, Any]] = []
    final_message = ""
    fallback_thinking_msg: Any | None = None

    for msg in reversed(turn_messages):
        if isinstance(msg, AIMessage) and not msg.tool_calls:
            text = extract_text_content(msg)
            if text:
                final_message = text
                break
            thinking = extract_thinking(msg)
            if thinking:
                final_message = thinking
                fallback_thinking_msg = msg
                break

    for msg in turn_messages:
        if isinstance(msg, AIMessage):
            if msg is fallback_thinking_msg:
                continue
            thinking = extract_thinking(msg)
            if thinking:
                steps.append({"type": "thinking", "content": thinking})

            if msg.tool_calls:
                text = extract_text_content(msg)
                if text and text != final_message:
                    steps.append({"type": "text", "content": text})
                for tc in msg.tool_calls:
                    steps.append(
                        {
                            "type": "tool_call",
                            "tool": tc.get("name", ""),
                            "args": tc.get("args") or {},
                            "call_id": tc.get("id", ""),
                        }
                    )
                continue

            text = extract_text_content(msg)
            if text and text != final_message:
                steps.append({"type": "text", "content": text})

        elif isinstance(msg, ToolMessage):
            tool_name = getattr(msg, "name", "") or ""
            raw = msg.content if isinstance(msg.content, str) else str(msg.content)
            nested = try_parse_subagent_trace(raw)
            if nested is not None:
                steps.append(
                    {
                        "type": "subagent",
                        "tool": tool_name,
                        "content": nested.get("summary", ""),
                        "steps": nested.get("steps", []),
                    }
                )
            else:
                steps.append(
                    {
                        "type": "tool_result",
                        "tool": tool_name,
                        "content": _truncate(raw) if raw.strip() else "（工具无返回内容）",
                        "call_id": getattr(msg, "tool_call_id", ""),
                        "status": _tool_result_status(raw),
                    }
                )

    return steps, final_message
