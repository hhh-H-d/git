"""运行时 LLM 配置：全部持久化在 SQLite system_settings.llm。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

from db.database import session_scope
from db.models import SystemSetting

LLM_SETTINGS_KEY = "llm"

_PLACEHOLDER_KEYS = {
    "",
    "sk-",
    "sk-...",
    "your-key",
    "your-api-key",
    "changeme",
}


def _normalize_api_key(value: str | None) -> str:
    key = (value or "").strip()
    if not key:
        return ""
    lowered = key.lower()
    if key in _PLACEHOLDER_KEYS or lowered in _PLACEHOLDER_KEYS:
        return ""
    if key.endswith("...") and len(key) <= 12:
        return ""
    if set(key) <= {"*", "•", "·", "."}:
        return ""
    return key


@dataclass
class LLMRuntimeConfig:
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "deepseek-chat"
    openai_temperature: float = 0.2
    thinking_enabled: bool = False
    stream_enabled: bool = True
    source: str = "default"  # default | db

    def masked_api_key(self) -> str:
        key = (self.openai_api_key or "").strip()
        if not key:
            return ""
        if len(key) <= 8:
            return "*" * len(key)
        return f"{key[:4]}…{key[-4:]}"


def _base_defaults() -> LLMRuntimeConfig:
    """代码内置默认值；API Key 永不从环境变量读取。"""
    return LLMRuntimeConfig(
        openai_api_key="",
        openai_base_url="https://api.openai.com/v1",
        llm_model="deepseek-chat",
        openai_temperature=0.2,
        thinking_enabled=False,
        stream_enabled=True,
        source="default",
    )


def _load_db_blob() -> dict[str, Any] | None:
    with session_scope() as session:
        row = session.get(SystemSetting, LLM_SETTINGS_KEY)
        if row is None or not (row.value or "").strip():
            return None
        try:
            data = json.loads(row.value)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None


def get_llm_config() -> LLMRuntimeConfig:
    """读取生效配置。API Key 只来自数据库。"""
    base = _base_defaults()
    blob = _load_db_blob()
    if not blob:
        return base

    key = blob.get("openai_api_key")
    if isinstance(key, str):
        base.openai_api_key = _normalize_api_key(key)

    url = blob.get("openai_base_url")
    if isinstance(url, str) and url.strip():
        base.openai_base_url = url.strip().rstrip("/")

    model = blob.get("llm_model")
    if isinstance(model, str) and model.strip():
        base.llm_model = model.strip()

    temp = blob.get("openai_temperature")
    if temp is not None and temp != "":
        try:
            base.openai_temperature = float(temp)
        except (TypeError, ValueError):
            pass

    thinking = blob.get("thinking_enabled")
    if thinking is not None:
        base.thinking_enabled = bool(thinking)

    streaming = blob.get("stream_enabled")
    if streaming is not None:
        base.stream_enabled = bool(streaming)

    base.source = "db"
    return base


def save_llm_config(
    *,
    openai_api_key: str | None = None,
    openai_base_url: str | None = None,
    llm_model: str | None = None,
    openai_temperature: float | None = None,
    thinking_enabled: bool | None = None,
    stream_enabled: bool | None = None,
    clear_api_key: bool = False,
) -> LLMRuntimeConfig:
    """持久化到 SQLite。api_key 传空且 clear_api_key=False 时保留库内原值。"""
    current = get_llm_config()
    blob = _load_db_blob() or {}

    if clear_api_key:
        blob["openai_api_key"] = ""
    elif openai_api_key is not None:
        normalized = _normalize_api_key(openai_api_key)
        if openai_api_key.strip() and not normalized:
            raise ValueError("API Key 无效：请填写真实密钥，不要使用 sk-... 等占位符。")
        if normalized:
            blob["openai_api_key"] = normalized
        # 空字符串：保留已有 key（未改）

    if openai_base_url is not None:
        blob["openai_base_url"] = openai_base_url.strip().rstrip("/") or current.openai_base_url
    if llm_model is not None:
        blob["llm_model"] = llm_model.strip() or current.llm_model
    if openai_temperature is not None:
        blob["openai_temperature"] = float(openai_temperature)
    if thinking_enabled is not None:
        blob["thinking_enabled"] = bool(thinking_enabled)
    if stream_enabled is not None:
        blob["stream_enabled"] = bool(stream_enabled)

    with session_scope() as session:
        row = session.get(SystemSetting, LLM_SETTINGS_KEY)
        payload = json.dumps(blob, ensure_ascii=False)
        if row is None:
            session.add(SystemSetting(key=LLM_SETTINGS_KEY, value=payload))
        else:
            row.value = payload

    from llm.service import get_chat_model

    get_chat_model.cache_clear()
    try:
        from agent.factory import clear_agent_graph_cache

        clear_agent_graph_cache()
    except ImportError:
        pass
    return get_llm_config()


def public_llm_config(cfg: LLMRuntimeConfig | None = None) -> dict[str, Any]:
    c = cfg or get_llm_config()
    return {
        "openai_base_url": c.openai_base_url,
        "llm_model": c.llm_model,
        "openai_temperature": c.openai_temperature,
        "thinking_enabled": c.thinking_enabled,
        "stream_enabled": c.stream_enabled,
        "api_key_configured": bool(c.openai_api_key),
        "api_key_masked": c.masked_api_key(),
        "source": c.source,
    }


def resolve_for_test(
    *,
    openai_api_key: str | None = None,
    openai_base_url: str | None = None,
    llm_model: str | None = None,
    openai_temperature: float | None = None,
    thinking_enabled: bool | None = None,
    stream_enabled: bool | None = None,
) -> LLMRuntimeConfig:
    """用表单草稿覆盖当前配置，供连接测试（不落库）。"""
    base = get_llm_config()
    if openai_api_key is not None:
        normalized = _normalize_api_key(openai_api_key)
        if openai_api_key.strip() and not normalized:
            raise ValueError("API Key 无效：请填写真实密钥，不要使用 sk-... 等占位符。")
        if normalized:
            base.openai_api_key = normalized
    if openai_base_url is not None and openai_base_url.strip():
        base.openai_base_url = openai_base_url.strip().rstrip("/")
    if llm_model is not None and llm_model.strip():
        base.llm_model = llm_model.strip()
    if openai_temperature is not None:
        base.openai_temperature = float(openai_temperature)
    if thinking_enabled is not None:
        base.thinking_enabled = bool(thinking_enabled)
    if stream_enabled is not None:
        base.stream_enabled = bool(stream_enabled)
    return base


def as_dict(cfg: LLMRuntimeConfig) -> dict[str, Any]:
    return asdict(cfg)
