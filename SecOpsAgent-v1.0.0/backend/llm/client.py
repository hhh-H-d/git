"""统一 LLMClient：直接调用 LiteLLM SDK，并以 LangChain BaseChatModel 对外。"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from typing import Any

import litellm
from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models import LanguageModelInput
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    convert_to_openai_messages,
)
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import ConfigDict, Field, model_validator

# LiteLLM 已知 provider 前缀；无前缀且配置了 api_base 时走 openai/ 兼容路由。
_KNOWN_PROVIDERS = frozenset(
    {
        "openai",
        "azure",
        "azure_ai",
        "anthropic",
        "bedrock",
        "bedrock_converse",
        "vertex_ai",
        "gemini",
        "google",
        "deepseek",
        "qwen",
        "dashscope",
        "ollama",
        "huggingface",
        "together_ai",
        "groq",
        "mistral",
        "cohere",
        "fireworks_ai",
        "perplexity",
        "openrouter",
        "xai",
        "moonshot",
        "zai",
        "volcengine",
        "hosted_vllm",
        "llamafile",
        "text-completion-openai",
    }
)


def _infer_provider_from_api_base(api_base: str | None) -> str | None:
    """根据 Base URL 推断更合适的 LiteLLM provider。"""
    if not api_base:
        return None
    lower = api_base.lower()
    if "deepseek" in lower:
        return "deepseek"
    if "dashscope" in lower or "aliyuncs.com" in lower:
        return "dashscope"
    if "openrouter.ai" in lower:
        return "openrouter"
    if "api.moonshot.cn" in lower:
        return "moonshot"
    return None


def resolve_litellm_model(model: str, *, api_base: str | None = None) -> str:
    """将系统设置中的模型名解析为 LiteLLM model 标识。"""
    name = (model or "").strip()
    if not name:
        raise ValueError("model 不能为空")

    inferred = _infer_provider_from_api_base(api_base)
    has_prefix = "/" in name
    current_provider = name.split("/", 1)[0].lower() if has_prefix else None
    bare_name = name.split("/", 1)[1] if has_prefix else name

    if inferred:
        if current_provider and current_provider != inferred:
            return f"{inferred}/{bare_name}"
        if current_provider == inferred:
            return name
        return f"{inferred}/{bare_name}"

    if has_prefix and current_provider in _KNOWN_PROVIDERS:
        return name
    if api_base:
        return f"openai/{name}"
    return name


def _apply_thinking_params(payload: dict[str, Any], *, litellm_model: str, enabled: bool) -> None:
    """注入 thinking 参数，并按 provider 选择 LiteLLM 透传方式。"""
    if not enabled:
        return
    thinking_value = {"type": "enabled"}
    provider = litellm_model.split("/", 1)[0].lower() if "/" in litellm_model else ""
    if provider in {"deepseek", "anthropic"}:
        payload["thinking"] = thinking_value
        return
    payload["thinking"] = thinking_value
    payload["allowed_openai_params"] = ["thinking"]
    extra = payload.setdefault("extra_body", {})
    if isinstance(extra, dict):
        extra.setdefault("thinking", thinking_value)
    payload["drop_params"] = True


def _as_mapping(obj: Any) -> Mapping[str, Any]:
    if isinstance(obj, Mapping):
        return obj
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict") and callable(obj.dict):
        try:
            return obj.dict()
        except TypeError:
            pass
    if hasattr(obj, "__dict__"):
        return vars(obj)
    try:
        return dict(obj)
    except TypeError:
        return {}


def _tool_calls_from_message(message: Any) -> list[dict[str, Any]]:
    raw = getattr(message, "tool_calls", None) or []
    out: list[dict[str, Any]] = []
    for tc in raw:
        data = _as_mapping(tc)
        fn = data.get("function") or {}
        if not isinstance(fn, Mapping):
            fn = _as_mapping(fn)
        name = fn.get("name") or data.get("name") or ""
        args_raw = fn.get("arguments", data.get("args", {}))
        if isinstance(args_raw, str):
            try:
                args = json.loads(args_raw) if args_raw.strip() else {}
            except json.JSONDecodeError:
                args = {"__raw__": args_raw}
        elif isinstance(args_raw, Mapping):
            args = dict(args_raw)
        else:
            args = {}
        out.append(
            {
                "name": name,
                "args": args,
                "id": data.get("id") or "",
                "type": "tool_call",
            }
        )
    return out


def _usage_metadata(response: Any) -> dict[str, Any] | None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return None
    data = _as_mapping(usage)
    prompt = data.get("prompt_tokens") or data.get("input_tokens") or 0
    completion = data.get("completion_tokens") or data.get("output_tokens") or 0
    total = data.get("total_tokens") or (prompt + completion)
    return {
        "input_tokens": int(prompt or 0),
        "output_tokens": int(completion or 0),
        "total_tokens": int(total or 0),
    }


def _extract_reasoning(message: Any) -> str:
    data = _as_mapping(message)
    for key in ("reasoning_content", "reasoning"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val
    provider = data.get("provider_specific_fields")
    if isinstance(provider, Mapping):
        val = provider.get("reasoning_content")
        if isinstance(val, str) and val.strip():
            return val
    return ""


def _split_message_content(content: Any) -> tuple[str, str]:
    """从 content 块中拆分 thinking 与正文（OpenAI 兼容多段 content）。"""
    if isinstance(content, str):
        return "", content
    if not isinstance(content, list):
        return "", str(content or "")
    thinking_parts: list[str] = []
    text_parts: list[str] = []
    for block in content:
        if not isinstance(block, Mapping):
            text_parts.append(str(block))
            continue
        block_type = block.get("type")
        if block_type in {"thinking", "reasoning"}:
            thinking_parts.append(str(block.get("thinking") or block.get("text") or ""))
        elif block_type == "text":
            text_parts.append(str(block.get("text") or ""))
        else:
            text_parts.append(str(block))
    return "".join(thinking_parts), "".join(text_parts)


def _ai_message_from_response(response: Any) -> AIMessage:
    choices = getattr(response, "choices", None) or []
    if not choices:
        return AIMessage(content="")
    choice = choices[0]
    message = getattr(choice, "message", None)
    if message is None:
        return AIMessage(content="")
    raw_content = getattr(message, "content", None)
    thinking_from_blocks, text_content = _split_message_content(raw_content)
    reasoning = _extract_reasoning(message) or thinking_from_blocks
    content = text_content if text_content else (raw_content if isinstance(raw_content, str) else "")
    tool_calls = _tool_calls_from_message(message)
    usage = _usage_metadata(response)
    additional: dict[str, Any] = {}
    finish = getattr(choice, "finish_reason", None)
    if finish:
        additional["finish_reason"] = finish
    model = getattr(response, "model", None)
    if model:
        additional["model_name"] = model
    if reasoning:
        additional["reasoning_content"] = reasoning
    return AIMessage(
        content=content,
        tool_calls=tool_calls,
        usage_metadata=usage,
        response_metadata=additional,
    )


def _normalize_tool_choice(
    tool_choice: Any,
    *,
    tool_names: set[str],
) -> Any:
    if tool_choice is None or tool_choice is False:
        return None
    if isinstance(tool_choice, bool):
        return "required"
    if isinstance(tool_choice, dict):
        return tool_choice
    if isinstance(tool_choice, str):
        if tool_choice in {"auto", "none", "required"}:
            return tool_choice
        if tool_choice == "any":
            return "required"
        if tool_choice in tool_names:
            return {"type": "function", "function": {"name": tool_choice}}
        return tool_choice
    raise ValueError(f"无法识别的 tool_choice: {tool_choice!r}")


class LLMClient(BaseChatModel):
    """LiteLLM 统一客户端，可直接交给 LangChain / LangGraph Agent 使用。"""

    model_config = ConfigDict(arbitrary_types_allowed=True, populate_by_name=True)

    model: str = Field(description="模型名；自定义兼容端点会自动加 openai/ 前缀")
    api_key: str = Field(default="", description="API Key（仅来自运行时配置）")
    api_base: str | None = Field(default=None, description="OpenAI 兼容 Base URL")
    temperature: float = 0.2
    thinking_enabled: bool = False
    parallel_tool_calls: bool = False
    max_tokens: int | None = None
    timeout: float | None = 120.0
    extra_body: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _strip_urls(self) -> LLMClient:
        if self.api_base:
            self.api_base = self.api_base.strip().rstrip("/")
        self.model = (self.model or "").strip()
        return self

    @property
    def _llm_type(self) -> str:
        return "litellm-client"

    @property
    def _identifying_params(self) -> Mapping[str, Any]:
        return {
            "model": self.model,
            "api_base": self.api_base,
            "temperature": self.temperature,
            "parallel_tool_calls": self.parallel_tool_calls,
        }

    def litellm_model(self) -> str:
        return resolve_litellm_model(self.model, api_base=self.api_base)

    def _build_kwargs(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        openai_messages = convert_to_openai_messages(messages)
        payload: dict[str, Any] = {
            "model": self.litellm_model(),
            "messages": openai_messages,
            "api_key": self.api_key,
            "temperature": kwargs.pop("temperature", self.temperature),
        }
        if self.api_base:
            payload["api_base"] = self.api_base
        if self.timeout is not None:
            payload["timeout"] = self.timeout
        if self.max_tokens is not None:
            payload["max_tokens"] = self.max_tokens
        if stop:
            payload["stop"] = stop

        tools = kwargs.pop("tools", None)
        if tools:
            payload["tools"] = tools
            # 多数兼容网关对并行 tool call 支持不稳，默认关闭
            payload["parallel_tool_calls"] = kwargs.pop(
                "parallel_tool_calls", self.parallel_tool_calls
            )
        elif "parallel_tool_calls" in kwargs:
            payload["parallel_tool_calls"] = kwargs.pop("parallel_tool_calls")

        tool_choice = kwargs.pop("tool_choice", None)
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice

        litellm_model = self.litellm_model()
        _apply_thinking_params(
            payload,
            litellm_model=litellm_model,
            enabled=self.thinking_enabled,
        )

        if self.extra_body:
            payload.update(self.extra_body)
        # 透传其余 OpenAI 兼容参数
        payload.update(kwargs)
        return payload

    def completion(self, messages: list[BaseMessage], **kwargs: Any) -> Any:
        """直接调用 litellm.completion（非流式）。"""
        stop = kwargs.pop("stop", None)
        payload = self._build_kwargs(messages, stop=stop, **kwargs)
        payload["stream"] = False
        return litellm.completion(**payload)

    async def acompletion(self, messages: list[BaseMessage], **kwargs: Any) -> Any:
        stop = kwargs.pop("stop", None)
        payload = self._build_kwargs(messages, stop=stop, **kwargs)
        payload["stream"] = False
        return await litellm.acompletion(**payload)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        response = self.completion(messages, stop=stop, **kwargs)
        message = _ai_message_from_response(response)
        return ChatResult(generations=[ChatGeneration(message=message)])

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        response = await self.acompletion(messages, stop=stop, **kwargs)
        message = _ai_message_from_response(response)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        payload = self._build_kwargs(messages, stop=stop, **kwargs)
        payload["stream"] = True
        stream = litellm.completion(**payload)
        for chunk in stream:
            gen = self._chunk_to_generation(chunk)
            if gen is None:
                continue
            if run_manager:
                run_manager.on_llm_new_token(gen.text)
            yield gen

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        payload = self._build_kwargs(messages, stop=stop, **kwargs)
        payload["stream"] = True
        stream = await litellm.acompletion(**payload)
        async for chunk in stream:
            gen = self._chunk_to_generation(chunk)
            if gen is None:
                continue
            if run_manager:
                await run_manager.on_llm_new_token(gen.text)
            yield gen

    def _chunk_to_generation(self, chunk: Any) -> ChatGenerationChunk | None:
        choices = getattr(chunk, "choices", None) or []
        if not choices:
            return None
        delta = getattr(choices[0], "delta", None)
        if delta is None:
            return None
        delta_map = _as_mapping(delta)
        raw_content = getattr(delta, "content", None)
        thinking_from_blocks, content = _split_message_content(raw_content)
        reasoning = _extract_reasoning(delta) or thinking_from_blocks
        if content is None and not isinstance(raw_content, str):
            content = ""
        elif content == "" and isinstance(raw_content, str):
            content = raw_content
        tool_call_chunks: list[dict[str, Any]] = []
        raw_tcs = getattr(delta, "tool_calls", None) or delta_map.get("tool_calls") or []
        for tc in raw_tcs:
            data = _as_mapping(tc)
            fn = data.get("function") or {}
            if not isinstance(fn, Mapping):
                fn = _as_mapping(fn)
            idx = data.get("index", 0)
            tool_call_chunks.append(
                {
                    "name": fn.get("name"),
                    "args": fn.get("arguments"),
                    "id": data.get("id"),
                    "index": idx,
                    "type": "tool_call_chunk",
                }
            )
        if not content and not tool_call_chunks and not reasoning:
            return None
        additional: dict[str, Any] = {}
        if reasoning:
            additional["reasoning_content"] = reasoning
        message = AIMessageChunk(
            content=content or "",
            tool_call_chunks=tool_call_chunks,
            additional_kwargs=additional,
        )
        return ChatGenerationChunk(message=message)

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: dict | str | bool | None = None,
        parallel_tool_calls: bool | None = None,
        **kwargs: Any,
    ) -> Runnable[LanguageModelInput, AIMessage]:
        formatted = [convert_to_openai_tool(t) for t in tools]
        names = {
            (t.get("function") or {}).get("name", "")
            for t in formatted
            if isinstance(t, dict)
        }
        names.discard("")
        bind_kwargs: dict[str, Any] = {"tools": formatted, **kwargs}
        normalized = _normalize_tool_choice(tool_choice, tool_names=names)
        if normalized is not None:
            bind_kwargs["tool_choice"] = normalized
        if parallel_tool_calls is not None:
            bind_kwargs["parallel_tool_calls"] = parallel_tool_calls
        else:
            bind_kwargs["parallel_tool_calls"] = self.parallel_tool_calls
        return self.bind(**bind_kwargs)
