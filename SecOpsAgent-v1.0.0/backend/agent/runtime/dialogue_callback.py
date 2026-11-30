"""LangChain 回调：LLM / Tool 事件写入对话流。"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from langchain_core.callbacks.base import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import LLMResult

from agent.runtime.cancel import raise_if_cancelled
from agent.runtime.dialogue import emit_dialogue


def _message_reasoning(message: BaseMessage | None) -> str:
    if message is None:
        return ""
    meta = getattr(message, "response_metadata", None) or {}
    if isinstance(meta, dict):
        val = meta.get("reasoning_content")
        if isinstance(val, str) and val.strip():
            return val
    extra = getattr(message, "additional_kwargs", None) or {}
    if isinstance(extra, dict):
        val = extra.get("reasoning_content")
        if isinstance(val, str) and val.strip():
            return val
    return ""


def _message_text(message: BaseMessage | None) -> str:
    if message is None:
        return ""
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text") or ""))
            elif isinstance(block, str):
                parts.append(block)
        return "".join(parts)
    return str(content or "")


class JobDialogueCallback(BaseCallbackHandler):
    """将 LLM token、Thinking、Tool 事件写入 job/dialogue sink。"""

    def __init__(self, *, stream_tokens: bool = True, emit_llm_text: bool = True) -> None:
        super().__init__()
        self.stream_tokens = stream_tokens
        self.emit_llm_text = emit_llm_text
        self._planned_tool_calls: list[tuple[str, str]] = []
        self._run_tool_call_ids: dict[str, str] = {}

    def _resolve_tool_call_id(self, *, run_id: UUID, tool_name: str) -> str:
        run_key = str(run_id)
        if run_key in self._run_tool_call_ids:
            return self._run_tool_call_ids[run_key]

        for idx, (planned_id, planned_name) in enumerate(self._planned_tool_calls):
            if planned_name == tool_name:
                tool_call_id = planned_id or run_key
                del self._planned_tool_calls[idx]
                self._run_tool_call_ids[run_key] = tool_call_id
                return tool_call_id

        self._run_tool_call_ids[run_key] = run_key
        return run_key

    def on_llm_new_token(
        self,
        token: str,
        *,
        run_id: UUID,
        chunk: Any | None = None,
        **kwargs: Any,
    ) -> None:
        if not self.stream_tokens:
            return
        raise_if_cancelled()
        reasoning = ""
        if chunk is not None:
            message = getattr(chunk, "message", None)
            reasoning = _message_reasoning(message)
            if reasoning:
                emit_dialogue(
                    role="thinking",
                    content=reasoning,
                    message="thinking_token",
                )
        text = token or ""
        if not text and chunk is not None:
            text = _message_text(getattr(chunk, "message", None))
        if text:
            emit_dialogue(
                role="process",
                content=text,
                message="token",
            )

    def on_tool_start(
        self,
        serialized: dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        inputs: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        raise_if_cancelled()
        name = (serialized or {}).get("name") or "tool"
        args = inputs or {}
        try:
            content = json.dumps(args, ensure_ascii=False, indent=2, default=str)
        except TypeError:
            content = str(args)
        tool_call_id = self._resolve_tool_call_id(run_id=run_id, tool_name=str(name))
        emit_dialogue(
            role="tool",
            tool_name=name,
            content=content[:1500],
            status="running",
            tool_call_id=tool_call_id,
            message=f"tool_start:{name}",
        )

    def on_tool_end(
        self,
        output: Any,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        name = str(kwargs.get("name") or "tool")
        text = str(output)
        if len(text) > 1500:
            text = f"{text[:1500]}\n…(已截断)"
        tool_call_id = self._run_tool_call_ids.get(str(run_id), str(run_id))
        emit_dialogue(
            role="tool",
            tool_name=name,
            content=text,
            status="succeeded",
            tool_call_id=tool_call_id,
            message=f"tool_end:{name}",
        )

    def on_tool_error(
        self,
        error: BaseException,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        name = str(kwargs.get("name") or "tool")
        tool_call_id = self._run_tool_call_ids.get(str(run_id), str(run_id))
        emit_dialogue(
            role="tool",
            tool_name=name,
            content=str(error)[:1500],
            status="failed",
            tool_call_id=tool_call_id,
            message=f"tool_error:{name}",
        )

    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        for gens in response.generations or []:
            for gen in gens:
                msg = getattr(gen, "message", None)
                reasoning = _message_reasoning(msg if isinstance(msg, BaseMessage) else None)
                if reasoning:
                    emit_dialogue(
                        role="thinking",
                        content=reasoning,
                        message="thinking_end",
                    )
                content = _message_text(msg if isinstance(msg, BaseMessage) else None)
                if isinstance(msg, AIMessage) and msg.tool_calls:
                    for tc in msg.tool_calls:
                        name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", "tool")
                        args = tc.get("args") if isinstance(tc, dict) else getattr(tc, "args", {})
                        tool_call_id = str(
                            tc.get("id") if isinstance(tc, dict) else getattr(tc, "id", "") or ""
                        )
                        try:
                            arg_text = json.dumps(args, ensure_ascii=False, default=str)
                        except TypeError:
                            arg_text = str(args)
                        self._planned_tool_calls.append((tool_call_id, str(name or "tool")))
                        emit_dialogue(
                            role="tool",
                            tool_name=str(name or "tool"),
                            content=arg_text[:1500],
                            status="planned",
                            tool_call_id=tool_call_id or f"planned-{name}",
                            message=f"tool_call:{name}",
                        )
                if content and self.emit_llm_text:
                    role = "process" if isinstance(msg, AIMessage) and msg.tool_calls else "assistant"
                    emit_dialogue(role=role, content=content, message="llm_end")
