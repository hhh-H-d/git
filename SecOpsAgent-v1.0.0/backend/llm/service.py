"""简化的 LLM 服务：LiteLLM SDK + LangChain BaseChatModel。"""

from __future__ import annotations

from functools import lru_cache

from langchain_core.language_models import BaseChatModel

from agent.models import AgentDefinition
from llm.client import LLMClient
from llm.runtime_config import LLMRuntimeConfig, get_llm_config


@lru_cache(maxsize=1)
def get_chat_model() -> BaseChatModel:
    return LLMService().create_chat_model()


class LLMService:
    """运行时配置驱动的 LLM 工厂。"""

    def reload(self) -> None:
        get_chat_model.cache_clear()

    def create_chat_model(
        self,
        *,
        model: str | None = None,
        temperature: float | None = None,
        config: LLMRuntimeConfig | None = None,
    ) -> BaseChatModel:
        cfg = config or get_llm_config()
        api_key = (cfg.openai_api_key or "").strip()
        if not api_key:
            raise ValueError(
                "未配置有效的 OpenAI API Key。请打开「系统设置」填写并保存真实密钥。"
            )
        return LLMClient(
            model=model or cfg.llm_model,
            api_key=api_key,
            api_base=cfg.openai_base_url,
            temperature=cfg.openai_temperature if temperature is None else temperature,
            thinking_enabled=cfg.thinking_enabled,
            parallel_tool_calls=False,
        )

    def create_chat_model_for_agent(self, agent: AgentDefinition) -> BaseChatModel:
        model = None
        temperature = None
        if agent.llm:
            model = agent.llm.model or agent.model
            temperature = agent.llm.temperature
        else:
            model = agent.model
            temperature = agent.temperature
        return self.create_chat_model(model=model, temperature=temperature)

    def test_connection(self, config: LLMRuntimeConfig | None = None) -> dict:
        """对 OpenAI 兼容端点发一次极短请求以验证连通性。"""
        cfg = config or get_llm_config()
        llm = self.create_chat_model(config=cfg, temperature=0)
        reply = llm.invoke("Reply with exactly: ok")
        text = getattr(reply, "content", str(reply))
        if isinstance(text, list):
            text = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part) for part in text
            )
        return {
            "ok": True,
            "model": cfg.llm_model,
            "base_url": cfg.openai_base_url,
            "litellm_model": getattr(llm, "litellm_model", lambda: cfg.llm_model)(),
            "reply": str(text)[:200],
        }
